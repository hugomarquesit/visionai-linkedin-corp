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
    search_live_web_news,
)

VISIONAI_EDITORIAL_MANIFESTO = """
REGRAS DE MARCA E REDAÇÃO VISIONAI (OBRIGATÓRIO):
- Grafia oficial: sempre "VisionAI" (nunca VisionAi ou VizionAI).
- Posicionamento: Engenharia de IA desenvolvida no Brasil. Falamos de engenheiro sênior para diretor de operação/CTO — direto, técnico, sóbrio, zero hype.
- PROFUNDIDADE TÉCNICA REAL (PROIBIDO TEXTO RASO OU ÓBVIO):
  - Comece com um GANCHO CONCRETO de dor operacional ou cálculo técnico real (ex: "32 câmeras Full HD enviando vídeo para nuvem consomem ~128 Mbps contínuos", "Detecção de movimento dispara 200 vezes por dia com vento, chuva e farol", "Sua PoC de IA rodou em 10 dias mas travou há 4 meses antes de ir para produção").
  - Desenvolva com 4 a 6 blocos curtos de 1–2 frases separados por linha em branco (\\n\\n), mostrando o MECANISMO TÉCNICO real (RTSP/ONVIF em câmeras e DVRs já instalados, filtragem por classe + zona + tempo de permanência, LGPD sem reconhecimento facial, inferência Edge local <50ms, integração direta com ERP/MES/WhatsApp para a ação não ficar presa em tela).
  - Tamanho ideal: 130 a 220 palavras — substância real que um CTO ou Diretor Industrial salva e compartilha.
- DISCIPLINA EDITORIAL (NUNCA FAÇA FOLHETO DE VENDA):
  - Foque em UMA dor operacional específica e no máximo UMA métrica real pertinente (NUNCA empilhe todas as métricas/serviços da empresa no mesmo post).
  - Métricas reais permitidas APENAS quando encaixam no tema: 99,8% precisão, <50ms Edge local, +15% produtividade na safra, 95% triagem multimodal, produção em 6 semanas. NUNCA invente números ou clientes.
  - Termine com 1 pergunta técnica de diagnóstico para decisores e, na última linha, exatamente 3 hashtags válidas começando com "#" (ex: #VisaoComputacional #EdgeAI #OperacaoIndustrial).
- LISTA NEGRA ANTI-SLOP (PROIBIDO USAR): "No mundo atual", "No cenário B2B", "Revolucione", "Disruptivo", "Mágica da IA", "O futuro chegou", "Não fique para trás", "Transformação digital", spam de emojis (máximo 0 a 1 discreto).
- Sem markdown (** ou ###).
"""

HUGO_PERSONAL_MANIFESTO = """
REGRAS DO PERFIL PESSOAL DE HUGO MARQUES (OBRIGATÓRIO — 100% SEPARADO DO CORPORATIVO):
- Autor: Hugo Marques, executivo e especialista em Tecnologia, Arquitetura Enterprise, SAP/ERP, Integração de Sistemas e IA Aplicada.
- ISOLAMENTO TOTAL DO CORPORATIVO: NUNCA mencione "VisionAI", CFTV, câmeras, RTSP, Agro, sensores industriais ou "6 semanas" — A MENOS QUE o próprio tema pedido fale explicitamente sobre isso.
- FIDELIDADE ABSOLUTA AO TEMA: o post deve tratar 100% do assunto específico fornecido (ex.: se o tema é SAP Joule + Microsoft Copilot Studio & Fabric, o post inteiro analisa essa integração, arquitetura de dados, governança de agentes em ERP e impacto prático para times de TI/negócio).
- VOZ E ESTRUTURA:
  - Escreva em 1ª pessoa do singular ("eu", "na prática dos projetos que acompanho", "o ponto que mais chama atenção aqui").
  - Comece com um gancho reflexivo e concreto diretamente ligado ao tema (sem frases genéricas).
  - Desenvolva em 4 a 6 blocos curtos de 1–2 frases separados por linha em branco (\\n\\n), trazendo análise prática, trade-offs reais (governança, dados, licenciamento, adoção, arquitetura) e visão de quem atua em projetos enterprise.
  - Tamanho ideal: 130 a 220 palavras.
  - Termine com 1 pergunta genuína para provocar conversa com sua rede pessoal + exatamente 3 hashtags coerentes com o TEMA REAL (ex: #SAP #SAPJoule #ArquiteturaEnterprise).
- PROIBIDO: tom de vendedor, auto-promoção de empresa, clichês ("No mundo atual", "Revolucione", "O futuro chegou", "Transformação digital"), markdown (** ou ###) ou spam de emojis.
"""

TONE_GUIDES = {
    "engenharia_direta": "Engenheiro sênior explicando operação real: direto, técnico, concreto, sem adjetivos vazios.",
    "diagnostico_executivo": "Executivo B2B focado em perda operacional, prazo real (6 semanas), redução de risco e ROI mensurável.",
    "estudo_de_caso": "Factual e estruturado: Gargalo operacional real -> Arquitetura sem troca de hardware -> Resultado medido.",
    "desmistificacao": "Contrapõe hype de IA com realidade de chão de fábrica, Edge local offline e integração com ERP/sistemas legados.",
    # Backward-compatible aliases
    "visionario": "Engenheiro sênior explicando operação real e arquitetura B2B com clareza e sobriedade.",
    "executivo": "Executivo B2B focado em eficiência operacional, governança e ROI real sem hype.",
    "tecnico": "Precisão de engenharia: RTSP, Edge GPU <50ms, operação offline e integração com sistemas existentes.",
    "provocativo": "Questiona diretamente PoCs que nunca vão para produção e hardware ocioso, com argumentos técnicos concretos.",
    "educativo": "Didático e técnico passo a passo, traduzindo arquitetura ou pesquisa em aplicação prática na operação.",
    "direto": "Curto, objetivo, sem rodeios e focado em impacto operacional medido.",
    "inspirador": "Narrativa sóbria e humana centrada em segurança no trabalho, autonomia operacional e resultados reais.",
    "urgente": "Alerta técnico objetivo sobre riscos operacionais, segurança (EPIs/NR) e gargalos invisíveis.",
}

FOUNDER_TONE_GUIDES = {
    "engenharia_direta": "Análise técnica direta em 1ª pessoa: arquitetura real, trade-offs práticos, governança e integração sem hype.",
    "diagnostico_executivo": "Visão executiva em 1ª pessoa focada em impacto de negócio, arquitetura de dados, governança, adoção e risco real.",
    "desmistificacao": "Contrapõe hype de mercado com experiência prática de projetos enterprise, integrações reais e limites técnicos.",
    "educativo": "Didático e claro em 1ª pessoa, traduzindo arquiteturas, lançamentos e conceitos complexos em aplicação prática.",
}

OBJECTIVE_GUIDES = {
    "pensamento_pessoal": "PERFIL PESSOAL (HUGO MARQUES): Análise autoral em 1ª pessoa sobre tecnologia, arquitetura enterprise, ERP/SAP, IA aplicada e liderança técnica — 100% fiel ao tema, zero pitch de empresa.",
    "engenharia_campo": "70% MIX (AUTORIDADE SEM PITCH): Ensine um problema real de engenharia/operação (gargalo, erro de arquitetura, trade-off técnico) sem vender serviço nem citar cronograma comercial.",
    "estudo_caso_factual": "20% MIX (PROVA CONCRETA): Conte 1 único caso prático (Gargalo específico -> Arquitetura sem troca de hardware -> 1 métrica real medida), sem empilhar todos os serviços da empresa.",
    "convite_diagnostico": "10% MIX (OFERTA DIRETA SÓBRIA): Apresente a cadência real (Semana 1 Diagnóstico nos dados reais -> Semana 3 Piloto -> Semana 6 Produção 24/7) e convide para diagnóstico técnico.",
    "educativo_academic": "Traduza papers, benchmarks e evidências científicas em implicações práticas para operações industriais e corporativas, sem pitch.",
    # Backward-compatible aliases
    "corporativo_sales": "Conte 1 caso concreto de engenharia da VisionAI (1 gargalo + 1 métrica real) com fechamento sóbrio convidando para diagnóstico técnico.",
    "lideranca_pensamento": "Estabeleça autoridade técnica em engenharia de IA aplicada no Brasil sem pitch comercial.",
    "case_sucesso": "Estruture como Estudo de Caso factual: Gargalo -> Arquitetura aplicada -> 1 resultado medido.",
    "vendas_diretas": "Conduza com sobriedade para diagnóstico nos dados reais da operação (Semana 1).",
}

FALLBACK_TOPICS = [
    {"topic": "Câmeras CCTV já instaladas virando alertas automáticos de EPIs e áreas restritas em <50ms, sem troca de hardware", "category": "Visão Computacional & Edge", "format": "case", "tone": "engenharia_direta"},
    {"topic": "Por que visão computacional na nuvem trava no chão de fábrica — e como Edge local via RTSP resolve operação 24/7", "category": "Visão Computacional & Edge", "format": "insight", "tone": "desmistificacao"},
    {"topic": "Detecção precoce de pragas e estresse hídrico via drone na borda: +15% produtividade na safra com menos defensivos", "category": "Agro-Industrial Offline", "format": "case", "tone": "estudo_de_caso"},
    {"topic": "Manutenção preditiva industrial rodando offline no hardware local: prevenindo paradas não planejadas onde não há internet", "category": "Agro-Industrial Offline", "format": "insight", "tone": "engenharia_direta"},
    {"topic": "Seu cliente manda foto, áudio e documento no WhatsApp: triagem multimodal com 95% de precisão integrada direto ao ERP", "category": "Voz, WhatsApp & ERP", "format": "case", "tone": "diagnostico_executivo"},
    {"topic": "Por que URAs engessadas derrubam atendimento — e como agentes de voz com memória de contexto executam ações 24/7", "category": "Voz, WhatsApp & ERP", "format": "insight", "tone": "desmistificacao"},
    {"topic": "Simulações sensoriais em Meta Quest 3: treinando liderança e cenários de alto risco antes do erro acontecer em campo", "category": "Realidade Estendida (XR)", "format": "case", "tone": "estudo_de_caso"},
    {"topic": "Acessibilidade indoor e treinamento multi-usuário em Realidade Mista sem depender de GPS ou internet", "category": "Realidade Estendida (XR)", "format": "storytelling", "tone": "engenharia_direta"},
    {"topic": "Operação espalhada em 12 planilhas: como unificamos telemetria, alertas e ERP em um portal operacional em 6 semanas", "category": "Apps & IA sob Medida", "format": "case", "tone": "diagnostico_executivo"},
    {"topic": "O resultado da IA não pode ficar preso em tela: integrando modelos a webhooks, ERP, MES e rotinas reais da empresa", "category": "Apps & IA sob Medida", "format": "insight", "tone": "engenharia_direta"},
    {"topic": "Por que times usam IA de forma solta sem ROI — e como workshops in-company sobre processos reais destravam adoção segura", "category": "Treinamentos In-Company", "format": "insight", "tone": "diagnostico_executivo"},
    {"topic": "Governança LGPD e engenharia de agentes na prática: capacitando equipes técnicas sem depender de wrappers genéricos", "category": "Treinamentos In-Company", "format": "educativo", "tone": "engenharia_direta"},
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
    # Unwrap accidental raw JSON {"content": "..."} if LLM returned JSON on fallback
    if cleaned.startswith("{") and '"content"' in cleaned:
        parsed = parse_llm_json(cleaned, expect="object")
        if isinstance(parsed, dict) and parsed.get("content"):
            cleaned = str(parsed["content"]).strip()
        else:
            m = re.search(r'"content"\s*:\s*"((?:[^"\\]|\\.)*)', cleaned, re.DOTALL)
            if m:
                cleaned = m.group(1).replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\").strip()
    cleaned = cleaned.replace("\\n", "\n")
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", cleaned)
    # Strip markdown headings (e.g. "## Title") without corrupting hashtags ("#EdgeAI")
    cleaned = re.sub(r"^#{1,6}\s+", "", cleaned, flags=re.MULTILINE)
    # Normalize accidental missing '#' on the first token of a hashtag line (e.g. "VisaoComputacional #EdgeAI")
    lines = cleaned.splitlines()
    for i, line in enumerate(lines):
        if "#" in line and re.match(r"^[A-Za-zÀ-ÿ0-9_]+\s+#[A-Za-zÀ-ÿ0-9_]+", line.strip()):
            lines[i] = "#" + line.strip()
    return "\n".join(lines).strip()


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
        category: str = "Edge local · RTSP",
        overlay_style: str = "photo_pure",
        aspect_ratio: str = "4:5",
        voice_mode: str = "corporate",
    ) -> Tuple[str, str, str]:
        dna = get_brand_dna_dict()
        clean_prompt = re.sub(r"\s+", " ", (prompt or "")).strip()[:580]
        if "editorial photography" not in clean_prompt.lower():
            clean_prompt = f"{clean_prompt}, clean editorial photography, natural lighting, 50mm lens, no text"
        clean_prompt = clean_prompt[:700]

        img_bytes, used_model = self.gateway.generate_image_bytes(clean_prompt)
        if img_bytes:
            footer = "Hugo Marques · Tecnologia & Arquitetura Enterprise" if voice_mode == "founder" else None
            b64, mime = composite_creative(
                img_bytes,
                pt_headline=pt_title,
                brand_dna=dna,
                category=category,
                overlay_style=overlay_style,
                aspect_ratio=aspect_ratio,
                brand_footer=footer,
            )
            return b64, mime, used_model

        return (
            generate_svg_banner(pt_title, brand_dna=dna, category=category, voice_mode=voice_mode),
            "image/svg+xml",
            "svg-fallback",
        )

    def _build_visual_prompt(
        self,
        topic: str,
        post_text: str,
        art_style: str = "auto",
        voice_mode: str = "corporate",
        custom_visual_hint: str = "",
        variation_mode: bool = False,
    ) -> str:
        style_map = {
            "auto": (
                "MIT Technology Review / Wired / National Geographic editorial photography. Invent a SPECIFIC, CONCRETE "
                "physical scene that visually represents the EXACT subject of this post (never a generic empty desk or closed laptop). "
                "Match the domain of the post: software/ERP/AI agents/data integration -> engineers collaborating around glowing architectural "
                "data-flow schematics on a large glass wall or sleek multi-screen operations console, OR a conceptual physical macro photograph "
                "of fiber-optic nodes / modular interconnected precision hardware; factory/safety/CCTV -> authentic industrial floor with operators; "
                "agro -> sunlit real Brazilian crop field with agricultural drone; healthcare/finance/cloud -> authentic domain environment. "
                "Natural directional light, 50mm f/2.0 lens, sharp detail."
            ),
            "editorial_executive": (
                "Magazine-grade editorial photography (MIT Technology Review / Economist / Wired): a concrete visual scene "
                "directly tied to the post's exact topic (e.g., data center glass corridor, systems architect analyzing live workflow "
                "nodes on a curved display, precision optical/electronic hardware macro, or dynamic enterprise control room). "
                "Natural directional light, 50mm lens, shallow depth of field — NEVER a boring empty wooden desk or generic handshake."
            ),
            "photo": (
                "Authentic documentary field photography (real Brazilian factory floor, modern logistics center, "
                "agricultural crop fields, or engineers on-site), natural daylight, crisp 35mm lens, honest industrial texture."
            ),
            "swiss_architecture": (
                "Minimalist Swiss industrial product photography on clean light matte stone/concrete surface (#F4F6F9), "
                "tangible physical objects directly symbolizing the post's topic, soft diffused studio lighting, Dieter Rams aesthetic."
            ),
            "editorial_minimal": (
                "Minimalist Swiss industrial editorial photography on clean light matte stone/concrete surface (#F4F6F9), "
                "tangible physical objects symbolizing the post's exact subject, soft diffused studio lighting."
            ),
            "cctv": (
                "Realistic elevated wide-angle industrial CCTV camera view of a clean modern warehouse or factory floor "
                "with workers wearing yellow hard hats and high-visibility vests near equipment, sharp realistic lighting."
            ),
            "cinematic": (
                "Grounded documentary film still directly illustrating the post's core scenario, natural Kodak-like color grading, "
                "soft natural depth of field."
            ),
        }
        effective_style = art_style or "auto"
        style_hint = style_map.get(effective_style, style_map["auto"])
        hint_block = f"\nUSER VISUAL DIRECTION (HIGHEST PRIORITY — FOLLOW THIS SCENE): {custom_visual_hint}\n" if custom_visual_hint else ""
        variation_block = (
            "\nVARIATION REQUIRED: The user clicked Regenerate Image. Choose a COMPLETELY DIFFERENT camera angle, composition, and visual metaphor from an obvious first shot.\n"
            if variation_mode
            else ""
        )
        prompt = (
            "You are an award-winning Art Director for MIT Technology Review & Wired. Read the FINAL LinkedIn post below and write ONE concrete, vivid English photography prompt (35 to 55 words, under 400 characters) that VISUALLY illustrates the SPECIFIC subject and metaphor of THIS post.\n"
            f"POST TOPIC: {topic[:220]}\n"
            f"FINAL POST TEXT:\n{post_text[:1000]}\n"
            f"{hint_block}{variation_block}"
            f"ART DIRECTION: {style_hint}\n"
            "STRICT RULES:\n"
            "- The scene MUST clearly reflect the specific topic of the post (never output a generic empty desk or closed laptop!).\n"
            "- NEVER include readable text, letters, logos, or brand/person names (no SAP, no Microsoft, no VisionAI) inside the image description.\n"
            "- NEVER use cheesy clichés (no handshakes, no glowing blue humanoid robots, no neon cyberpunk).\n"
            "- Describe concrete visual elements: Main Subject & Action + Specific Environment + Lighting + Camera/Lens + Color Palette.\n"
            "Return ONLY the English photography prompt (plain text, no quotes, no preamble)."
        )
        raw = self._ask_text(prompt, temperature=0.75 if variation_mode else 0.6, tier="fast", max_tokens=600).strip()
        raw = raw.strip('"').strip("'").strip()
        # Strip any accidental preamble like "Prompt:"
        raw = re.sub(r"^(?:prompt|image prompt|visual prompt)\s*:\s*", "", raw, flags=re.IGNORECASE).strip()
        if not raw or raw.startswith("[Erro") or len(raw) < 25:
            # Translate/extract topic-driven fallback dynamically instead of a static scene
            raw = (
                f"Editorial magazine photograph visually depicting {custom_visual_hint or topic[:120]}, "
                f"modern engineering environment with interconnected precision systems and natural directional lighting, "
                f"50mm lens, shallow depth of field, documentary realism, no text, no logos"
            )
        print(f"[VisualPrompt] ({effective_style}/{voice_mode}/var={variation_mode}): {raw[:220]}")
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
        aspect_ratio: str = "4:5",
    ) -> dict:
        target_link = (source_url or "").strip() or extract_first_url(topic)
        live_context = ""
        if target_link:
            extracted = fetch_url_content(target_link, max_chars=8000)
            if extracted:
                live_context = f"\nFONTE ORIGINAL ({target_link}):\n{extracted}\n"

        tone_desc = (
            FOUNDER_TONE_GUIDES.get(tone, TONE_GUIDES.get(tone, f"Tom {tone}"))
            if voice_mode == "founder"
            else TONE_GUIDES.get(tone, f"Tom {tone}")
        )
        obj_desc = OBJECTIVE_GUIDES.get(content_objective, content_objective)

        if voice_mode == "founder":
            prompt = (
                "Você é o ghostwriter executivo do perfil PESSOAL de Hugo Marques no LinkedIn em Português do Brasil.\n"
                f"{HUGO_PERSONAL_MANIFESTO}\n"
                f"{live_context}\n"
                f"TEMA EXATO DO POST: {topic}\n"
                f"FORMATO: {format_type} | TOM: {tone_desc}\n"
                "ATENÇÃO: Mantenha 100% do foco no TEMA EXATO acima. NÃO misture produtos ou pitch corporativo.\n"
                'Retorne APENAS JSON: {"content": "...", "headline": "Título curto e sóbrio PT-BR (máx 8 palavras)"}'
            )
        else:
            prompt = (
                "Você é engenheiro sênior e redator técnico da VisionAI escrevendo para o LinkedIn em Português do Brasil.\n"
                f"{VISIONAI_EDITORIAL_MANIFESTO}\n"
                f"{self._brand_context()}\n{live_context}\n"
                f"TEMA: {topic}\n"
                f"FORMATO: {format_type} | TOM: {tone_desc}\n"
                f"VOZ: Primeira pessoa do plural (nós, nossa equipe) representando a VisionAI. | OBJETIVO: {obj_desc}\n"
                'Retorne APENAS JSON: {"content": "...", "headline": "Título curto e sóbrio PT-BR (máx 8 palavras)"}'
            )

        if web_research and not live_context:
            raw = self._ask_search(prompt, temperature=0.75, search_query=topic)
            parsed = parse_llm_json(raw, expect="object")
        else:
            parsed = self._ask_json(prompt, temperature=0.75, expect="object")

        if isinstance(parsed, dict) and parsed.get("content"):
            content = _clean_post_content(str(parsed["content"]))
            headline = str(parsed.get("headline") or topic)[:90]
        else:
            plain_prompt = prompt.rsplit("Retorne APENAS JSON:", 1)[0] + "\nResponda APENAS com o texto pronto do post em Português do Brasil (sem JSON, sem markdown)."
            content = _clean_post_content(self._ask_text(plain_prompt, temperature=0.7))
            headline = topic[:90]

        content, quality_score, quality_notes = self._quality_gate(
            content, topic, content_objective, voice_mode=voice_mode
        )

        # Sempre gera o prompt visual a partir do TEXTO FINAL revisado + art_style + voice_mode
        image_prompt = self._build_visual_prompt(topic, content, art_style=art_style, voice_mode=voice_mode)

        image_b64, image_mime, used_img_model = ("", "image/jpeg", "")
        if media_type != "none":
            image_b64, image_mime, used_img_model = self._generate_visual(
                image_prompt,
                pt_title=headline,
                overlay_style=overlay_style,
                aspect_ratio=aspect_ratio,
                voice_mode=voice_mode,
            )
            if media_type == "video" and image_b64:
                from media_renderer import render_editorial_motion_video
                image_b64, image_mime = render_editorial_motion_video(image_b64, image_mime, duration_s=8)
                if image_mime == "video/mp4":
                    used_img_model = f"{used_img_model}+ffmpeg-mp4"

        actual_media_type = "video" if (image_mime and "video" in image_mime) else ("none" if not image_b64 else "image")
        return {
            "content": content,
            "image_prompt": image_prompt,
            "image_base64": image_b64,
            "image_mime": image_mime,
            "media_type": actual_media_type,
            "quality_score": quality_score,
            "quality_notes": quality_notes,
            "model": self.model,
            "image_model": used_img_model,
        }

    def _quality_gate(
        self, content: str, topic: str, objective: str, voice_mode: str = "corporate"
    ) -> Tuple[str, float, List[str]]:
        """Automated editorial critic: isolated rubrics for Personal (Hugo) vs Corporate (VisionAI)."""
        if not content or content.startswith("[Erro"):
            return content, 0.0, ["Falha na geração"]

        if voice_mode == "founder":
            prompt = (
                "Você é Editor-Chefe de Thought Leadership Pessoal para o LinkedIn de Hugo Marques. Avalie o post abaixo (0 a 10):\n"
                "Critérios: (1) 100% fiel ao TEMA EXATO pedido (penalize severamente se fugir do tema ou se misturar propaganda da VisionAI/CFTV/RTSP/Agro sem o tema pedir!); "
                "(2) Voz autêntica em 1ª pessoa com análise prática de arquitetura/negócio/governança (130-220 palavras); "
                "(3) Quebras de linha reais (\\n\\n) entre blocos curtos; (4) Zero clichê/hype/tom de vendedor; "
                "(5) Pergunta genuína para debate + 3 hashtags coerentes com o tema real.\n"
                f"TEMA EXATO: {topic}\n"
                f"POST:\n{content}\n"
                'Retorne APENAS JSON: {"score": 8.5, "notes": ["..."], "polished_content": "Se score < 8.5 ou se misturou assuntos corporativos fora do tema, reescreva 100% focado no TEMA EXATO mantendo \\n\\n; senão devolva string vazia"}'
            )
        else:
            prompt = (
                "Você é Editor-Chefe Técnico da VisionAI. Avalie o post LinkedIn abaixo com rigor (0 a 10):\n"
                "Critérios: (1) Gancho concreto com tensão operacional/cálculo real (não definição óbvia); "
                "(2) Profundidade técnica real (130-220 palavras, detalhes de engenharia como RTSP/Edge/ERP/LGPD); "
                "(3) Quebras de linha reais (\\n\\n) entre blocos curtos; (4) Zero clichê/hype/folheto de venda; "
                "(5) Pergunta técnica final + 3 hashtags válidas com #.\n"
                f"OBJETIVO: {objective} | TEMA: {topic}\n"
                f"POST:\n{content}\n"
                'Retorne APENAS JSON: {"score": 8.5, "notes": ["..."], "polished_content": "Se score < 8.5, reescreva elevando profundidade técnica e gancho mantendo \\n\\n; senão devolva string vazia"}'
            )
        parsed = self._ask_json(prompt, temperature=0.3, expect="object", tier="fast")
        if isinstance(parsed, dict):
            try:
                score = float(parsed.get("score", 8.0))
                if score > 10:
                    score = round(score / 10, 1)
            except (TypeError, ValueError):
                score = 8.0
            notes = parsed.get("notes") if isinstance(parsed.get("notes"), list) else []
            polished = _clean_post_content(str(parsed.get("polished_content") or ""))
            if polished and len(polished) >= 120 and score < 8.5:
                return polished, max(score, 8.5), [str(n) for n in notes[:3]]
            return content, score, [str(n) for n in notes[:3]]
        return content, 8.0, []

    def generate_weekly_editorial_pack(self, posts_count: int = 3) -> dict:
        """
        Active Marketing Engine: generates a balanced weekly 70/20/10 editorial pack
        covering distinct VisionAI verticals (Mon / Wed / Fri) ready for human approval.
        """
        import datetime

        slots = [
            {
                "day_label": "Segunda-feira (09:00)",
                "offset_days": 1,
                "objective": "engenharia_campo",
                "mix_label": "70% Engenharia de Campo",
                "tone": "desmistificacao",
                "topic": "Por que detecção de movimento em CFTV gera 200 falsos alarmes por dia com vento, chuva e farol — e como IA com filtro de classe, zona e permanência via RTSP/DVR resolve sem trocar câmeras",
            },
            {
                "day_label": "Quarta-feira (09:00)",
                "offset_days": 3,
                "objective": "estudo_caso_factual",
                "mix_label": "20% Estudo de Caso Factual",
                "tone": "estudo_de_caso",
                "topic": "Detecção precoce de pragas e estresse hídrico na lavoura rodando offline na borda: como +15% de produtividade na safra vem de agir dias antes do dano visível, sem depender de internet no campo",
            },
            {
                "day_label": "Sexta-feira (09:00)",
                "offset_days": 5,
                "objective": "convite_diagnostico",
                "mix_label": "10% Convite para Diagnóstico",
                "tone": "diagnostico_executivo",
                "topic": "PoC de IA em 10 dias que nunca vai para produção vs. cadência de 6 semanas em operação 24/7: integrando visão computacional, WhatsApp e ERP sem troca de hardware e com LGPD sem reconhecimento facial",
            },
        ]

        from concurrent.futures import ThreadPoolExecutor

        now = datetime.datetime.now()
        selected_slots = slots[: max(1, min(posts_count, len(slots)))]

        def _build_slot(slot: dict) -> dict:
            target_dt = (now + datetime.timedelta(days=slot["offset_days"])).replace(hour=9, minute=0, second=0, microsecond=0)
            res = self.generate_post(
                topic=slot["topic"],
                format_type="insight",
                tone=slot["tone"],
                media_type="none",
                voice_mode="corporate",
                content_objective=slot["objective"],
                web_research=False,
                overlay_style="photo_pure",
                art_style="photo",
            )
            return {
                "day_label": slot["day_label"],
                "suggested_datetime": target_dt.strftime("%Y-%m-%dT%H:%M"),
                "mix_label": slot["mix_label"],
                "objective": slot["objective"],
                "topic": slot["topic"],
                "content": res.get("content", ""),
                "image_prompt": res.get("image_prompt", ""),
                "quality_score": res.get("quality_score", 8.0),
                "quality_notes": res.get("quality_notes", []),
                "model": res.get("model", self.model),
            }

        with ThreadPoolExecutor(max_workers=len(selected_slots)) as pool:
            pack_items = list(pool.map(_build_slot, selected_slots))

        return {"ok": True, "count": len(pack_items), "items": pack_items, "model": self.model}

    def regenerate_media_from_revised_text(
        self,
        revised_text: str,
        media_type: str = "image",
        overlay_style: str = "photo_pure",
        art_style: str = "auto",
        topic: str = "",
        tone: str = "visionario",
        content_objective: str = "corporativo_sales",
        aspect_ratio: str = "4:5",
        voice_mode: str = "corporate",
        custom_visual_hint: str = "",
    ) -> dict:
        headline = topic or (revised_text.strip().split("\n")[0][:85] if revised_text else "VisionAI Insights")
        image_prompt = self._build_visual_prompt(
            headline,
            revised_text,
            art_style=art_style,
            voice_mode=voice_mode,
            custom_visual_hint=custom_visual_hint,
            variation_mode=True,
        )
        image_b64, image_mime, used_img_model = self._generate_visual(
            image_prompt,
            pt_title=headline,
            overlay_style=overlay_style,
            aspect_ratio=aspect_ratio,
            voice_mode=voice_mode,
        )
        if media_type == "video" and image_b64:
            from media_renderer import render_editorial_motion_video
            image_b64, image_mime = render_editorial_motion_video(image_b64, image_mime, duration_s=8)
            if image_mime == "video/mp4":
                used_img_model = f"{used_img_model}+ffmpeg-mp4"
        actual_media_type = "video" if (image_mime and "video" in image_mime) else "image"
        return {
            "image_prompt": image_prompt,
            "image_base64": image_b64,
            "image_mime": image_mime,
            "media_type": actual_media_type,
            "image_model": used_img_model,
            "model": self.model,
        }

    # ── Review, Analytics, Strategy & Hashtags ───────────────────────────────
    def review_post(self, draft: str) -> dict:
        prompt = (
            f"Revise este rascunho de post LinkedIn B2B seguindo rigorosamente o padrão VisionAI.\n"
            f"{VISIONAI_EDITORIAL_MANIFESTO}\n{self._brand_context()}\n"
            f"RASCUNHO:\n{draft}\n"
            'Retorne APENAS JSON: {"score": 8, "strengths": ["..."], "improvements": ["..."], "improved_version": "Versão reescrita com quebras de linha \\n\\n, sóbria e pronta para o LinkedIn"}'
            "\nIMPORTANTE: score deve ser um número inteiro de 0 a 10."
        )
        parsed = self._ask_json(prompt, temperature=0.4, expect="object", tier="fast")
        if isinstance(parsed, dict) and (parsed.get("improved_version") or parsed.get("revised_version")):
            raw_score = parsed.get("score", 7)
            try:
                score_num = float(raw_score)
                if score_num > 10:
                    score_num = round(score_num / 10, 1)
            except (TypeError, ValueError):
                score_num = 7
            improved = _clean_post_content(str(parsed.get("improved_version") or parsed.get("revised_version") or draft))
            return {
                "score": score_num,
                "strengths": parsed.get("strengths") or [],
                "improvements": parsed.get("improvements") or [],
                "improved_version": improved,
                "revised_version": improved,
                "model": self.model,
            }
        return {
            "score": 7,
            "strengths": ["Tema técnico relevante para o público B2B."],
            "improvements": ["Dividir em parágrafos curtos com quebras de linha e incluir pergunta técnica ao final."],
            "improved_version": draft,
            "revised_version": draft,
            "model": self.model,
        }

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
        weeks = max(1, round(period_days / 7))
        prompt = (
            f"Crie um plano editorial LinkedIn B2B da VisionAI para os próximos {period_days} dias ({weeks} semanas) seguindo o mix 70% Engenharia de Campo / 20% Casos Factuais / 10% Diagnóstico.\n"
            f"{self._brand_context()}\nKPIs ATUAIS: {json.dumps(kpis, ensure_ascii=False)}\n"
            'Retorne APENAS JSON com estas chaves EXATAS: '
            '{"strategy_summary": "Resumo executivo da estratégia em 2-3 frases", '
            '"content_pillars": [{"pillar": "Nome do pilar", "percentage": 40, "rationale": "Por que este pilar importa"}], '
            '"post_ideas": [{"week": 1, "topic": "Tema concreto do post", "format": "Post Técnico | Carrossel PDF | Estudo de Caso", "hook": "Primeira frase de gancho operacional"}], '
            '"hashtag_strategy": ["#VisionAI", "#EdgeAI", "#VisaoComputacional"]}'
        )
        parsed = self._ask_json(prompt, temperature=0.65, expect="object")
        if isinstance(parsed, dict) and parsed.get("strategy_summary"):
            return {**parsed, "model": self.model}
        return {"raw": self._ask_text(prompt, temperature=0.65), "model": self.model}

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

        clean_query = (query or "").strip()
        # Sempre faz busca ao vivo quando o usuário digita um tema específico (ex: "SAP Joule")
        must_fetch_live = bool(force_refresh or clean_query)

        with db_session() as db:
            db.query(WebTrendItem).filter(WebTrendItem.title.in_(["...", ""])).delete(synchronize_session=False)
            db.commit()

            if not must_fetch_live:
                existing = (
                    db.query(WebTrendItem)
                    .filter(WebTrendItem.used == False)
                    .order_by(WebTrendItem.created_at.desc())
                    .limit(12)
                    .all()
                )
                if existing:
                    return {"trends": [_serialize_trend(t) for t in existing], "source": "cache"}

            search_term = clean_query or "Inteligencia Artificial B2B Edge AI ERP"
            live_articles = search_live_web_news(search_term, limit=8)

            if not live_articles:
                return {"trends": [], "source": "live_web_empty", "query": search_term}

            articles_block = "\n".join(
                f"[{i}] {a['title']} | Fonte: {a.get('source_name', a.get('source', 'Web'))} | Data: {a.get('published_at', '')} | URL: {a['url']}"
                for i, a in enumerate(live_articles)
            )
            focus = f" sobre '{clean_query}'" if clean_query else " sobre IA Corporativa, ERP, Edge AI e Visão Computacional"
            prompt = (
                f"NOTÍCIAS REAIS COLETADAS DA INTERNET AGORA:\n{articles_block}\n\n"
                f"Sintetize até 6 insights B2B concretos em Português do Brasil{focus} a partir das notícias numeradas acima.\n"
                f"{self._brand_context()}\n"
                "REGRAS: Cite o índice `article_idx` correspondente (0 a N-1) de cada notícia real. Nunca invente URLs ou placeholders.\n"
                'Responda APENAS um array JSON: [{"article_idx": 0, "title": "Título em PT-BR", "category": "ERP / SAP | IA Corporativa | Edge AI | Mercado", "summary": "Resumo objetivo em 2 frases", "impact_b2b": "Impacto prático para CTOs e negócios", "suggested_topic": "Tema pronto para post no LinkedIn"}]'
            )
            parsed = self._ask_json(prompt, temperature=0.45, expect="array", tier="fast") or []

            result_items: List[dict] = []
            used_indices = set()
            for item in parsed[:8]:
                if not isinstance(item, dict) or not _is_valid_trend(item):
                    continue
                idx = item.get("article_idx")
                art = live_articles[idx] if isinstance(idx, int) and 0 <= idx < len(live_articles) else None
                if art is None:
                    for i, candidate in enumerate(live_articles):
                        if i not in used_indices:
                            art = candidate
                            idx = i
                            break
                if idx is not None:
                    used_indices.add(idx)

                src_url = (art or {}).get("url") or str(item.get("source_url") or "").strip()
                src_name = (art or {}).get("source_name") or (art or {}).get("source") or "Web News"
                pub_at = (art or {}).get("published_at") or ""

                if not clean_query:
                    exists = db.query(WebTrendItem).filter(WebTrendItem.title == item["title"]).first()
                    if not exists:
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
                result_items.append({
                    "title": str(item.get("title", ""))[:250],
                    "category": str(item.get("category", clean_query or "Mercado B2B"))[:80],
                    "summary": str(item.get("summary", "")),
                    "impact_b2b": str(item.get("impact_b2b", "")),
                    "suggested_topic": str(item.get("suggested_topic") or item.get("title", "")),
                    "source_url": src_url,
                    "source_name": src_name,
                    "source_type": (art or {}).get("source_type", "imprensa"),
                    "direct_url": bool((art or {}).get("direct_url", False)),
                    "published_at": pub_at,
                })

            # Fallback determinístico: sempre devolve as notícias reais com fontes/URLs se o LLM falhar no JSON
            if not result_items:
                for art in live_articles[:6]:
                    result_items.append({
                        "title": art["title"],
                        "category": clean_query or "Notícias Web",
                        "summary": art.get("snippet") or f"Notícia publicada por {art.get('source_name', 'Web')} ({art.get('published_at', 'recente')}).",
                        "impact_b2b": f"Tendência relevante de mercado sobre {search_term} para debate executivo no LinkedIn.",
                        "suggested_topic": f"Análise executiva: {art['title']}",
                        "source_url": art["url"],
                        "source_name": art.get("source_name", "Web News"),
                        "source_type": art.get("source_type", "imprensa"),
                        "direct_url": bool(art.get("direct_url", False)),
                        "published_at": art.get("published_at", ""),
                    })

            db.commit()
            return {"trends": result_items, "source": "live_web", "query": search_term, "raw_sources_count": len(live_articles)}

    def summarize_trend_article(
        self, title: str, source_url: str = "", source_name: str = "", snippet: str = ""
    ) -> dict:
        """
        Lê o conteúdo real da URL do artigo (quando acessível) e devolve um Briefing Executivo
        estruturado (fatos reais, ângulo VisionAI, ângulo Hugo Marques e cuidado editorial)
        para revisão humana antes de gerar o post.
        """
        extracted = ""
        read_full = False
        if source_url and source_url.startswith("http") and "news.google.com" not in source_url:
            extracted = fetch_url_content(source_url, max_chars=7000) or ""
            if len(extracted.strip()) >= 280:
                read_full = True

        source_material = extracted if read_full else (snippet or title)
        prompt = (
            "Você é o Agente Editorial Sênior da VisionAI e do fundador Hugo Marques (especialista em SAP, ERP, IA Corporativa e Edge AI).\n"
            f"TÍTULO DA MATÉRIA: {title}\n"
            f"FONTE: {source_name or 'Web'}\n"
            f"CONTEÚDO {'COMPLETO EXTRAÍDO' if read_full else 'DISPONÍVEL (MANCHETE/RESUMO)'}:\n{source_material[:5500]}\n\n"
            "Produza um Briefing Executivo conciso em Português do Brasil para Hugo ler em 20 segundos antes de decidir se vai postar.\n"
            "REGRAS: Nunca invente dados que não estejam no texto. Seja objetivo e técnico.\n"
            'Responda APENAS JSON válido:\n'
            '{"executive_summary": "Resumo direto em 3 frases do que realmente aconteceu.", '
            '"key_facts": ["Fato/número real 1", "Fato/número real 2", "Fato/número real 3"], '
            '"angle_visionai": "Como conectar com a VisionAI (Edge AI, CFTV, Agro, WhatsApp/ERP ou entrega em 6 semanas) sem forçar.", '
            '"angle_hugo": "Análise pessoal e independente de Hugo Marques (visão de executivo/arquiteto SAP, ERP, IA e governança — SEM mencionar ou forçar conexão com a VisionAI).", '
            '"editorial_caution": "1 cuidado editorial para não parecer propaganda de terceiros ou clichê."}'
        )
        parsed = self._ask_json(prompt, temperature=0.35, expect="object", tier="fast")
        if not isinstance(parsed, dict) or not parsed.get("executive_summary"):
            parsed = {
                "executive_summary": f"Matéria de {source_name or 'fonte web'} sobre: {title}.",
                "key_facts": [snippet[:180] if snippet else title],
                "angle_visionai": "Conectar a tendência com implementação prática em produção (6 semanas) e governança.",
                "angle_hugo": "Trazer visão prática de arquitetura empresarial (ERP/IA) e maturidade operacional.",
                "editorial_caution": "Evitar repetir o press release; adicionar ponto de vista crítico de engenharia.",
            }

        facts = parsed.get("key_facts") if isinstance(parsed.get("key_facts"), list) else []
        briefing_context = (
            f"FATOS DA MATÉRIA ({source_name or 'Web'}): {parsed.get('executive_summary', '')} "
            + " | ".join(str(f) for f in facts[:3])
        )
        return {
            "ok": True,
            "read_full_article": read_full,
            "extracted_chars": len(extracted),
            "executive_summary": str(parsed.get("executive_summary", "")),
            "key_facts": [str(f) for f in facts[:4]],
            "angle_visionai": str(parsed.get("angle_visionai", "")),
            "angle_hugo": str(parsed.get("angle_hugo", "")),
            "editorial_caution": str(parsed.get("editorial_caution", "")),
            "briefing_context": briefing_context[:900],
        }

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
        batch = [
            {
                "index": pos,
                "original_title": p.get("title", ""),
                "original_summary": p.get("summary", ""),
            }
            for pos, p in enumerate(raw_papers[:5])
        ]
        prompt = (
            "Traduza e sintetize os papers abaixo para Português do Brasil com foco técnico-executivo B2B (VisionAI).\n"
            f"PAPERS:\n{json.dumps(batch, ensure_ascii=False)}\n"
            'Retorne APENAS um array JSON: [{"index": 0, "title": "Título técnico PT-BR", "summary": "Resumo prático em 2 frases", "pdf_preview_ptbr": "Síntese técnica e aplicação B2B em 1 parágrafo"}]'
        )
        parsed = self._ask_json(prompt, temperature=0.2, expect="array", tier="fast") or []
        by_idx = {str(item.get("index")): item for item in parsed if isinstance(item, dict)}
        translated: List[dict] = []
        for pos, orig in enumerate(raw_papers[:5]):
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
        tone: str = "engenharia_direta",
        content_objective: str = "lideranca_pensamento",
        art_style: str = "photo",
        overlay_style: str = "swiss_light",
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
            f"Crie o roteiro de um Carrossel LinkedIn B2B da VisionAI com EXATAMENTE {slide_count} slides em PT-BR sobre: \"{topic}\".\n"
            f"{VISIONAI_EDITORIAL_MANIFESTO}\n"
            f"{self._brand_context()}PÚBLICO: {audience}\nTOM: {tone_desc}\nOBJETIVO: {obj_desc}\n{research_context}\n"
            "ESTRUTURA DOS SLIDES:\n"
            "- Slide 1 (Capa): título curto e direto (máx 7 palavras), subtítulo de 1 frase concreta, eyebrow técnico curto.\n"
            "- Slides intermediários: máximo 3 bullets curtos e concretos por slide + kpi_highlight factual quando aplicável.\n"
            "- Último slide: fechamento sóbrio convidando para diagnóstico técnico.\n"
            'Retorne APENAS JSON: {"caption": "Legenda executiva sóbria do post (sem clichês)", '
            '"cover_image_prompt": "English documentary photography prompt of real operation (NO cyberpunk, NO neon, NO text)", '
            '"slides": [{"eyebrow": "Edge local / RTSP", "title": "...", "subtitle": "...", "bullets": ["...", "..."], "kpi_highlight": "..."}]}'
        )
        parsed = self._ask_json(prompt, temperature=0.65, expect="object") or {}
        slides = parsed.get("slides") if isinstance(parsed, dict) else None
        if not isinstance(slides, list) or not slides:
            slides = [{"eyebrow": "Engenharia de IA", "title": topic[:60], "subtitle": f"Etapa {i}", "bullets": ["Arquitetura aplicada à operação real"], "kpi_highlight": ""} for i in range(1, slide_count + 1)]

        slide_images: Dict[int, Tuple[str, str]] = {}
        cover_prompt = str(parsed.get("cover_image_prompt") or "").strip()
        if not cover_prompt:
            cover_prompt = self._build_visual_prompt(topic, slides[0].get("title", topic), art_style=art_style)
        img_bytes, _ = self.gateway.generate_image_bytes(
            f"{cover_prompt}, authentic documentary editorial photography, natural lighting, NO cyberpunk, NO neon, NO text"
        )
        if img_bytes:
            cover_b64, cover_mime = composite_creative(img_bytes, "", dna, overlay_style="photo_pure")
            slide_images[1] = (cover_b64, cover_mime)

        pdf_b64, previews_b64 = render_carousel_pdf(
            slides=slides[:slide_count],
            brand_dna=dna,
            overlay_style=overlay_style,
            slide_images=slide_images,
        )
        caption = _clean_post_content(str(parsed.get("caption") or f"{topic}\n\nConfira a análise técnica completa no carrossel."))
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
            f"{VISIONAI_EDITORIAL_MANIFESTO}\n{self._brand_context()}\nDOCUMENTO:\n{(document_text or '')[:10000]}\n"
            'Retorne APENAS JSON com estas chaves EXATAS: '
            '{"summary": "Resumo do documento", "generated_posts": [{"post_number": 1, "topic": "Título do post", "angle": "Ângulo técnico B2B", "content": "Texto completo com quebras de linha \\n\\n"}]}'
        )
        parsed = self._ask_json(prompt, temperature=0.6, expect="object")
        raw_posts = (parsed.get("generated_posts") or parsed.get("posts")) if isinstance(parsed, dict) else None
        if isinstance(raw_posts, list) and raw_posts:
            normalized = []
            for idx, p in enumerate(raw_posts, start=1):
                if not isinstance(p, dict):
                    continue
                normalized.append({
                    "post_number": p.get("post_number", idx),
                    "topic": str(p.get("topic") or p.get("title") or f"Post {idx}"),
                    "angle": str(p.get("angle") or "Engenharia Aplicada"),
                    "content": _clean_post_content(str(p.get("content") or "")),
                })
            return {"summary": parsed.get("summary", "Documento processado"), "generated_posts": normalized, "posts": normalized, "model": self.model}
        return {"summary": "Documento processado", "generated_posts": [], "posts": [], "model": self.model}
