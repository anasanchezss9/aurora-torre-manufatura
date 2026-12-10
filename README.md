# Aurora · Torre de Controle da Manufatura

**Do alarme de vibração à ordem de serviço aprovada, e da queda de OEE ao boletim das 7h no
e-mail, em cima das mesmas tabelas governadas.** Na demo, a rosqueadora da SOR-PERF-05, que o
modelo marca com 99% de risco de quebra em 7 dias, começa a vibrar duas vezes acima do normal; a IA
escreve a OS com R$ 55,6 mil de custo evitado, o supervisor aprova e a linha entra em preventiva
antes de quebrar.

A Aurora Cosméticos (fictícia) tem duas fábricas, Sorocaba e Manaus. Como em muita fábrica, o OEE
está num painel, os alarmes no SCADA e as ordens de serviço no SAP, e ninguém vai do "a linha caiu"
ao "o que eu faço agora" sem juntar três sistemas na mão. Esta demo mostra o caminho inteiro no
Databricks, em duas partes que dá para apresentar juntas ou separadas:

- **O app (Torre de Controle).** A planta em 3D recebe a telemetria dos CLPs simulados a cada 2
  segundos, que entra por Zerobus direto numa tabela Delta. Alarme, OS escrita pela IA, aprovação no
  Lakebase, perdas em R$, rastreabilidade de lote, energia e água, simulador "e se" com o modelo real
  e o Genie dentro do app.
- **O Genie One.** Em português e sem Genie Agent pronto, ele acha a metric view oficial de OEE,
  explica a queda, monta o plano de ação e cria um Genie Agent. Depois o plano vira documento,
  slides, dashboard e um painel do turno, e o boletim vira uma skill agendada para todo dia útil às
  7h, com o e-mail chegando com PDF e link de volta para a conversa.

Tudo roda em dados sintéticos: a empresa, as fábricas, os equipamentos e os números são fictícios.

![A planta ao vivo em 3D](docs/media/demo-planta.gif)

Menos de 2 minutos de demo: a planta ao vivo, a OS aprovada, o painel do turno feito no chat, os
slides e o boletim chegando no e-mail. O vídeo está em
[`docs/media/demo-aurora-manufatura.mp4`](docs/media/demo-aurora-manufatura.mp4).

## O que a demo mostra

| Momento | O que acontece |
|---|---|
| Planta ao vivo | 6 linhas de Sorocaba e 2 de Manaus em 3D, cerca de 60 leituras por segundo entrando pelo Zerobus |
| Quebra evitada | RSQ-PERF05 com 99% de risco; a OS sai com a justificativa da IA e R$ 55,6 mil evitados; aprovada, ganha número SAP (simulado) |
| Investigação no Genie One | a SOR-PERF-03 cai para cerca de 59% na semana de 09/11; causa: o lote de válvulas VLX-2611, com a vibração da rosqueadora subindo desde 04/11 |
| Rastreabilidade | o lote VLX-2611 virou 26 lotes de produto, parte em quarentena e parte já expedida |
| Rotina | o prompt do boletim vira skill, e a tarefa agendada manda o boletim todo dia útil às 7h |

## Apresentação

- [`docs/apresentacao/aurora-torre-manufatura.pdf`](docs/apresentacao/aurora-torre-manufatura.pdf):
  o deck em PDF (24 slides, sem os vídeos).
- O deck em HTML com os 7 vídeos das demos e as notas do apresentador está no zip da
  [release](../../releases/latest) (128 MB). O GitHub não abre HTML: baixe e extraia o zip e abra o
  `aurora-torre-manufatura.html` no Chrome ou no Edge, com os vídeos na mesma pasta. As setas passam
  os slides, `N` mostra as notas e `F` põe em tela cheia.
- [`docs/roteiro.md`](docs/roteiro.md): como apresentar em 1h30, com a fala de cada momento, as
  perguntas que sempre aparecem e o que fazer quando falha ao vivo. A parte do app também está
  dentro dele, no botão **Roteiro** (demo guiada).

## Arquitetura

![Arquitetura: CLPs simulados, Zerobus, Lakeflow, Unity Catalog, modelo, Lakebase, app, Genie e Genie One](docs/img/arquitetura.svg)

| Peça | Onde está | O que faz |
|---|---|---|
| Dados sintéticos | `dados/` | fábricas, linhas, equipamentos, OEE por turno, paradas, defeitos, lotes, sensores e manutenção, com a história plantada |
| Modelo | `dados/02_modelo_manutencao_preditiva.py` | probabilidade de quebra em 7 dias, registrado no Unity Catalog com alias `champion`, e a metric view de OEE |
| Telemetria | `pipeline/` | Lakeflow serverless: bronze do Zerobus → silver sem duplicadas → estado e alarmes de cada tag |
| Genie do app | `genie/` | espaço com instruções, SQLs de exemplo e perguntas sugeridas |
| App | `app/`, `frontend/` | FastAPI + React + three.js: a planta 3D, as OS no Lakebase, perdas, rastreabilidade, "e se" |
| Planta 3D | `blender/` | máquinas e galpão modelados por script no Blender, exportados em glTF com Draco |
| Genie One | `genie-one/` | os prompts das seis demos, com o que conferir em cada uma |
| Deploy | `databricks.yml` | bundle com o projeto Lakebase, o pipeline, o job que prepara tudo e o app |

Cada pasta tem um README com as decisões e as armadilhas daquela peça.

## O app

**Planta ao vivo.** Cada máquina manda vibração, temperatura e estado a cada 2 segundos. Clicar numa
máquina mostra o caminho do dado (Zerobus → bronze → pipeline → gold) e os contadores ao vivo.

![Planta ao vivo com as linhas de Sorocaba](docs/img/app-planta-ao-vivo.jpg)

**Quebra evitada.** Em "Cenários da demonstração", a rosqueadora da PERF-05 começa a piorar; aparece
o alarme e a sugestão de OS, escrita pela IA a partir dos números. O supervisor aprova, a ordem vai
para o SAP (simulado) e a linha entra em preventiva.

![Ordem de serviço escrita pela IA e aprovada pelo supervisor](docs/img/app-ordem-de-servico.jpg)

**Perdas, rastreabilidade, energia e "e se".** Perdas em R$ reconciliadas com o OEE oficial, o
caminho do lote suspeito até as remessas, energia e água por mil unidades, e o simulador com o
modelo do Unity Catalog.

![Rastreabilidade do lote VLX-2611](docs/img/app-rastreabilidade.jpg)

**Demo guiada.** O botão **Roteiro**, no topo, conduz a apresentação em 13 passos, na ordem do Ato
1 do roteiro. Cada passo troca para a aba certa, destaca com um contorno laranja o que mostrar e traz
a fala entre aspas. Nos passos em que é preciso clicar (gerar e aprovar a OS, reiniciar), o contorno
pisca em amarelo e o painel diz o que clicar; no passo do Genie, a pergunta já fica digitada. As
setas ← e → trocam de passo e Esc sai. O passo fica na URL (`?roteiro=1&passo=6`), então dá para
abrir direto num ponto da demo ou embutir o app num slide já guiando. Os passos estão em
`frontend/src/roteiro.ts` e o componente em `frontend/src/components/Roteiro.tsx`.

![Demo guiada no passo da rastreabilidade](docs/img/app-demo-guiada.jpg)

## Como rodar

Precisa de um workspace com Unity Catalog, serverless, Databricks Apps, Lakebase e Zerobus Ingest, e
do [Databricks CLI](https://docs.databricks.com/dev-tools/cli/install.html) 1.29 ou mais novo (projetos Lakebase no bundle).

```bash
git clone https://github.com/anasanchezss9/aurora-torre-manufatura.git
cd aurora-torre-manufatura

# Variáveis: catálogo existente (com CREATE SCHEMA), warehouse serverless e o endpoint do Zerobus
# (<workspace_id>.zerobus.<regiao>.cloud.databricks.com; o workspace_id é o número em ?o= na URL)
V="--var catalog=<catalogo> --var warehouse_id=<warehouse_id> --var zerobus_endpoint=<endpoint>"

# 1. Cria o projeto Lakebase, o pipeline, o job e o app (~2 min)
databricks bundle deploy -p <perfil> $V

# 2. Dados, modelo, metric view, bronze, primeira atualização do pipeline, Genie e permissões
#    do service principal do app (~16 min em serverless)
databricks bundle run preparar_demo -p <perfil> $V

# 3. Sobe o app (~3 min)
databricks bundle run torre -p <perfil> $V
```

Abra o app e confira `/api/saude`: `planta: true`, `modelo.pronto: true`, `ordens: "lakebase"` e
`coletor.modo: "zerobus"` com `erros: 0`. Antes de apresentar, clique em **Reiniciar** em
"Cenários da demonstração" para voltar a planta ao estado de hoje.

Para o Genie One, siga [`genie-one/README.md`](genie-one/README.md). Skills e tarefas agendadas
estão em Public Preview e artifacts em Beta; confira em **Settings › Previews** se estão ligados.

Para apagar tudo: `databricks bundle destroy -p <perfil> $V` e `DROP SCHEMA <catalogo>.manufatura_demo CASCADE`.

## Como adaptar para a sua planta

O app não tem linha nem máquina escrita no código da planta: tudo o que aparece na tela, inclusive
o 3D, sai de quatro tabelas de cadastro no Unity Catalog. A primeira camada abaixo sozinha já basta
para um piloto com dados reais.

**1. O cadastro.** Preencha com as fábricas, linhas e equipamentos reais (carga direta ou view em
cima do MES ou do SAP), com estes nomes de colunas:

| Tabela | Colunas que o app usa | De onde costuma vir |
|---|---|---|
| `dim_fabrica` | `fabrica_id`, `fabrica_nome`, `cidade`, `uf`, `especialidade` | cadastro de centros do ERP |
| `dim_linha` | `linha_id`, `fabrica_id`, `linha_nome`, `categoria`, `capacidade_un_hora`, `custo_hora_parada_brl` | MES; o custo da hora parada vem do controle |
| `dim_equipamento` | `equipamento_id`, `linha_id`, `equipamento_nome`, `tipo`, `fabricante`, `data_instalacao` | SAP PM ou CMMS |
| `dim_tag` | `linha_id`, `equipamento_id`, `tag`, `unidade`, `valor_normal`, `limite_alerta`, `limite_critico`, `sentido`, `descricao` | lista de tags do CLP ou do historiador |

Regras: cada equipamento precisa das tags `vibracao_mm_s` e `temperatura_c`; até 5 equipamentos
por linha e 6 linhas por fábrica; `tipo` escolhe o modelo 3D (`ENC`, `RSQ`, `ROT`, `ENCT`, `ENX`,
`EXT`, `EMB`, `PRS`, `CRT`, `FUS`, `MOL`). Os fatos (produção por turno, paradas, defeitos, lotes,
sensores, manutenção, energia) seguem os nomes que `dados/01` e `dados/03` gravam. O que ainda está
fixo no código: os IDs `SOR` e `MAN` no frontend e no filtro de `/api/perdas`, as categorias de
linha em `app/backend/simulador.py`, os dois cenários da demo e as datas.

**2. Dados ao vivo e modelo.** Na planta real, quem publica na bronze é um gateway de borda que lê
OPC-UA ou MQTT, no mesmo formato; o pipeline não muda. Para o app ler a telemetria real, troque o
`_tick` do `simulador.py` por uma leitura de `gold_tag_estado` e use `ZEROBUS_MODE=mock`. O `02`
retreina o modelo com o histórico de quebras; com poucas quebras, use primeiro os limites da
`dim_tag` como regra.

**3. O 3D.** Com os tipos existentes, a planta já mostra as linhas e as máquinas do cliente. Para
uma máquina nova, crie o tipo em `blender/cenas/maquinas.py`; para o prédio real, importe o CAD ou
o BIM no Blender e mantenha as convenções de nomes de `blender/README.md`.

## Como foi construído com IA

Ponto de partida: uma sessão com um time de manufatura, que pedia uma "torre de controle" com
indicadores da fábrica e automações. O Cursor com o Claude foi o agente de código e operou o
workspace pelo Databricks CLI; o Blender modelou a planta por script; o Genie One fez a segunda
metade sem código. O ciclo foi sempre o mesmo: eu defino a história e o critério de aceite, o agente
constrói e roda um passo, e o passo só fica se o número no workspace sustentar. Os pedidos ao
agente e os pontos em que a IA errou estão em [`docs/construido-com-ia.md`](docs/construido-com-ia.md).

## Decisões e trade-offs

- **Uma metric view para o OEE.** App, Genie e Genie One leem `mv_oee_manufatura`. É também o que
  faz o Genie One achar a fonte oficial sozinho, sem Genie Agent pronto.
- **O app é o coletor de borda.** Ele simula os CLPs e publica pelo Zerobus com o próprio service
  principal, que só tem `MODIFY` na bronze. Na planta real, essa peça vira um gateway; o resto não
  muda.
- **Pipeline disparado, não contínuo.** O app liga o pipeline quando alguém abre a tela, e ele
  desliga sozinho. A planta fica "ao vivo" em cerca de 1 minuto, e ninguém paga compute de madrugada.
- **Lakebase para as ordens de serviço.** Aprovar uma OS é uma transação com quem aprovou e quando;
  fica em Postgres, num schema com o nome do app, e não numa tabela Delta escrita pelo app.
- **A IA escreve, o supervisor decide.** A OS sai com a justificativa e o custo evitado, mas só vira
  ordem com a aprovação. Se o endpoint do LLM falhar, a justificativa sai de um texto montado com os
  mesmos números.
- **Genie com as permissões de quem pergunta.** O app pede o escopo `dashboards.genie`; sem ele, o
  Genie responde com o service principal do app.
- **Custo.** Warehouse serverless, Lakebase com scale-to-zero e pipeline sob demanda; o app é a
  única peça sempre ligada.

## Ressalvas

- Dado sintético. A queda de OEE, a vibração e o lote suspeito foram plantados pelo gerador; o AUC
  de 0,99 do modelo é do dado sintético e vai ser menor com dado real.
- A integração com o SAP é simulada: o número da ordem é gerado pelo app.
- Status em dezembro de 2026: Databricks Apps, Lakebase, metric views, Genie One, Genie Agent a
  partir do chat e documentos em GA; skills e tarefas agendadas em Public Preview; artifacts
  (slides e painel) em Beta.
- A modelagem 3D parte das primitivas do digital twin de óleo e gás de Ricardo Conegliam.
- A demo guiada (botão **Roteiro**) é ideia e desenho da Claudia Charro, que fez assim na Torre de
  Controle da Honda.
