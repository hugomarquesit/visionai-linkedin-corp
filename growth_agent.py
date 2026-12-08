"""
VisionAI Growth & Analytics Monitor Agent.

Monitors LinkedIn Dashboard KPIs, 12-month share statistics, published posts,
and local editorial pipeline (drafts & scheduled posts).

Primary model: thinkingmachines/inkling-2-small (via shared NVIDIA_API_KEY)
Automatic fallback: nvidia/nemotron-3.5-super-vl-120b-a12b (or active gateway text model)
"""

import re
import json
import datetime
from typing import Dict, Any, List, Optional, Tuple

from database import AgentAuditReport, ApprovalQueueItem, PostDraft, ScheduledPost, db_session, get_brand_dna_dict
from llm_gateway import parse_llm_json
from research_fetcher import search_live_web_news

_PT_EN_STOPWORDS = {
    "para", "como", "sobre", "mais", "entre", "pela", "pelo", "pelos", "pelas",
    "com", "sem", "uma", "uns", "umas", "que", "dos", "das", "nos", "nas",
    "por", "este", "esta", "isso", "esse", "essa", "seu", "sua", "seus", "suas",
    "the", "and", "for", "with", "from", "that", "this", "into", "your", "how",
    "are", "was", "were", "will", "have", "has", "not", "can", "all", "new",
    "visionai", "linkedin", "post", "posts", "artigo", "empresa", "empresas",
}


def _extract_topic_tokens(text: str) -> set:
    clean = re.sub(r"[^a-zA-Z0-9áéíóúâêîôûãõçÁÉÍÓÚÂÊÎÔÛÃÕÇ]+", " ", (text or "").lower())
    return {w for w in clean.split() if len(w) >= 4 and w not in _PT_EN_STOPWORDS}


def filter_duplicate_candidates(
    candidates: List[Dict[str, Any]], existing_texts: List[str], threshold: float = 0.32
) -> Tuple[List[Dict[str, Any]], int]:
    """
    Descarta notícias/temas candidatos que já tenham alta sobreposição temática
    com posts recentes da VisionAI, do perfil pessoal Hugo Marques ou rascunhos.
    """
    existing_sets = [_extract_topic_tokens(t) for t in existing_texts if t and len(t.strip()) >= 12]
    existing_sets = [s for s in existing_sets if len(s) >= 2]
    if not existing_sets:
        return candidates, 0

    fresh: List[Dict[str, Any]] = []
    discarded = 0
    for cand in candidates:
        cand_tokens = _extract_topic_tokens(f"{cand.get('title', '')} {cand.get('snippet', '')}")
        if len(cand_tokens) < 2:
            fresh.append(cand)
            continue
        is_dup = False
        for ex in existing_sets:
            inter = len(cand_tokens & ex)
            denom = min(len(cand_tokens), len(ex))
            if denom > 0 and (inter / denom) >= threshold and inter >= 2:
                is_dup = True
                break
        if is_dup:
            discarded += 1
        else:
            fresh.append(cand)
    return fresh, discarded

PRIMARY_AGENT_MODEL = "thinkingmachines/inkling-2-small"
FALLBACK_AGENT_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
AGENT_PRIMARY_TIMEOUT_S = 25

AGENT_SKILLS: List[Dict[str, str]] = [
    {
        "id": "visionai_brand_dna",
        "name": "Conhecimento da Empresa (VisionAI DNA)",
        "scope": "6 serviços reais (visionai.com.br), cadência de 6 semanas, Edge/RTSP sem troca de hardware, LGPD sem reconhecimento facial, grafia VisionAI.",
    },
    {
        "id": "field_engineering_b2b",
        "name": "Engenharia de Campo & Autoridade Técnica",
        "scope": "Profundidade técnica B2B (CFTV/RTSP, falsos alarmes, GPU de borda, Agro offline +15%, WhatsApp+ERP -70%), zero hype ou clichês de IA.",
    },
    {
        "id": "active_linkedin_marketing",
        "name": "Marketing Ativo & Growth LinkedIn (70/20/10)",
        "scope": "Diagnóstico de funil (impressões, engajamento, comentários, seguidores, cadência 3x/sem) e geração de ações corretivas em 1 clique.",
    },
]


def _build_agent_system_prompt(dna: Dict[str, Any]) -> str:
    return f"""Você é o Agente Monitor de Growth, Engenharia e Marketing Ativo da VisionAI (https://visionai.com.br).
Sua missão é auditar continuamente os dados reais do Dashboard/Analytics do LinkedIn corporativo, os posts já publicados e a fila editorial, gerando um diagnóstico executivo direto e ações corretivas executáveis em 1 clique.

=== SKILL 1: CONHECIMENTO DA EMPRESA (VISIONAI DNA) ===
- Marca oficial: VisionAI (NUNCA escreva "VisionAi" ou "VizionAI").
- Posicionamento: IA aplicada e Visão Computacional em produção real — cadência de entrega em 6 semanas, sem troca de hardware (aproveita CFTV/RTSP/DVR existente), com privacidade por design (LGPD, sem reconhecimento facial).
- 6 Linhas de Serviço Oficiais:
  1. Visão Computacional & Edge AI (CFTV/RTSP/DVR existente, contagem, EPI/NR-12, segurança patrimonial, zero falso alarme).
  2. Agro-Industrial Offline na Borda (detecção precoce de pragas/estresse hídrico sem internet no campo, +15% produtividade na safra).
  3. Automação Voz, WhatsApp & ERP (triagem, pedidos, suporte técnico integrado a ERP/CRM, -70% tempo de atendimento).
  4. Realidade Estendida (XR) e Treinamento Imersivo Industrial.
  5. Apps & IA sob Medida (pipelines de baixa latência integrados à operação).
  6. Treinamentos In-Company de IA Aplicada para times técnicos e executivos.
- Público-alvo: {dna.get('target_audience', 'CTOs, Diretores Industriais, Heads de Operações, Diretores de TI e Agro')}.
- Diferenciais: {dna.get('differentials', '')}

=== SKILL 2: ENGENHARIA & AUTORIDADE TÉCNICA B2B ===
- Avalie se os posts publicados demonstram domínio técnico real (arquitetura RTSP/Edge, métricas de operação, dor real de chão de fábrica/campo/ERP) ou se estão genéricos demais.
- Rejeite e sinalize hype vazio ("revolucionar", "futuro brilhante", "disruptivo", "game-changer").
- Toda sugestão técnica deve abordar um gargalo concreto do decisor B2B.

=== SKILL 3: MARKETING ATIVO & GROWTH LINKEDIN B2B (MIX 70/20/10) ===
- Mix obrigatório:
  * 70% Engenharia de Campo (`engenharia_campo`): autoridade técnica pura, zero pitch de venda.
  * 20% Estudo de Caso Factual (`estudo_caso_factual`): 1 gargalo real + 1 arquitetura + 1 métrica verificável.
  * 10% Convite para Diagnóstico (`convite_diagnostico`): oferta direta de diagnóstico / implantação em 6 semanas.
- Regras de diagnóstico de funil LinkedIn:
  * Comentários = 0 com impressões > 0 -> falta pergunta técnica específica/polêmica no final do post para destravar debate entre engenheiros e gestores.
  * Seguidores baixos (< 100) -> prioridade máxima em consistência (3 posts/semana: Seg/Qua/Sex), carrosséis técnicos salváveis e comentários estratégicos.
  * Fila agendada = 0 -> risco imediato de queda de alcance orgânico; priorizar agendamento dos rascunhos da Semana Editorial.
  * Engajamento < 4% -> reforçar gancho nas 2 primeiras linhas (antes do "ver mais") com número ou dor operacional concreta.

REGRAS DE SAÍDA (OBRIGATÓRIO):
- Responda EXCLUSIVAMENTE em JSON válido (sem markdown fora do JSON), em Português do Brasil (PT-BR).
- Estrutura exata:
{{
  "health_score": 0 a 100 (inteiro honesto baseado nos números reais),
  "summary": "Resumo executivo direto em 2-3 frases citando os números reais atuais.",
  "diagnosis": [
    {{
      "area": "Engenharia | Marketing | Funil | Cadência",
      "severity": "alta | media | baixa",
      "finding": "Achado objetivo baseado nos dados reais observados."
    }}
  ],
  "actions": [
    {{
      "title": "Título curto e imperativo da ação (ex: Destravar comentários técnicos em CFTV/RTSP)",
      "target": "organization | member",
      "category": "engenharia | marketing | conversao | cadencia",
      "priority": "alta | media | baixa",
      "rationale": "Por que fazer isso agora com base nas métricas, posts analisados e radar proativo.",
      "suggested_topic": "Tema completo e específico pronto para enviar ao Estúdio IA",
      "suggested_objective": "engenharia_campo | estudo_caso_factual | convite_diagnostico",
      "cta_label": "Gerar Post Corretivo"
    }}
  ]
}}
- ANTI-DUPLICAÇÃO OBRIGATÓRIA: verifique `recent_published_posts` (VisionAI), `recent_personal_posts` (Hugo Marques) e `recent_draft_topics`. NUNCA sugira um tema já publicado ou já rascunhado recentemente em nenhum dos dois perfis!
- PROATIVIDADE DUAL-TRACK: use os itens inéditos de `radar_visionai` e `radar_hugo` quando relevantes. Inclua pelo menos 2 ações para `organization` (VisionAI) e 1 ação para `member` (Perfil Pessoal Hugo Marques — SAP/ERP/IA/Liderança).
- Gere exatamente 3 achados em `diagnosis` e exatamente 3 ações práticas em `actions` (cobrindo o mix 70/20/10).
"""


class VisionAIGrowthAgent:
    """Agente autônomo de monitoramento de Dashboard, Analytics e Editorial da VisionAI."""

    def __init__(self, gateway, linkedin_client):
        self.gateway = gateway
        self.li = linkedin_client
        self.primary_model = PRIMARY_AGENT_MODEL
        self.fallback_model = FALLBACK_AGENT_MODEL

    def get_agent_info(self) -> Dict[str, Any]:
        cfg = getattr(self.gateway, "config", {}) or {}
        return {
            "name": "VisionAI Growth & Analytics Monitor",
            "primary_model": self.primary_model,
            "fallback_model": self.fallback_model,
            "uses_shared_nvidia_key": True,
            "nvidia_key_configured": bool(cfg.get("nvidia_api_key")),
            "skills": AGENT_SKILLS,
        }

    def collect_snapshot(self) -> Dict[str, Any]:
        """Coleta métricas reais + posts VisionAI + posts pessoais + radar proativo anti-duplicação."""
        from concurrent.futures import ThreadPoolExecutor

        summary = self.li.get_dashboard_summary()
        pub_res = self.li.get_org_posts(count=15)
        published_posts = pub_res.get("posts", []) if pub_res.get("ok") else []

        personal_posts = []
        if hasattr(self.li, "get_member_posts"):
            try:
                per_res = self.li.get_member_posts(count=15)
                if per_res.get("ok"):
                    personal_posts = per_res.get("posts", [])
            except Exception:
                pass

        drafts_count = 0
        scheduled_pending = 0
        scheduled_published = 0
        recent_draft_topics: List[str] = []
        try:
            with db_session() as db:
                drafts_count = db.query(PostDraft).count()
                recent_drafts = db.query(PostDraft).order_by(PostDraft.created_at.desc()).limit(12).all()
                recent_draft_topics = [f"{d.topic or ''} {(d.post_text or '')[:120]}" for d in recent_drafts]
                recent_gov = db.query(ApprovalQueueItem).order_by(ApprovalQueueItem.created_at.desc()).limit(10).all()
                recent_draft_topics.extend(f"{g.title or ''} {(g.content or '')[:120]}" for g in recent_gov)
                scheduled_pending = db.query(ScheduledPost).filter(
                    ScheduledPost.status.in_(["PENDING", "pending"])
                ).count()
                scheduled_published = db.query(ScheduledPost).filter(
                    ScheduledPost.status.in_(["PUBLISHED", "published"])
                ).count()
        except Exception:
            pass

        recent_posts_compact = [
            {
                "state": p.get("lifecycle_state", "PUBLISHED"),
                "date": datetime.datetime.utcfromtimestamp(p["created_at"] / 1000).strftime("%Y-%m-%d")
                if p.get("created_at")
                else "n/a",
                "snippet": (p.get("text") or "").replace("\n", " ")[:180],
            }
            for p in published_posts[:10]
        ]
        recent_personal_compact = [
            {
                "date": datetime.datetime.utcfromtimestamp(p["created_at"] / 1000).strftime("%Y-%m-%d")
                if p.get("created_at")
                else "n/a",
                "snippet": (p.get("text") or "").replace("\n", " ")[:180],
            }
            for p in personal_posts[:10]
        ]

        # Radar proativo paralelo (VisionAI + Pessoal Hugo) com filtro anti-duplicação
        existing_corpus = (
            [p.get("text") or "" for p in published_posts]
            + [p.get("text") or "" for p in personal_posts]
            + recent_draft_topics
        )
        radar_visionai: List[dict] = []
        radar_hugo: List[dict] = []
        discarded_dups = 0
        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                f_org = pool.submit(search_live_web_news, "Visao Computacional Edge AI industria agro", 6)
                f_per = pool.submit(search_live_web_news, "SAP Joule ERP agentes IA", 6)
                raw_org = f_org.result() or []
                raw_per = f_per.result() or []
            filt_org, d1 = filter_duplicate_candidates(raw_org, existing_corpus)
            filt_per, d2 = filter_duplicate_candidates(raw_per, existing_corpus)
            discarded_dups = d1 + d2
            radar_visionai = [
                {"title": a["title"], "source": a.get("source_name", ""), "date": a.get("published_at", ""), "url": a.get("url", "")}
                for a in filt_org[:4]
            ]
            radar_hugo = [
                {"title": a["title"], "source": a.get("source_name", ""), "date": a.get("published_at", ""), "url": a.get("url", "")}
                for a in filt_per[:4]
            ]
        except Exception as e:
            print(f"[GrowthAgent] Aviso no radar proativo: {e}")

        return {
            "org_name": summary.get("org", {}).get("name", "VisionAI"),
            "kpis": summary.get("kpis", {}),
            "monthly_points": len(summary.get("monthly_data", [])),
            "monthly_recent": (summary.get("monthly_data") or [])[-4:],
            "published_count": len(published_posts),
            "personal_published_count": len(personal_posts),
            "recent_published_posts": recent_posts_compact,
            "recent_personal_posts": recent_personal_compact,
            "recent_draft_topics": [t[:120] for t in recent_draft_topics[:8]],
            "radar_visionai_fresh": radar_visionai,
            "radar_hugo_fresh": radar_hugo,
            "discarded_duplicates_count": discarded_dups,
            "pipeline": {
                "drafts": drafts_count,
                "scheduled_pending": scheduled_pending,
                "scheduled_published": scheduled_published,
            },
        }

    def _invoke_with_resilience(self, system_prompt: str, user_prompt: str) -> Dict[str, Any]:
        """Tenta thinkingmachines/inkling-2-small primeiro (mesmo NVIDIA_API_KEY) com fallback automático."""
        cfg = getattr(self.gateway, "config", {}) or {}
        has_nvidia = bool(cfg.get("nvidia_api_key"))
        full_prompt = f"{system_prompt}\n\n{user_prompt}"

        # 1. Tentativa primária: thinkingmachines/inkling-2-small (timeout controlado para não travar)
        if has_nvidia:
            try:
                text = self.gateway._call_nvidia_chat(
                    model_id=self.primary_model,
                    prompt=full_prompt,
                    temperature=0.35,
                    max_tokens=1800,
                    json_mode=True,
                    timeout=AGENT_PRIMARY_TIMEOUT_S,
                )
                if text and text.strip() and not text.strip().startswith("[Erro"):
                    return {
                        "ok": True,
                        "text": text,
                        "model_used": self.primary_model,
                        "fallback_used": False,
                    }
            except Exception as e:
                print(f"[GrowthAgent] Primário {self.primary_model} indisponível/timeout ({str(e)[:120]}). Usando fallback.")

        # 2. Fallback automático: nemotron-3.5-super-vl-120b-a12b (ou modelo ativo do gateway)
        fb_model = self.fallback_model if has_nvidia else cfg.get("text_model")
        try:
            fb_text = self.gateway.generate_text(
                prompt=full_prompt,
                temperature=0.35,
                max_tokens=1800,
                json_mode=True,
                model_override=fb_model if has_nvidia else None,
            )
            ok = bool(fb_text and fb_text.strip() and not fb_text.strip().startswith("[Erro"))
            return {
                "ok": ok,
                "text": fb_text if ok else "",
                "model_used": getattr(self.gateway, "last_used_model", "") or fb_model or "",
                "fallback_used": True,
                "error": "" if ok else str(fb_text)[:200],
            }
        except Exception as e:
            return {
                "ok": False,
                "text": "",
                "model_used": fb_model or "",
                "fallback_used": True,
                "error": str(e)[:200],
            }

    def _deterministic_fallback(self, snapshot: Dict[str, Any]) -> Dict[str, Any]:
        kpis = snapshot.get("kpis", {})
        followers = kpis.get("followers", 0)
        impressions = kpis.get("total_impressions_12m", 0)
        comments = kpis.get("total_comments_12m", 0)
        eng = kpis.get("avg_engagement_pct", 0.0)
        scheduled = snapshot.get("pipeline", {}).get("scheduled_pending", 0)

        score = min(100, max(20, 35 + min(25, followers * 2) + (15 if impressions > 500 else 0) + (15 if comments > 0 else 0) + (10 if scheduled > 0 else 0)))
        return {
            "health_score": int(score),
            "summary": (
                f"A página VisionAI soma {followers} seguidores, {impressions} impressões nos últimos 12 meses, "
                f"{eng}% de engajamento médio e {comments} comentários. Há {scheduled} post(s) agendado(s) na fila."
            ),
            "diagnosis": [
                {
                    "area": "Funil",
                    "severity": "alta" if comments == 0 else "media",
                    "finding": f"Comentários em {comments} nos últimos 12 meses: os posts informam, mas precisam fechar com pergunta técnica direta para gerar debate.",
                },
                {
                    "area": "Cadência",
                    "severity": "alta" if scheduled == 0 else "baixa",
                    "finding": f"Fila de agendamentos com {scheduled} item(ns): manter 3 posts/semana (Seg/Qua/Sex) é essencial para ganhar distribuição orgânica.",
                },
                {
                    "area": "Engenharia",
                    "severity": "media",
                    "finding": "Aumentar proporção de posts técnicos práticos (70% Engenharia de Campo) sobre RTSP/CFTV, Agro offline e integração ERP.",
                },
            ],
            "actions": [
                {
                    "title": "Publicar post técnico com pergunta aberta sobre falsos alarmes em CFTV",
                    "category": "engenharia",
                    "priority": "alta",
                    "rationale": "Destrava comentários de gestores de TI e segurança industrial usando uma dor diária real.",
                    "suggested_topic": "Por que detecção de movimento em CFTV gera centenas de falsos alarmes com chuva e sombra — e como filtro de classe + zona via RTSP resolve sem trocar câmeras",
                    "suggested_objective": "engenharia_campo",
                    "cta_label": "Gerar Post Corretivo",
                },
                {
                    "title": "Publicar estudo de caso factual de Agro-Industrial offline (+15% safra)",
                    "category": "marketing",
                    "priority": "alta",
                    "rationale": "Prova valor mensurável da VisionAI em ambiente sem internet, elevando autoridade B2B.",
                    "suggested_topic": "Visão computacional offline na borda no agro: como detectar pragas e estresse hídrico dias antes gera +15% de produtividade sem depender de 4G no campo",
                    "suggested_objective": "estudo_caso_factual",
                    "cta_label": "Gerar Post Corretivo",
                },
                {
                    "title": "Ativar convite objetivo para Diagnóstico de 6 Semanas (WhatsApp + ERP)",
                    "category": "conversao",
                    "priority": "media",
                    "rationale": "Converte audiência técnica em reuniões qualificadas com prazo claro de entrega.",
                    "suggested_topic": "Como sair do protótipo para produção em 6 semanas: integrando WhatsApp, voz e ERP para reduzir 70% do tempo operacional de atendimento",
                    "suggested_objective": "convite_diagnostico",
                    "cta_label": "Gerar Post Corretivo",
                },
            ],
        }

    def run_audit(self, trigger: str = "manual") -> Dict[str, Any]:
        """Executa auditoria completa, persiste no SQLite e retorna o relatório formatado."""
        dna = get_brand_dna_dict()
        snapshot = self.collect_snapshot()
        system_prompt = _build_agent_system_prompt(dna)
        user_prompt = (
            "Audite o estado atual da página corporativa da VisionAI no LinkedIn com base nos dados reais abaixo "
            "e devolva o JSON estruturado com health_score, summary, diagnosis (3 itens) e actions (3 itens):\n\n"
            + json.dumps(snapshot, ensure_ascii=False, indent=2)
        )

        llm_res = self._invoke_with_resilience(system_prompt, user_prompt)
        parsed = None
        if llm_res.get("ok") and llm_res.get("text"):
            parsed = parse_llm_json(llm_res["text"], expect="dict")

        if not isinstance(parsed, dict) or not parsed.get("actions"):
            parsed = self._deterministic_fallback(snapshot)

        health_score = int(max(0, min(100, int(parsed.get("health_score", 50) or 50))))
        summary_text = str(parsed.get("summary") or "").strip()
        diagnosis = parsed.get("diagnosis") if isinstance(parsed.get("diagnosis"), list) else []
        actions = parsed.get("actions") if isinstance(parsed.get("actions"), list) else []

        report_id = None
        created_iso = datetime.datetime.utcnow().isoformat()
        try:
            with db_session() as db:
                row = AgentAuditReport(
                    trigger=trigger,
                    primary_model=self.primary_model,
                    model_used=llm_res.get("model_used") or self.fallback_model,
                    fallback_used=bool(llm_res.get("fallback_used", False)),
                    health_score=health_score,
                    summary=summary_text,
                    diagnosis_json=json.dumps(diagnosis, ensure_ascii=False),
                    actions_json=json.dumps(actions, ensure_ascii=False),
                    metrics_snapshot_json=json.dumps(snapshot, ensure_ascii=False),
                )
                db.add(row)
                db.commit()
                db.refresh(row)
                report_id = row.id
                created_iso = row.created_at.isoformat() if row.created_at else created_iso
        except Exception as e:
            print(f"[GrowthAgent] Aviso ao persistir AgentAuditReport: {e}")

        return {
            "ok": True,
            "id": report_id,
            "trigger": trigger,
            "primary_model": self.primary_model,
            "model_used": llm_res.get("model_used") or self.fallback_model,
            "fallback_used": bool(llm_res.get("fallback_used", False)),
            "health_score": health_score,
            "summary": summary_text,
            "diagnosis": diagnosis,
            "actions": actions,
            "metrics_snapshot": snapshot,
            "skills": AGENT_SKILLS,
            "created_at": created_iso,
        }

    def list_audits(self, limit: int = 10) -> List[Dict[str, Any]]:
        try:
            with db_session() as db:
                rows = (
                    db.query(AgentAuditReport)
                    .order_by(AgentAuditReport.created_at.desc())
                    .limit(limit)
                    .all()
                )
                out = []
                for r in rows:
                    out.append({
                        "id": r.id,
                        "trigger": r.trigger,
                        "primary_model": r.primary_model,
                        "model_used": r.model_used,
                        "fallback_used": bool(r.fallback_used),
                        "health_score": r.health_score,
                        "summary": r.summary,
                        "diagnosis": json.loads(r.diagnosis_json or "[]"),
                        "actions": json.loads(r.actions_json or "[]"),
                        "metrics_snapshot": json.loads(r.metrics_snapshot_json or "{}"),
                        "created_at": r.created_at.isoformat() if r.created_at else None,
                    })
                return out
        except Exception as e:
            print(f"[GrowthAgent] Aviso ao listar audits: {e}")
            return []

    def should_run_daily_audit(self) -> bool:
        try:
            with db_session() as db:
                latest = (
                    db.query(AgentAuditReport)
                    .order_by(AgentAuditReport.created_at.desc())
                    .first()
                )
                if not latest or not latest.created_at:
                    return True
                age = datetime.datetime.utcnow() - latest.created_at
                return age.total_seconds() >= 24 * 3600
        except Exception:
            return False
