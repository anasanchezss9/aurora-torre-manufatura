# App: Torre de Controle

FastAPI (`backend/`) servindo o frontend compilado (`static/`). O bundle (`databricks.yml`)
cria o app com o comando, as variáveis de ambiente e os recursos; não há `app.yaml` nesta pasta.

| Arquivo | O que faz |
|---|---|
| `backend/main.py` | rotas `/api/*`: planta ao vivo, cenários, OS, perdas, rastreabilidade, energia, "e se", Genie e `/api/saude` |
| `backend/simulador.py` | simula os CLPs das duas fábricas, a quebra da rosqueadora e o lote suspeito |
| `backend/zerobus.py` | o coletor de borda: publica cada leitura na bronze pelo Zerobus Ingest, com o service principal do app |
| `backend/modelo.py` | carrega `modelo_falha_equipamento@champion` do Unity Catalog para o simulador "e se" |
| `backend/lakebase.py` | ordens de serviço e aprovações no Lakebase, num schema com o nome do app |
| `backend/ia.py` | Genie dentro do app (Conversation API) e a justificativa da OS pela Foundation Model API |
| `backend/db.py` | consultas no SQL warehouse, com cache curto |

## Variáveis de ambiente

| Variável | De onde vem |
|---|---|
| `WAREHOUSE_ID` | recurso `warehouse` do app |
| `SCHEMA_FQ` | `catalog` e `schema` do bundle |
| `LAKEBASE_PROJECT`, `LAKEBASE_ENDPOINT` | projeto Lakebase criado pelo bundle; o recurso `lakebase` injeta `PGHOST`, `PGUSER` e `PGDATABASE` |
| `ZEROBUS_SERVER_ENDPOINT` | `<workspace_id>.zerobus.<regiao>.cloud.databricks.com` |
| `ZEROBUS_MODE` | `real` publica na bronze; `mock` só simula em memória |
| `PIPELINE_ID` | o pipeline `aurora-telemetria-planta` do bundle; o app liga o pipeline quando alguém abre a tela |
| `LLM_ENDPOINT` | endpoint da Foundation Model API |
| `GENIE_SPACE_ID` | opcional; vazio, o app procura o espaço "Aurora · Planta ao vivo (Torre de Controle)" entre os que o service principal enxerga |

## Conferir depois do deploy

`/api/saude` responde 200 mesmo com erro; o JSON diz o que subiu:

```json
{"planta": true, "modelo": {"pronto": true}, "ordens": "lakebase", "coletor": {"modo": "zerobus", "erros": 0}, "pipeline": {"estado": "RUNNING"}}
```

- `modelo.pronto: false` com erro de `BitGenerator`: numpy diferente entre o treino e o app. O
  `requirements.txt` fixa numpy 2, o mesmo do serverless que treina o modelo.
- `ordens: "memoria"`: o app não conectou no Lakebase; veja `erro_ordens`.
- `coletor.erros` subindo: falta `MODIFY` na bronze para o service principal (tarefa
  `permissoes_app` do job).

## Rodar local

```bash
cd app
pip install -r requirements.txt
export DATABRICKS_CONFIG_PROFILE=<perfil> WAREHOUSE_ID=<id> SCHEMA_FQ=<catalogo>.manufatura_demo ZEROBUS_MODE=mock
uvicorn backend.main:app --reload --port 8000
```

Sem Lakebase, as ordens ficam em memória.
