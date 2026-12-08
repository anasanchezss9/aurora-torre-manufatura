# Genie One: da pergunta à rotina

A segunda metade da demo não tem código: é o Genie One trabalhando em cima das tabelas que o
job `aurora-preparar-demo` cria. Os prompts abaixo são os que estão nos vídeos de `docs/`, na
mesma ordem. As respostas são geradas na hora e mudam um pouco a cada vez; o que importa é
chegar às conclusões de **Confira**.

Antes de começar:

- Rode o job `aurora-preparar-demo` (ver o README principal). O Genie One precisa da metric view
  `mv_oee_manufatura`, das tabelas de paradas, defeitos, lotes e sensores e das previsões do modelo.
- Confirme em **Settings › Previews** do workspace o que estiver desligado: skills e tarefas
  agendadas (Public Preview) e artifacts, que fazem slides e o painel (Beta).
- Os dados vão até 25/11/2026. Se as respostas usarem a data de hoje, acrescente
  "considere 25/11/2026 como hoje".
- Começar a primeira pergunta com `@mv_oee_manufatura` faz o Genie One ir direto à metric view
  oficial de OEE.

## 1. Investigar a queda de OEE

Numa conversa nova, sem Genie Agent pronto, uma pergunta por vez:

```text
@mv_oee_manufatura Como evoluiu o OEE das linhas de produção da fábrica de Sorocaba nas últimas 8 semanas? Quero ver por linha e semana e saber se teve algum outlier.
```

```text
Por que a SOR-PERF-03 despencou na semana de 09/11? Quero a causa raiz: cruze paradas, defeitos de qualidade, sensores dos equipamentos e lotes de componentes.
```

```text
A vibração da rosqueadora começou a subir antes do lote novo chegar? E isso pode se repetir em outra máquina nos próximos dias? Use as previsões do modelo de manutenção preditiva e os sensores.
```

```text
Monte um plano de ação para os próximos 7 dias para a manutenção e a qualidade, com responsável, prazo e o custo de parada que conseguimos evitar.
```

**Confira:** a SOR-PERF-03 cai para cerca de 59% na semana de 09/11, com os três pilares
caindo; a causa é o lote de válvulas VLX-2611, que entrou em 10/11; a vibração da rosqueadora
subia desde 04/11, antes do lote; e hoje a rosqueadora da SOR-PERF-05 repete o padrão com
cerca de 99% de risco. O plano sai como **documento** ao lado da conversa.

![Investigação no Genie One](../docs/img/genie-one-investigacao.jpg)

## 2. Criar um Genie Agent a partir da conversa

```text
Crie um Genie Agent chamado "Aurora · Manufatura Sorocaba" com o que aprendemos nesta conversa: a metric view de OEE como fonte oficial, paradas, defeitos, lotes de componentes, sensores e as previsões de manutenção. Escreva as instruções em português, inclua perguntas de exemplo e não compartilhe com ninguém.
```

Depois, no agente:

```text
Quais equipamentos estão com risco alto ou médio de quebra hoje e o que a manutenção deve fazer?
```

**Confira:** o agente nasce privado, com as tabelas que a conversa usou, e responde com a
rosqueadora da SOR-PERF-05 em risco alto.

## 3. Documento e slides (slides em Beta)

No documento do plano, edite um trecho e baixe em PDF. Depois:

```text
Agora transforme esse plano em slides para a reunião de turno de amanhã às 7h: no máximo 6 slides, com o que aconteceu na SOR-PERF-03, o alerta da PERF-05, o plano com responsáveis e o custo evitado.
```

**Confira:** seis slides com notas do apresentador, editáveis, com **Present** e download em PDF.

![Slides gerados pelo Genie One](../docs/img/genie-one-slides.jpg)

## 4. Do gráfico do chat ao dashboard AI/BI

No gráfico de OEE por linha da conversa 1, menu **⋯ › Add to dashboard…** e crie um dashboard
novo. Depois:

```text
Mostre num gráfico de barras os minutos de parada não planejada por equipamento nas últimas 4 semanas na fábrica de Sorocaba, do maior para o menor.
```

No gráfico novo, **Add to dashboard… › Add to existing dashboard**.

**Confira:** os dois gráficos no mesmo dashboard, com as consultas do chat. Pedir "crie um
dashboard" em texto não monta o dashboard; o caminho é o menu do gráfico.

## 5. Uma frase vira o painel do turno (artifact, Beta)

Numa conversa nova:

```text
@mv_oee_manufatura Crie um artifact de uma página para o gerente da fábrica de Sorocaba: o painel do turno de hoje, com o OEE por linha nas últimas 4 semanas, as perdas em R$ por causa, o ranking de risco de quebra dos equipamentos pelo modelo preditivo e a rastreabilidade do lote de válvulas VLX-2611. Em português.
```

```text
Adicione ao painel, logo abaixo do alerta, um gráfico com a vibração diária da rosqueadora da SOR-PERF-05 nos últimos 14 dias junto com a probabilidade de falha do modelo.
```

**Confira:** indicadores no topo, o alerta da PERF-05 com cerca de 99% de risco e o gráfico novo
onde você pediu. Use **Ask Genie** em cima de um gráfico, o modo **Data** (os datasets ficam em
snapshot) e **Share**.

![Painel do turno como artifact](../docs/img/genie-one-painel.jpg)

## 6. Do prompt à rotina no e-mail (skill e agendamento, Public Preview)

Numa conversa nova:

```text
Você é o analista de confiabilidade da fábrica de Sorocaba. Prepare o boletim de saúde da fábrica para a reunião de turno das 7h, sempre com o último dia disponível na base:
1. OEE do último dia e dos últimos 7 dias por linha, só pela metric view mv_oee_manufatura (fonte oficial). Destaque linhas abaixo de 75% ou que caíram mais de 5 pontos.
2. As 3 maiores paradas não planejadas do último dia: equipamento, motivo e minutos.
3. Equipamentos com risco Alto ou Médio no modelo de manutenção preditiva, com fatores e ação recomendada.
4. Lotes de componentes com taxa de defeito acima de 2% nos últimos 7 dias.
5. Custo estimado das paradas do último dia (minutos x custo da hora parada da linha).
Formato: título com a data, blocos curtos com semáforo (🔴🟡🟢), no máximo uma tabela por bloco e 3 ações no final com responsável. Português, números no padrão brasileiro, sem jargão técnico.
```

```text
Ficou ótimo. Transforme esse pedido numa skill chamada boletim-saude-fabrica, para eu e o time rodarmos todo dia sem precisar reescrever o prompt.
```

Numa conversa nova, digite `/boletim`, escolha a skill e complete com "para a reunião de turno
de amanhã". Depois:

```text
Agende esse boletim para todo dia útil às 7h, usando a skill boletim-saude-fabrica, e me envie o resultado por e-mail.
```

Em **Schedules**, abra a tarefa e use **Run now**.

**Confira:** a skill em **Customizations › Skills**, a tarefa de segunda a sexta às 7h e o e-mail
com o boletim, o PDF anexo e o link **View in Genie One**. Depois do teste, pause a tarefa em
**Schedules** para não receber todo dia.

![Boletim no e-mail](../docs/img/genie-one-boletim-email.jpg)

## Armadilhas

- **Artifacts às vezes não salvam na primeira tentativa** ("indisponibilidade temporária"); o
  Genie One entrega um documento no lugar. "Tente salvar como artifact novamente" resolve.
- **O artifact é snapshot.** Quem recebe pelo Share vê os dados do momento em que o painel foi
  montado. Para acompanhar todo dia, use o dashboard AI/BI ou a tarefa agendada.
- **A skill fica no workspace onde foi criada**, em `/Workspace/Users/<você>/.assistant/skills/`.
  Para levar a outro workspace, use **Upload Skills** ou publique a skill no Unity Catalog.
- **Status em dezembro de 2026:** Genie One, Genie Agent a partir do chat e documentos em GA;
  skills e tarefas agendadas em Public Preview; artifacts (slides e painel) em Beta.
