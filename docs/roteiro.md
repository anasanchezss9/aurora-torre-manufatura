# Roteiro — Torre de Controle da Manufatura

Sessão de 1h30 com o time de manufatura, na ordem da apresentação. Cada demonstração tem
um vídeo; dá para passar o vídeo ou fazer ao vivo. Empresa fictícia (Aurora Cosméticos,
fábricas de Sorocaba e Manaus) e dados sintéticos.

## Antes de entrar na reunião

- Abra o app 2 minutos antes. O coletor do Zerobus liga quando alguém abre a tela, e o
  pipeline da telemetria liga sozinho e leva cerca de 1 minuto para a planta ficar "ao vivo".
- Clique em **Reiniciar** (em "Cenários da demonstração") para voltar a planta ao estado de
  hoje e limpar as ordens de serviço da apresentação anterior.
- Para o Genie One ao vivo: confirme no workspace que skills, tarefas agendadas e artifacts
  estão ligados em **Previews**, e tenha uma conversa nova aberta.
- Abra a apresentação (`docs/apresentacao/` ou o zip da release) e teste o primeiro vídeo.

## Ato 1 — A fábrica em uma tela (app, 12 min)

Este ato está dentro do app como demo guiada: clique em **Roteiro**, no topo, ou abra o app com
`?roteiro=1`. O painel traz a fala de cada passo e destaca o que mostrar; as setas do teclado
avançam e voltam, e Esc sai.

1. **Planta ao vivo.** Aba inicial: as linhas de Sorocaba em 3D, cada máquina mandando
   vibração, temperatura e estado a cada 2 segundos.
   > "Isso aqui não é um vídeo: cada leitura do CLP está entrando numa tabela Delta agora, sem Kafka no meio."
2. **Do CLP à tabela Delta.** Clique numa máquina e mostre o caminho do dado (Zerobus →
   bronze → pipeline → gold).
3. **Quebra evitada.** Em "Cenários da demonstração", clique **Rosqueadora da PERF-05
   piorando**. A vibração sobe, aparece o alarme e a sugestão de OS. Abra a OS: a IA
   escreveu a justificativa com o custo evitado. Clique **Aprovar**: a ordem ganha número
   SAP (simulado) e a linha entra em preventiva.
   > "O modelo já marcava 99% de risco; o que muda é que o alarme vira ordem aprovada, com quem aprovou e quando."
4. **Perdas em R$, Rastreabilidade, Energia e água.** Mostre as abas: perdas reconciliam com
   o OEE oficial; o lote VLX-2611 com 254 mil unidades retidas; energia por mil unidades.
5. **E se…?** Mexa na velocidade e na ação preventiva: quem calcula a probabilidade é o
   modelo do Unity Catalog (alias champion).
6. **Pergunte ao Genie.** "Onde estou perdendo mais dinheiro esta semana?"

## Ato 2 — Do outlier ao plano de ação (Genie One, 15 min)

Numa conversa nova do Genie One, sem Genie Agent pronto:

- Peça o OEE por linha e semana da fábrica de Sorocaba nas últimas 9 semanas, com gráfico.
  Ele acha sozinho a metric view oficial de OEE no Unity Catalog, e o outlier aparece: a
  SOR-PERF-03 caiu para 59,4% na semana de 09/11.
- "Por que a SOR-PERF-03 despencou? Cruze paradas, defeitos, sensores e lotes de componentes."
  Causa raiz: o lote de válvulas VLX-2611, que entrou em 10/11.
- "A vibração começou antes do lote? Isso pode se repetir? Use o modelo de manutenção
  preditiva." A vibração subia desde 04/11; o modelo marcava risco alto oito dias antes da
  quebra, e hoje a rosqueadora da SOR-PERF-05 repete o padrão com 99,4% de risco.
- "Monte um plano de 7 dias com responsável, prazo e o custo de parada que evitamos."
  > "Repare que ele não chutou a fórmula do OEE: usou a metric view que o time já validou."

## Ato 3 — Do chat ao agente que trabalha sozinho (Genie One, 30 min)

- **Genie Agent:** "Crie um Genie Agent com o que aprendemos nesta conversa. Instruções em
  português e sem compartilhar." O contexto da investigação vai junto, e o agente nasce privado.
- **Documento e slides (slides em Beta):** "Monte um plano de ação para os próximos 7 dias,
  com responsável, prazo e o custo de parada que conseguimos evitar." Depois: "Agora
  transforme esse plano em slides para a reunião de turno de amanhã às 7h, no máximo 6."
- **Dashboard:** no gráfico de OEE por linha, menu ⋯ → **Add to dashboard…** → crie um
  dashboard novo. Depois peça "Mostre num gráfico de barras os minutos de parada não
  planejada por equipamento da fábrica de Sorocaba nas últimas 4 semanas", refine com
  "Deixe só os 8 equipamentos com mais minutos, uma barra por equipamento" e adicione ao
  mesmo dashboard (**Add to existing dashboard**).
- **Painel do turno (artifact, Beta):** "Crie um artifact de uma página, no formato de
  painel visual (não slides), para a reunião de turno da fábrica de Sorocaba: KPIs de OEE,
  disponibilidade, performance e qualidade da última semana, um gráfico de OEE por linha
  nas últimas 4 semanas e uma tabela com os 5 equipamentos de maior risco de falha."
  Depois: "Adicione ao painel um gráfico com a vibração média diária da Rosqueadora da
  linha SOR-PERF-05 nas últimas 4 semanas, com uma linha de referência do nível normal."
  Mostre o modo dados (datasets em snapshot), o **Ask Genie** em cima do gráfico de
  vibração e o **Share**.
- **Skill e rotina (Public Preview):** cole o prompt do boletim (papel, fonte oficial,
  cinco blocos, formato) e depois "Transforme esse pedido numa skill chamada
  boletim-turno-fabrica". Numa conversa nova, "/boletim-turno-fabrica para a reunião de
  turno de amanhã" e "Agende esse boletim para todo dia útil às 7h, usando a skill, e me
  envie o resultado por e-mail". Use **Run now** e mostre o e-mail com PDF e o link
  **View in Genie One**.

## Ato 4 — O que dá para usar amanhã (15 min)

Use a tabela de status da apresentação para separar o que está em GA, Public Preview e
Beta, e o que depende de liberação do admin no workspace do cliente. Feche com a escolha
do primeiro caso piloto.

## Perguntas que sempre aparecem

- **"Isso vê dados que eu não posso ver?"** Não: app, chat e rotina rodam com as permissões
  do Unity Catalog. O Genie do app responde com as permissões de quem
  pergunta (autorização do usuário, escopo `dashboards.genie`).
- **"O e-mail das 7h vai para o time todo?"** Desde novembro de 2026 a tarefa agendada pode
  mandar o resultado para outros usuários da organização, com o link de volta para a conversa.
  Quem recebe só continua a conversa se tiver acesso aos mesmos dados.
- **"O painel atualiza sozinho?"** Não: o artifact guarda snapshot. Para acompanhar todo
  dia, dashboard AI/BI ou tarefa agendada.
- **"Quanto custa?"** O app usa compute de Apps, um warehouse serverless, Lakebase com
  scale-to-zero e um pipeline que só roda com a tela aberta.
- **"O modelo é tão bom assim?"** O AUC de 0,99 é de dado sintético; em dado real vai ser
  menor. O que se mostra é o fluxo.

## Quando falha ao vivo

| Sintoma | Causa provável | Dá para resolver na hora? |
|---|---|---|
| Planta parada, sem "ao vivo" | Pipeline ainda subindo | Sim: espere 1 minuto ou recarregue |
| Aba de ordens de serviço vazia ou com erro | Lakebase acordando do scale-to-zero | Sim: recarregue em 20 s |
| Genie do app sem resposta | Warehouse frio | Sim: tente de novo em 30 s |
| Artifact não salva | Indisponibilidade temporária (Beta) | Sim: "tente salvar como artifact novamente" |
| Skill ou tarefa não aparecem | Preview desligado no workspace | Não: passe o vídeo |
