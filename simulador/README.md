# simulador/ (legado)

Este era o painel React/Vinext gerado anteriormente. Ele foi substituído por
`planta/`, que tem a planta Python, um painel novo sem dependência de Node e
a API compatível (`/api/state`, `/api/control` em `127.0.0.1:8765`).

O backend Python que ficava em `simulador/backend` foi movido para
`planta/backend`. Esta pasta (com `node_modules`, `dist`, `.wrangler`,
`.vinext`, `venv`) não é mais usada e pode ser apagada:

```bash
rm -rf simulador
```
