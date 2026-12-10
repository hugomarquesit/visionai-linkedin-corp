# VisionAI Corporate LinkedIn Manager — Agent & Developer Guide (`AGENTS.md`)

> **Leia este arquivo antes de editar código.** Ele documenta a arquitetura real em produção (`https://corp.visionai.com.br`), persistência, governança, regras de marca e comandos de verificação.
> **Regra de Segurança:** NUNCA commite chaves de API, tokens OAuth, bot tokens ou senhas no repositório.

---

## 1. Infraestrutura & Persistência (Coolify v4)

- **Serviço:** `https://corp.visionai.com.br` (FastAPI + Uvicorn, Docker `python:3.11-slim` + `libcairo2` + `ffmpeg`).
- **Repositório:** `github.com/hugomarquesit/visionai-linkedin-corp.git` (branch `main`).
- **Coolify App UUID:** `r2ebh94xeldq19jo10r6c066` (painel `https://painel.visionai.com.br`).
- **Volume Persistente (sobrevive a todos os redeploys):**
  - Montado em `/app/data` com `DATA_DIR=/app/data`.
  - **SQLite:** `/app/data/visionai_corp_v2.db`
  - **Env persistido em runtime:** `/app/data/.env` (carregado com `override=True` no startup em `main.py`).
- **Onde cada configuração persiste (dupla persistência: SQLite + `/app/data/.env`):**
  1. **IA & Modelos (`AIConfig`):** `NVIDIA_API_KEY`, `GEMINI_API_KEY`, provedores e modelos ativos.
  2. **LinkedIn Corporativo (`LinkedInConfig`):** `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET`, `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_REFRESH_TOKEN`, `LINKEDIN_ORG_ID`, `LINKEDIN_PERSON_URN`, `LINKEDIN_API_VERSION` (`202604`).
  3. **LinkedIn Perfil Pessoal (`PersonalLinkedInConfig`):** `LINKEDIN_PERSONAL_CLIENT_ID`, `LINKEDIN_PERSONAL_CLIENT_SECRET`, `LINKEDIN_PERSONAL_ACCESS_TOKEN`, `LINKEDIN_PERSONAL_PERSON_URN`.
  4. **Telegram Governança (`TelegramConfig`):** `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_WEBHOOK_SECRET`, toggles `enabled` / `auto_notify_audits` / `auto_notify_drafts`.
  5. **Variáveis de ambiente no Coolify:** `DATA_DIR=/app/data`, `ADMIN_USER`, `ADMIN_PASS`, `REVIEWER_USER`, `REVIEWER_PASS` (conta revogável somente leitura para revisão do LinkedIn).
  6. **Tabelas operacionais no SQLite:** `BrandDNA`, `PostDraft`, `ScheduledPost`, `WebTrendItem`, `AgentAuditReport`, `ApprovalQueueItem`.

---

## 2. Mapa de Módulos (`corporate/`)

| Arquivo | Responsabilidade |
|---|---|
| `main.py` | API FastAPI, autenticação por sessão + RBAC (`admin` vs `reviewer` somente leitura), rotas de Dashboard, Analytics, Posts, Estúdio IA, Calendário, Governança, Telegram Webhook e workers em background (`scheduled_posts_worker`, `growth_agent_daily_worker`). |
| `database.py` | Modelos SQLAlchemy e `db_session()` apontando para `DATA_DIR`. |
| `llm_gateway.py` | Gateway multi-provedor (22+ modelos NVIDIA Build/NIM + NVIDIA GenAI FLUX.2/FLUX-3 + fallback Gemini), adaptação automática de payload por família, `parse_llm_json()`, mascaramento de segredos e sync seguro em `/app/data/.env`. |
| `gemini_studio.py` | Orquestrador editorial: geração de posts, `_quality_gate` automático (nota 0–10 + reescrita), Semana Editorial paralela 70/20/10 (`generate_weekly_editorial_pack`), Carrossel PDF, Radar de Tendências e Direção de Arte v2 (`_build_visual_prompt`). |
| `media_renderer.py` | Renderização de criativos com disciplina visual VisionAI (`photo_pure`, `edge_cctv_badge`, `editorial_card`), recorte de proporção LinkedIn (`4:5` 1080×1350 padrão, `1:1`, `16:9`), Carrossel PDF multi-slide (`cairosvg` + `pypdf`) e **Vídeo Motion MP4 H.264** (`render_editorial_motion_video` via `ffmpeg`). |
| `research_fetcher.py` | Busca paralela multi-fonte v2: **Bing News RSS** (PT-BR/EN com URL direta desembrulhada) + **Google News RSS** (PT-BR/EN) + **Hacker News Algolia API** + **ArXiv Atom API** + **HuggingFace Daily Papers** + extrator de PDF/artigos. |
| `linkedin_corp.py` | `LinkedInCorporate` (App `245710320`, Org `106355456`, Community Management API `v202604` com sintaxe Rest.li 2.0 + fallbacks `/v2`, comentários, visitas à página, analytics pessoais `memberFollowersCount` & `memberCreatorPostAnalytics`) e `LinkedInPersonal` (App `245590406`, `openid profile email w_member_social`). |
| `growth_agent.py` | `VisionAIGrowthAgent`: monitora Dashboard + posts publicados + pipeline 1x/dia ou sob demanda. Primário `thinkingmachines/inkling-2-small` (timeout 25s, mesmo `NVIDIA_API_KEY`) com fallback automático para `nvidia/nemotron-3.5-super-vl-120b-a12b`. Embute 3 skills: DNA VisionAI, Engenharia B2B e Marketing 70/20/10. |
| `telegram_governor.py` | `TelegramGovernor`: Fila de Governança (`ApprovalQueueItem`), envio de auditorias com botões (`🏢 Foto`, `🎥 Vídeo`, `👤 Hugo`), envio de previews reais (`sendPhoto` / `sendVideo`) para aprovação em 1 clique e webhook seguro (`/api/telegram/webhook`, validando `X-Telegram-Bot-Api-Secret-Token` e `chat_id`). |
| `static/index.html` & `static/app.js` | SPA em Vanilla JS + Chart.js. Sempre incrementar o query string `app.js?v=NNN` ao alterar `app.js` para cache-busting, e garantir **zero IDs HTML duplicados**. Inclui estados vazios aprimorados, loading states, toasts múltiplos, modal de confirmação, validação inline, foco visível para acessibilidade e menu mobile responsivo. |

---

## 3. Integração LinkedIn Dual-App & Rest.li 2.0

- **App Corporativo (`245710320` — `VisionAi_Corp`):** Community Management API (`v202604`).
  - **Atenção Rest.li 2.0:** Com `X-Restli-Protocol-Version: 2.0.0`, URNs em paths devem ser percent-encoded (`urn%3Ali%3Aorganization%3A106355456`) e `timeIntervals` / `dateRange` devem usar sintaxe de tupla **sem** encodar `(` `)` `:` `,` na query string. Endpoints `/v2/*` legados usam `_get_legacy_v2()` (sem header `2.0.0`).
  - Analytics pessoais oficiais: `/rest/memberFollowersCount?q=me`, `/rest/memberCreatorPostAnalytics?q=me`, `/rest/connections/{encoded_person_urn}`.
- **App Pessoal (`245590406` — `Hugo_Marques_app`):** isolado para publicação no perfil pessoal (`target="member"`), callback `/api/linkedin/personal/oauth/callback`.

---

## 4. Regras de Marca, Editorial & Governança

- **Grafia oficial:** sempre **`VisionAI`** (nunca `VisionAi` ou `VizionAI`).
- **Mix Editorial 70 / 20 / 10:** 70% Engenharia de Campo (sem pitch), 20% Estudo de Caso Factual (1 gargalo + 1 métrica real), 10% Convite para Diagnóstico (cadência de 6 semanas).
- **Direção de Arte:** fotografia editorial realista (estilo *Bloomberg/Monocle* para Founder/SAP/ERP; documentário de campo para Indústria/Agro; produto suíço minimalista). **Proibido:** cyberpunk, neon glow, cérebros brilhantes, robôs genéricos, texto na imagem. Proporção padrão LinkedIn: **`4:5` (1080×1350)**.
- **Human-in-the-Loop obrigatório:** NUNCA publicar automaticamente no LinkedIn sem aprovação explícita (Web Admin ou botão no Telegram do `chat_id` autorizado).
- **RBAC:** `role == "reviewer"` só pode fazer `GET` nas rotas listadas em `REVIEWER_ALLOWED_GET_PATHS` em `main.py` — qualquer escrita, geração de IA ou rota admin retorna `HTTP 403`.

---
## 5. Interface & Usabilidade (UI/UX)

### Melhorias Implementadas (V38.0.0)
- **Estados vazios**: Todas as seções sem dados exibem mensagens com sugestões de ação (Dashboard, Analytics, Seguidores, Drafts, Governança, Posts, Estratégia, Hashtags).
- **Loading states**: Spinners visuais em botões de login, publicar e todas as ações de IA.
- **Skeleton loading**: Elementos esqueléticos durante carregamento inicial.
- **Toasts múltiplos**: Notificações com barra de progresso que não se sobrescrevem.
- **Modal de confirmação**: Diálogo genérico para ações destrutivas.
- **Validação inline**: Campos de login validados com destaque visual de erro.
- **Acessibilidade**: Foco visível (`focus-visible`) e ARIA labels em navegação e títulos.
- **Menu mobile**: Sidebar responsiva com botão hamburger em telas < 900px.
- **Tooltips**: Descritivos em todos os itens da sidebar.
- **Marca**: Nome "VisionAI" padronizado em toda a interface.

### CSS Classes Principais
- `.skeleton`, `.skeleton-text`, `.skeleton-card`, `.skeleton-kpi` — loading visual
- `.btn-loading` — estado de carregamento em botões
- `.toast-container`, `.toast` — notificações múltiplas
- `.modal-overlay`, `.modal-card` — modal de confirmação
- `.status-badge` — badges de status (success, warning, error, info)
- `.empty-state-enhanced` — estados vazios com ações

### Regras de Desenvolvimento UI
- Sempre incrementar o query string `app.js?v=NNN` ao alterar `app.js` para cache-busting.
- Garantir zero IDs HTML duplicados.
- Todos os botões de ação principal devem ter loading state durante operações assíncronas.
- Estados vazios devem sempre incluir um botão de ação sugerida.

---
## 6. Verificação & Testes (Obrigatório antes de Commit/Deploy)

```bash
# 1. Sintaxe Python & JS
/home/hugomarques/.venv/bin/python -m py_compile corporate/main.py corporate/database.py corporate/llm_gateway.py corporate/gemini_studio.py corporate/media_renderer.py corporate/research_fetcher.py corporate/linkedin_corp.py corporate/growth_agent.py corporate/telegram_governor.py
node --check corporate/static/app.js

# 2. Suite de testes comportamentais (usa SQLite temporário isolado — nunca toca o DB em mount CIFS)
/home/hugomarques/.venv/bin/python -m unittest discover -s corporate/tests -p "test_*.py" -v
```
