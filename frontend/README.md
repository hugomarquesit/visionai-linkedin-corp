# Interface MUI (beta em `/app`)

Interface nova do VisionAI Corporate LinkedIn Manager em React 19, TypeScript, Vite e Material UI v7. Inclui as telas principais: Login, Dashboard, Estúdio IA, Posts, Calendário (fila de agendamento + semana editorial), Analytics, Seguidores, Organização (incluindo Brand DNA), Perfil pessoal e Config IA & APIs (modelos/keys, LinkedIn, perfil pessoal, Telegram).

O guia completo (estado da migração, regras e processo de build) está na secção 2.1 do [`../AGENTS.md`](../AGENTS.md).

## Comandos

```bash
npm ci                 # instala as dependências conforme package-lock.json
npm run typecheck      # tsc --noEmit
npm run dev            # http://localhost:5173/app/ (proxy de /api para localhost:8000)
npm run build          # typecheck + build para ../static/app
```

## Publicar uma alteração

O resultado de `npm run build` fica em `../static/app/` e **é commitado junto com as alterações nesta pasta**. O Coolify não executa Node: limita-se a copiar os arquivos. Uma alteração em `frontend/` só chega a produção depois de reconstruir e commitar.

## Medidas de segurança

- Não rode `npm run dev` com o backend a partir da pasta real do projeto em máquina de desenvolvimento: `main.py` arranca os workers em background e carrega o `.env` local ao ser importado. Use uma cópia limpa ou um contêiner.
- Com o repositório em disco de rede (CIFS), instale e construa a partir de uma cópia em disco local; copie de volta o `package-lock.json` e o `static/app/` gerado.
