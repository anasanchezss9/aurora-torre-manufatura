# Genie da Torre de Controle

O espaço "Aurora · Planta ao vivo (Torre de Controle)" responde às perguntas feitas dentro do app.
`genie_planta.json` traz as tabelas, as instruções, os SQLs de exemplo e as perguntas sugeridas,
com `{{CATALOGO}}` e `{{SCHEMA}}` no lugar dos nomes; `criar_genie.py` troca os marcadores e cria
o espaço.

- O notebook só atualiza um espaço existente se ele tiver o mesmo título **e** apontar para o
  mesmo `catalogo.schema`; senão cria um novo. Para atualizar um espaço específico, passe o
  `space_id` no widget.
- A API acrescenta data e hora ao título quando já existe um espaço com o mesmo nome. O app procura
  pelo começo do título, entre os espaços que o service principal dele enxerga.
- O Genie do app responde com as permissões de quem pergunta (autorização do usuário, escopo
  `dashboards.genie` no bundle). Sem o escopo, responde com o service principal do app.

Perguntas para testar: "Onde estou perdendo mais dinheiro esta semana?", "Qual linha teve o pior
OEE na última semana?", "Para onde foram os produtos do lote VLX-2611?".

Para ajustar a outra planta, troque as instruções e as perguntas de exemplo do JSON pelos termos do
cliente (nomes de linha, motivos de parada, siglas).
