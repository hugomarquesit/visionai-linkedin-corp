  # 🚀 Deploy no Coolify — VisionAI Corporate LinkedIn Manager

  ## Serviço: `corp.visionai.com.br`

  ---

  ## Passo 1 — Criar o Serviço no Coolify

  1. Abre o **painel Coolify** → **New Resource** → **Application**
  2. Selecciona **"Deploy from a local path"** ou **"Git Repository"**
    - Se tiveres um repo GitHub: aponta para a pasta `corporate/`
    - Se for local: usa o Coolify CLI ou copia os ficheiros via SFTP/SSH para o servidor
  3. **Dockerfile**: `Dockerfile` (está na raiz da pasta `corporate/`)
  4. **Port**: `8001`

  ---

  ## Passo 2 — Variáveis de Ambiente no Coolify

  No Coolify, vai a **Environment Variables** do serviço e adiciona:

  | Variável | Valor |
  |---|---|
  | `LINKEDIN_CLIENT_ID` | `77ow1venbjuuqo` |
  | `LINKEDIN_ACCESS_TOKEN` | (token corporativo do `.env`) |
  | `LINKEDIN_REFRESH_TOKEN` | (refresh token corporativo do `.env`) |
  | `LINKEDIN_ORG_ID` | `106355456` |
  | `LINKEDIN_PERSON_URN` | `urn:li:person:7y8dp014B6` |
  | `GEMINI_API_KEY` | (já configurada no Coolify) |
  | `ADMIN_USER` | `hugo` |
  | `ADMIN_PASS` | `VisionAI2026!` |
  | `SESSION_SECRET` | `corp-visionai-2026-ultra` |
  | `CORP_API_KEY` | `corp_visionai_2026` |
  | `PORT` | `8001` |
  | `PUBLIC_URL` | `https://corp.visionai.com.br` |

  ---

  ## Passo 3 — Domínio

  1. Coolify → serviço → **Domains** → adiciona `corp.visionai.com.br`
  2. Activa **HTTPS automático** (Let's Encrypt)
  3. No teu DNS (Cloudflare/etc), cria um **CNAME** apontando `corp` → servidor Coolify

  ---

  ## Passo 4 — Deploy

  ### Opção A — Deploy Manual no Painel
  Clica **Deploy** na aplicação `visionai-linkedin-corp` no painel Coolify (`https://painel.visionai.com.br`) e aguarda:
  1. Build do Docker image (instala dependências Python)
  2. Arrancar o container na porta 8001
  3. Configurar reverse proxy com HTTPS

  ### Opção B — Deploy via API do Coolify
  Se o deploy automático por webhook do GitHub não estiver configurado, use a API:

  ```bash
  # Obtenha o token da API do Coolify nas configurações do usuário
  export COOLIFY_TOKEN="seu_token_aqui"

  # Disparar deploy da aplicação visionai-linkedin-corp (UUID: r2ebh94xeldq19jo10r6c066)
  curl -s -X POST \
    -H "Authorization: Bearer $COOLIFY_TOKEN" \
    -H "Content-Type: application/json" \
    "http://192.168.15.4:8000/api/v1/deploy?uuid=r2ebh94xeldq19jo10r6c066"
  ```

  O retorno será algo como:
  ```json
  {
    "deployments": [
      {
        "message": "Application visionai-linkedin-corp deployment queued.",
        "resource_uuid": "r2ebh94xeldq19jo10r6c066",
        "deployment_uuid": "a4aljvsiws0akb7memvfrotm"
      }
    ]
  }
  ```

  Para verificar o status:
  ```bash
  curl -s -H "Authorization: Bearer $COOLIFY_TOKEN" \
    "http://192.168.15.4:8000/api/v1/deployments/a4aljvsiws0akb7memvfrotm" | python3 -m json.tool
  ```

  ### Configurar Deploy Automático (Webhook GitHub)
  Para evitar deploys manuais, configure o webhook do GitHub no painel Coolify:
  1. No painel Coolify, vá à aplicação `visionai-linkedin-corp`
  2. Acesse **Webhooks** ou **GitHub Integration**
  3. Adicione o webhook para a branch `main`
  4. Toda vez que fizer `git push origin main`, o Coolify fará o deploy automaticamente

  ---

  ## Verificação

  Após deploy, testa:
  ```bash
  curl https://corp.visionai.com.br/api/health
  ```

  Resposta esperada:
  ```json
  {
    "status": "ok",
    "service": "VisionAI Corporate LinkedIn Manager",
    "org_id": "106355456",
    "gemini_model": "gemini-2.5-flash"
  }
  ```

  ---

  ## Acesso

  URL: **https://corp.visionai.com.br**
  Login: `hugo` / `VisionAI2026!`
