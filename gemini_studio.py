"""
Content Orchestration Studio for VisionAI Corporate LinkedIn Manager.
Delegates LLM/image calls to LLMGateway, graphics to media_renderer,
and web/paper research to research_fetcher.
"""

import json
import re
from typing import Dict, List, Optional, Tuple

from database import WebTrendItem, db_session, get_brand_dna_dict
from llm_gateway import LLMGateway, parse_llm_json
from media_renderer import composite_creative, generate_svg_banner, render_carousel_pdf
from research_fetcher import (
    extract_first_url,
    fetch_huggingface_daily_papers,
    fetch_url_content,
    scrape_website_context,
    search_arxiv_papers,
)

TONE_GUIDES = {
    "visionario": "Visionário, provocador de reflexão estratégica e focado no futuro operacional B2B.",
    "executivo": "Estritamente executivo B2B: ROI, eficiência financeira, métricas corporativas e governança.",
    "tecnico": "Precisão de engenharia: arquitetura, benchmarks reais, Edge AI e operação sem hype.",
    "provocativo": "Desafiador do status quo com ganchos fortes que questionam práticas ineficientes.",
    "educativo": "Didático e passo a passo, desmistificando conceitos complexos com exemplos práticos.",
    "direto": "Curto, objetivo, sem rodeios e focado em impacto mensurável.",
    "inspirador": "Narrativa de transformação real centrada em pessoas, segurança e resultado.",
    "urgente": "Tom de alerta objetivo destacando riscos operacionais, segurança e perda de competitividade.",
}

OBJECTIVE_GUIDES = {
    "corporativo_sales": "Posicionar as soluções da empresa com prova de ROI e CTA de conversa comercial.",
    "lideranca_pensamento": "Estabelecer autoridade técnica e visão executiva sem pitch comercial agressivo.",
    "educativo_academic": "Traduzir evidências científicas, papers e benchmarks em valor prático B2B.",
    "case_sucesso": "Estruturar como Estudo de Caso: Desafio -> Arquitetura -> Resultado Medido.",
    "vendas_diretas": "Conduzir a narrativa diretamente para demonstração comercial ou diagnóstico.",
}

FALLBACK_TOPICS = [
    {"topic": "Câmeras já instaladas fiscalizando EPIs 24h/dia com Edge AI local", "category": "Visão Computacional", "format": "insight", "tone": "direto"},
    {"topic": "Rastreamento em tempo real de ativos e logística no armazém sem nova infraestrutura", "category": "Visão Computacional", "format": "case", "tone": "tecnico"},
    {"topic": "Atendimento multimodal que analisa foto, áudio e documento em segundos com 95% de precisão", "category": "IA Multimodal", "format": "educativo", "tone": "tecnico"},
    {"topic": "Assistentes de voz com memória de contexto que executam ações reais em vez de URAs engessadas", "category": "IA Multimodal", "format": "provocativo", "tone": "provocativo"},
    {"topic": "Treinamento em Realidade Mista (Meta Quest 3) simulando riscos industriais sem consequências reais", "category": "EdTech & VR", "format": "case", "tone": "inspirador"},
    {"topic": "Medição ética de engajamento em treinamentos corporativos com visão computacional", "category": "EdTech & VR", "format": "storytelling", "tone": "visionario"},
    {"topic": "Detecção precoce de pragas agrícolas com drones e Edge AI (+15% produtividade, menos defensivos)", "category": "Agro-Industrial", "format": "case", "tone": "inspirador"},
    {"topic": "Manutenção preditiva offline no chão de fábrica sem depender de nuvem", "category": "Agro-Industrial", "format": "insight", "tone": "direto"},
    {"topic": "Reduzindo produção de vídeo institucional de 3 semanas para 2 dias com automação IA", "category": "Conteúdo & Mídia IA", "format": "storytelling", "tone": "visionario"},
    {"topic": "Apresentações comerciais personalizadas por segmento geradas automaticamente", "category": "Conteúdo & Mídia IA", "format": "lista", "tone": "direto"},
    {"topic": "Inteligência competitiva automatizada para C-Levels sem coleta manual", "category": "Governança & Intelligence", "format": "lista", "tone": "provocativo"},
    {"topic": "Portais corporativos B2B orientados a autoridade e conversão executiva", "category": "Governança & Intelligence", "format": "insight", "tone": "educativo"},
]


def _serialize_trend(item: WebTrendItem) -> dict:
    return {
        "id": item.id,
        "title": item.title,
        "category": item.category,
        "summary": item.summary,
        "impact_b2b": item.impact_b2b,
        "suggested_topic": item.suggested_topic,
        "source_url": item.source_url,
    }


def _clean_post_content(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"^```(?:markdown|text|json)?\s*", "", text.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"^#+\s*", "", cleaned, flags=re.MULTILINE)
    return cleaned.strip()


class GeminiStudio:
    def __init__(self):
        self.gateway = LLMGateway()
        self.model = self.gateway.config.get("text_model", "mistralai/mistral-large-4-1t-a52b")

    def reload_gateway(self):
        self.gateway.reload_config()
        self.model = self.gateway.config.get("text_model", self.model)

    def _brand_context(self) -> str:
        dna = get_brand_dna_dict()
        return (
            f"EMPRESA: {dna['company_name']}\n"
            f"WEBSITE: {dna['website_url']}\n"
            f"SETOR: {dna['industry']}\n"
            f"PÚBLICO-ALVO: {dna['target_audience']}\n"
            f"TOM DE VOZ: {dna['tone_of_voice']}\n"
            f"SERVIÇOS:\n{dna['core_services']}\n"
            f"DIFERENCIAIS: {dna['differentials']}\n"
            f"PILARES DE CONTEÚDO: {dna['content_pillars']}\n"
        )

    def _get_site_context(self) -> str:
        dna = get_brand_dna_dict()
        return scrape_website_context(dna["website_url"])

    def _ask_text(self, prompt: str, temperature: float = 0.8, tier: str = "flagship", max_tokens: int = 2048) -> str:
        out = self.gateway.generate_text(prompt, temperature=temperature, max_tokens=max_tokens, json_mode=False, tier=tier)
        if self.gateway.last_used_model:
            self.model = self.gateway.last_used_model
        return out

    def _ask_json(self, prompt: str, temperature: float = 0.7, expect: Optional[str] = None, tier: str = "flagship"):
        raw = self.gateway.generate_text(prompt, temperature=temperature, max_tokens=4096, json_mode=True, tier=tier)
        if self.gateway.last_used_model:
            self.model = self.gateway.last_used_model
        return parse_llm_json(raw, expect=expect)

    def _ask_search(self, prompt: str, temperature: float = 0.7, search_query: Optional[str] = None) -> str:
        out = self.gateway.generate_with_search(
            prompt, temperature=temperature, max_tokens=2048, search_query=search_query
        )
        if self.gateway.last_used_model:
            self.model = self.gateway.last_used_model
        return out

    def _generate_visual(
        self,
        prompt: str,
        pt_title: str,
        category: str = "VisionAI Insights",
        overlay_style: str = "photo_pure",
    ) -> Tuple[str, str, str]:
        dna = get_brand_dna_dict()
        clean_prompt = prompt.replace("\n", " ").strip()
        if "no text" not in clean_prompt.lower():
            clean_prompt += ", NO text, NO letters, NO words, NO logos, 8k editorial photography"

        img_bytes, used_model = self.gateway.generate_image_bytes(clean_prompt)
        if img_bytes:
            b64, mime = composite_creative(img_bytes, pt_headline=pt_title, brand_dna=dna, category=category, overlay_style=overlay_style)
            return b64, mime, used_model

        return generate_svg_banner(pt_title, brand_dna=dna, category=category), "image/svg+xml", "svg-fallback"

    def _build_visual_prompt(self, topic: str, post_text: str, art_style: str = "auto") -> str:
        style_hint = "" if art_style in ("", "auto") else f"Visual style: {art_style}."
        prompt = (
            "Write a single vivid English image-generation prompt (max 60 words) for a B2B LinkedIn post.\n"
            f"Topic: {topic}\n"
            f"Context: {post_text[:500]}\n"
            f"{style_hint}\n"
            "Rules: photorealistic editorial scene matching the exact domain; NO text, NO words, NO letters, NO watermarks.\n"
            "Return ONLY the prompt text."
        )
        raw = self._ask_text(prompt, temperature=0.6, tier="fast", max_tokens=180).strip()
        if not raw or raw.startswith("[Erro"):
            return f"Photorealistic modern corporate technology environment representing {topic[:80]}, dramatic lighting, 8k, NO text"
        return raw

    # ── Auto Topics ──────────────────────────────────────────────────────────
    def get_auto_topics(self, category: Optional[str] = None, force_refresh: bool = False) -> List[dict]:
        topics_list: List[dict] = []
        if force_refresh:
            cat_filter = f" com foco na categoria '{category}'" if category else ""
            prompt = (
                f"Você é estrategista de conteúdo LinkedIn B2B.\n{self._brand_context()}\n"
                f"{self._get_site_context()[:1500]}\n"
                f"Gere EXATAMENTE 12 ideias de posts B2B{cat_filter} distribuídas entre os serviços da empresa.\n"
                'Responda APENAS um array JSON: [{"topic": "...", "category": "...", "format": "insight|case|storytelling|lista", "tone": "direto|tecnico|provocativo|visionario"}]'
            )
            parsed = self._ask_json(prompt, temperature=0.85, expect="array", tier="fast")
            if isinstance(parsed, list) and parsed:
                topics_list = parsed

        if not topics_list:
            topics_list = FALLBACK_TOPICS

        if category:
            cat_lower = category.lower()
            filtered = [t for t in topics_list if cat_lower in str(t.get("category", "")).lower()]
            return filtered or topics_list
        return topics_list

    # ── Post Generation & Media Regeneration ─────────────────────────────────
    def generate_post(
        self,
        topic: str,
        format_type: str = "standard",
        tone: str = "visionario",
        media_type: str = "image",
        voice_mode: str = "corporate",
        content_objective: str = "corporativo_sales",
        web_research: bool = False,
        overlay_style: str = "photo_pure",
        art_style: str = "auto",
        source_url: str = "",
    ) -> dict:
        target_link = (source_url or "").strip() or extract_first_url(topic)
        live_context = ""
        if target_link:
            extracted = fetch_url_content(target_link, max_chars=8000)
            if extracted:
                live_context = f"\nFONTE ORIGINAL ({target_link}):\n{extracted}\n"

        tone_desc = TONE_GUIDES.get(tone, f"Tom {tone}")
        obj_desc = OBJECTIVE_GUIDES.get(content_objective, content_objective)
        voice_desc = "Primeira pessoa do plural (nós, nossa equipe) representando a empresa." if voice_mode == "corporate" else "Primeira pessoa do singular (eu) como liderança executiva."

        prompt = (
            f"Você é redator sênior de LinkedIn B2B em Português do Brasil.\n"
            f"{self._brand_context()}\n{live_context}\n"
            f"TEMA: {topic}\n"
            f"FORMATO: {format_type} | TOM: {tone_desc}\n"
            f"VOZ: {voice_desc} | OBJETIVO: {obj_desc}\n"
            "REGRAS:\n"
            "- Escreva texto pronto para LinkedIn (sem markdown ** ou ###), parágrafos curtos, gancho forte na 1ª linha.\n"
            "- Termine com uma pergunta instigante para gerar comentários e até 3 hashtags relevantes.\n"
            'Retorne APENAS JSON: {"content": "...", "image_prompt": "English photorealistic visual prompt (NO text)", "headline": "Título curto PT-BR"}'
        )

        if web_research and not live_context:
            raw = self._ask_search(prompt, temperature=0.75, search_query=topic)
            parsed = parse_llm_json(raw, expect="object")
        else:
            parsed = self._ask_json(prompt, temperature=0.75, expect="object")

        if isinstance(parsed, dict) and parsed.get("content"):
            content = _clean_post_content(str(parsed["content"]))
            image_prompt = str(parsed.get("image_prompt") or "").strip()
            headline = str(parsed.get("headline") or topic)[:90]
        else:
            content = _clean_post_content(self._ask_text(prompt, temperature=0.75))
            image_prompt = ""
            headline = topic[:90]

        if not image_prompt:
            image_prompt = self._build_visual_prompt(topic, content, art_style=art_style)

        image_b64, image_mime, used_img_model = ("", "image/jpeg", "")
        if media_type != "none":
            image_b64, image_mime, used_img_model = self._generate_visual(
                image_prompt, pt_title=headline, overlay_style=overlay_style
            )

        return {
            "content": content,
            "image_prompt": image_prompt,
            "image_base64": image_b64,
            "image_mime": image_mime,
            "media_type": media_type,
            "model": self.model,
            "image_model": used_img_model,
        }

    def regenerate_media_from_revised_text(
        self,
        revised_text: str,
        media_type: str = "image",
        overlay_style: str = "photo_pure",
        art_style: str = "auto",
        topic: str = "",
        tone: str = "visionario",
        content_objective: str = "corporativo_sales",
    ) -> dict:
        headline = topic or (revised_text.strip().split("\n")[0][:85] if revised_text else "VisionAI Insights")
        image_prompt = self._build_visual_prompt(headline, revised_text, art_style=art_style)
        image_b64, image_mime, used_img_model = self._generate_visual(
            image_prompt, pt_title=headline, overlay_style=overlay_style
        )
        return {
            "image_prompt": image_prompt,
            "image_base64": image_b64,
            "image_mime": image_mime,
            "media_type": media_type,
            "image_model": used_img_model,
            "model": self.model,
        }

    # ── Review, Analytics, Strategy & Hashtags ───────────────────────────────
    def review_post(self, draft: str) -> dict:
        prompt = (
            f"Revise este rascunho de post LinkedIn B2B.\n{self._brand_context()}\n"
            f"RASCUNHO:\n{draft}\n"
            'Retorne APENAS JSON: {"score": 0-100, "strengths": ["..."], "improvements": ["..."], "revised_version": "..."}'
        )
        parsed = self._ask_json(prompt, temperature=0.4, expect="object", tier="fast")
        if isinstance(parsed, dict) and parsed.get("revised_version"):
            return {**parsed, "model": self.model}
        return {"score": 75, "strengths": [], "improvements": [], "revised_version": draft, "model": self.model}

    def analyze_analytics(self, analytics_data: dict) -> str:
        prompt = (
            f"Analise estas métricas de LinkedIn B2B e gere recomendações executivas acionáveis em PT-BR (máximo 5 tópicos curtos).\n"
            f"{self._brand_context()}\nDADOS:\n{json.dumps(analytics_data, ensure_ascii=False)[:4000]}"
        )
        return self._ask_text(prompt, temperature=0.5, tier="fast", max_tokens=3072)

    def analyze_followers(self, follower_data: dict) -> str:
        prompt = (
            f"Analise o perfil demográfico de seguidores desta página LinkedIn B2B em PT-BR (máximo 5 tópicos curtos).\n"
            f"{self._brand_context()}\nSEGUIDORES:\n{json.dumps(follower_data, ensure_ascii=False)[:4000]}"
        )
        return self._ask_text(prompt, temperature=0.5, tier="fast", max_tokens=3072)

    def generate_content_strategy(self, kpis: dict, period_days: int = 30) -> dict:
        prompt = (
            f"Crie um plano editorial LinkedIn B2B para os próximos {period_days} dias.\n"
            f"{self._brand_context()}\nKPIs ATUAIS: {json.dumps(kpis, ensure_ascii=False)}\n"
            'Retorne APENAS JSON: {"summary": "...", "pillars": ["..."], "weekly_schedule": [{"week": 1, "theme": "...", "posts": ["..."]}]}'
        )
        parsed = self._ask_json(prompt, temperature=0.7, expect="object")
        if isinstance(parsed, dict) and parsed:
            return {**parsed, "model": self.model}
        return {"summary": self._ask_text(prompt, temperature=0.7), "model": self.model}

    def generate_dashboard_insight(self, summary: dict) -> str:
        prompt = (
            "Em até 3 frases objetivas em Português do Brasil, destaque o principal insight executivo e a próxima ação "
            f"para estes KPIs de LinkedIn: {json.dumps(summary.get('kpis', {}), ensure_ascii=False)}"
        )
        return self._ask_text(prompt, temperature=0.4, tier="fast", max_tokens=600)

    def analyze_single_post(self, post_content: str, post_metrics: Optional[dict] = None) -> str:
        prompt = (
            f"Faça um diagnóstico objetivo (gancho, clareza B2B, CTA e melhoria imediata) deste post em PT-BR:\n"
            f"POST:\n{post_content}\nMÉTRICAS: {json.dumps(post_metrics or {}, ensure_ascii=False)}"
        )
        return self._ask_text(prompt, temperature=0.5, tier="fast")

    def generate_hashtags(self, topic: str, count: int = 8) -> List[str]:
        prompt = (
            f"Gere exatamente {count} hashtags estratégicas de LinkedIn B2B para o tema: '{topic}'.\n"
            'Retorne APENAS um array JSON de strings começando com "#".'
        )
        parsed = self._ask_json(prompt, temperature=0.5, expect="array", tier="fast")
        if isinstance(parsed, list) and parsed:
            return [str(h) if str(h).startswith("#") else f"#{h}" for h in parsed[:count]]
        return ["#InteligenciaArtificial", "#EdgeAI", "#InovacaoB2B"]

    # ── Web Trends & Academic Papers ─────────────────────────────────────────
    def fetch_web_trends(self, query: Optional[str] = None, force_refresh: bool = False) -> dict:
        def _is_valid_trend(item: dict) -> bool:
            title = str(item.get("title") or "").strip()
            summary = str(item.get("summary") or "").strip()
            return len(title) >= 8 and title not in {"...", "Título"} and summary != "..."

        with db_session() as db:
            # Purge any placeholder rows previously persisted
            db.query(WebTrendItem).filter(WebTrendItem.title.in_(["...", ""])).delete(synchronize_session=False)
            db.commit()

            if not force_refresh:
                existing = (
                    db.query(WebTrendItem)
                    .filter(WebTrendItem.used == False)
                    .order_by(WebTrendItem.created_at.desc())
                    .limit(12)
                    .all()
                )
                if existing:
                    return {"trends": [_serialize_trend(t) for t in existing], "source": "cache"}

            focus = f" sobre '{query}'" if query else " sobre IA Corporativa, Edge AI, Visão Computacional e EdTech"
            prompt = (
                f"Com base nas notícias reais coletadas acima, sintetize 6 tendências B2B concretas em Português do Brasil{focus} para o público abaixo.\n"
                f"{self._brand_context()}\n"
                "REGRAS: NUNCA retorne '...' ou placeholders. Use títulos, resumos e URLs reais das notícias.\n"
                'Responda APENAS um array JSON com objetos contendo as chaves: "title", "category", "summary", "impact_b2b", "suggested_topic", "source_url".'
            )
            raw = self._ask_search(prompt, temperature=0.5, search_query=query or "Inteligencia Artificial B2B Edge AI")
            parsed = parse_llm_json(raw, expect="array") or []

            saved_items: List[dict] = []
            for item in parsed[:8]:
                if not isinstance(item, dict) or not _is_valid_trend(item):
                    continue
                exists = db.query(WebTrendItem).filter(WebTrendItem.title == item["title"]).first()
                if exists:
                    continue
                src_url = str(item.get("source_url") or "").strip()
                if src_url == "https://...":
                    src_url = ""
                row = WebTrendItem(
                    title=str(item.get("title", ""))[:250],
                    category=str(item.get("category", "Mercado IA"))[:80],
                    summary=str(item.get("summary", "")),
                    impact_b2b=str(item.get("impact_b2b", "")),
                    suggested_topic=str(item.get("suggested_topic") or item.get("title", "")),
                    source_url=src_url,
                    used=False,
                )
                db.add(row)
                db.flush()
                saved_items.append(_serialize_trend(row))
            db.commit()

            if saved_items:
                return {"trends": saved_items, "source": "live"}

            fallback = (
                db.query(WebTrendItem)
                .filter(WebTrendItem.used == False)
                .order_by(WebTrendItem.created_at.desc())
                .limit(12)
                .all()
            )
            return {"trends": [_serialize_trend(t) for t in fallback], "source": "cache"}

    def mark_trend_used(self, trend_id: Optional[int] = None, topic: Optional[str] = None) -> bool:
        with db_session() as db:
            target = None
            if trend_id:
                target = db.query(WebTrendItem).filter_by(id=trend_id).first()
            elif topic:
                target = db.query(WebTrendItem).filter(
                    (WebTrendItem.suggested_topic == topic) | (WebTrendItem.title == topic)
                ).first()
            if not target:
                return False
            target.used = True
            db.commit()
            return True

    def _translate_papers_to_ptbr(self, raw_papers: List[dict]) -> List[dict]:
        if not raw_papers:
            return []
        translated: List[dict] = []
        for idx in range(0, len(raw_papers), 2):
            chunk = raw_papers[idx:idx + 2]
            batch = []
            for pos, p in enumerate(chunk):
                pdf_text = fetch_url_content(p.get("paper_url", ""), max_chars=2500)
                batch.append({
                    "index": pos,
                    "original_title": p.get("title", ""),
                    "original_summary": p.get("summary", ""),
                    "real_pdf_text": pdf_text[:2000],
                })
            prompt = (
                "Traduza e sintetize os papers abaixo para Português do Brasil com foco técnico-executivo B2B.\n"
                f"PAPERS:\n{json.dumps(batch, ensure_ascii=False)}\n"
                'Retorne APENAS um array JSON: [{"index": 0, "title": "...", "summary": "...", "pdf_preview_ptbr": "..."}]'
            )
            parsed = self._ask_json(prompt, temperature=0.2, expect="array", tier="fast") or []
            by_idx = {str(item.get("index")): item for item in parsed if isinstance(item, dict)}
            for pos, orig in enumerate(chunk):
                t = by_idx.get(str(pos))
                if t and t.get("title"):
                    translated.append({
                        **orig,
                        "title": t["title"],
                        "summary": t.get("summary", orig.get("summary", "")),
                        "pdf_preview_ptbr": t.get("pdf_preview_ptbr", t.get("summary", "")),
                    })
                else:
                    translated.append(orig)
        return translated

    def fetch_huggingface_trending_papers(self, query: Optional[str] = None) -> dict:
        if query and query.strip():
            papers = search_arxiv_papers(query.strip(), limit=5)
        else:
            papers = fetch_huggingface_daily_papers(limit=5)

        if papers:
            papers = self._translate_papers_to_ptbr(papers)
        return {"ok": True, "count": len(papers), "papers": papers}

    # ── Carousel PDF Generation ──────────────────────────────────────────────
    def generate_carousel_pdf(
        self,
        topic: str,
        slide_count: int = 5,
        tone: str = "provocativo",
        content_objective: str = "lideranca_pensamento",
        art_style: str = "tech_modern",
        overlay_style: str = "cyberpunk_neon",
        target_audience: str = "",
        web_research: bool = False,
        source_url: str = "",
    ) -> dict:
        dna = get_brand_dna_dict()
        audience = (target_audience or "").strip() or dna["target_audience"]
        tone_desc = TONE_GUIDES.get(tone, tone)
        obj_desc = OBJECTIVE_GUIDES.get(content_objective, content_objective)

        target_link = (source_url or "").strip() or extract_first_url(topic)
        research_context = ""
        if target_link:
            extracted = fetch_url_content(target_link, max_chars=4000)
            if extracted:
                research_context = f"\nFONTE ({target_link}):\n{extracted}\n"
        elif web_research:
            search_raw = self._ask_search(
                f"Resuma 4 fatos/métricas recentes em PT-BR sobre: {topic}",
                temperature=0.4,
                search_query=topic,
            )
            research_context = f"\nDADOS RECENTES DA WEB:\n{search_raw[:2500]}\n"

        prompt = (
            f"Crie o roteiro de um Carrossel LinkedIn B2B com EXATAMENTE {slide_count} slides em PT-BR sobre: \"{topic}\".\n"
            f"{self._brand_context()}PÚBLICO: {audience}\nTOM: {tone_desc}\nOBJETIVO: {obj_desc}\n{research_context}\n"
            'Retorne APENAS JSON: {"caption": "Texto completo do post acompanhando o carrossel", '
            '"cover_image_prompt": "English photorealistic background visual prompt (NO text)", '
            '"slides": [{"title": "...", "subtitle": "...", "bullets": ["...", "..."], "kpi_highlight": "..."}]}'
        )
        parsed = self._ask_json(prompt, temperature=0.7, expect="object") or {}
        slides = parsed.get("slides") if isinstance(parsed, dict) else None
        if not isinstance(slides, list) or not slides:
            slides = [{"title": topic[:60], "subtitle": f"Slide {i}", "bullets": ["Insight executivo B2B"], "kpi_highlight": ""} for i in range(1, slide_count + 1)]

        slide_images: Dict[int, Tuple[str, str]] = {}
        cover_prompt = str(parsed.get("cover_image_prompt") or "").strip()
        if not cover_prompt:
            cover_prompt = self._build_visual_prompt(topic, slides[0].get("title", topic), art_style=art_style)
        img_bytes, _ = self.gateway.generate_image_bytes(f"{cover_prompt}, NO text, NO words, dark background")
        if img_bytes:
            cover_b64, cover_mime = composite_creative(img_bytes, "", dna, overlay_style="photo_pure")
            slide_images[1] = (cover_b64, cover_mime)

        pdf_b64, previews_b64 = render_carousel_pdf(
            slides=slides[:slide_count],
            brand_dna=dna,
            overlay_style=overlay_style,
            slide_images=slide_images,
        )
        caption = _clean_post_content(str(parsed.get("caption") or f"✦ {topic}\n\nConfira a análise completa no carrossel abaixo."))
        return {
            "pdf_base64": pdf_b64,
            "slides_preview": previews_b64,
            "slides": slides[:slide_count],
            "caption": caption,
            "slides_count": len(slides[:slide_count]),
            "model": self.model,
        }

    # ── Document to Posts ────────────────────────────────────────────────────
    def parse_document_to_posts(self, document_text: str) -> dict:
        prompt = (
            f"Desmembre o documento corporativo abaixo em 3 a 5 posts independentes para LinkedIn B2B em PT-BR.\n"
            f"{self._brand_context()}\nDOCUMENTO:\n{(document_text or '')[:10000]}\n"
            'Retorne APENAS JSON: {"summary": "...", "posts": [{"title": "...", "angle": "...", "content": "..."}]}'
        )
        parsed = self._ask_json(prompt, temperature=0.65, expect="object")
        if isinstance(parsed, dict) and isinstance(parsed.get("posts"), list):
            for p in parsed["posts"]:
                if isinstance(p, dict) and p.get("content"):
                    p["content"] = _clean_post_content(str(p["content"]))
            return {**parsed, "model": self.model}
        return {"summary": "Documento processado", "posts": [], "model": self.model}
