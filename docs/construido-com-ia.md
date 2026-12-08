# Como foi construído com IA

A demo inteira foi feita com um agente de código: o Cursor com o Claude escreveu os notebooks, o
backend, o frontend, os scripts do Blender e os roteiros de gravação, e operou o workspace pelo
Databricks CLI (jobs, pipeline, app, Lakebase, Genie). Minha formação é engenharia de dados, não
desenvolvimento web nem 3D; o que fiz foi definir o problema, a história dos dados e o critério de
aceite de cada passo.

## O ciclo

1. **A história antes do código.** Uma frase para cada coisa que a demo tem de mostrar: o OEE da
   SOR-PERF-03 cai para 59% na semana de 09/11 por duas causas que se somam (um lote de válvulas
   e uma rosqueadora que já vibrava), e hoje a SOR-PERF-05 repete o padrão. O gerador de dados
   planta essa história; o resto é ruído realista em volta.
2. **Um passo, uma medida no workspace.** O agente roda cada passo no workspace e confere o
   número com SQL (o vale de OEE, a data em que a vibração começou a subir, o risco do modelo)
   antes de seguir.
3. **Uma fonte de OEE.** O app, o Genie e o Genie One leem a mesma metric view
   `mv_oee_manufatura`, para o número ser o mesmo em todas as telas.
4. **Gravar só depois de testar ao vivo.** Os vídeos do Genie One foram montados a partir de
   prints reais das conversas (Chrome controlado pelo agente via CDP) e um compositor com câmera,
   cursor, destaque e legendas; o vídeo do app foi gravado com Playwright.

## Pedidos que funcionaram bem

- "Modele por script, não à mão": as máquinas e o galpão saem de funções bpy com parâmetros, e
  trocar o número de linhas é um argumento.
- "Tudo o que aparece na tela sai de uma tabela de cadastro": é o que deixa o app adaptável a outra
  planta sem mexer no código do 3D.
- "Teste o fluxo pelo `/api/*` antes de abrir a tela": criar a OS, aprovar e conferir o número SAP
  simulado e o Lakebase pela API pega quase tudo antes do navegador.

## Onde a IA errou e como foi pego

- **numpy diferente entre treino e app.** O modelo, treinado em serverless com numpy 2, não
  carregava no app ("PCG64 is not a known BitGenerator module"). O `/api/saude` mostrou o erro; o
  `requirements.txt` passou a fixar numpy 2.
- **Genie atualizado no lugar errado.** A primeira versão do `criar_genie.py` reaproveitava qualquer
  espaço com o mesmo título e sobrescreveu o Genie de outra instalação no mesmo workspace. Agora ele
  só reaproveita um espaço que já aponte para o mesmo catálogo e schema.
- **Malhas compartilhadas no Blender.** Juntar peças estáticas que reaproveitavam a mesma malha
  levava junto as peças animadas: a carga da empilhadeira virava o armazém inteiro andando. Cada
  peça passou a ganhar a sua cópia antes de juntar.
- **"Crie um dashboard" no chat não cria o dashboard.** O caminho no Genie One é o menu do gráfico
  (**Add to dashboard…**), e é o que o roteiro usa.

## O que é do produto e o que é desta demo

O Genie One, os artifacts, as skills e as tarefas agendadas são do produto, sem código. O app, o
gerador de dados, o modelo e a planta 3D são desta demo e estão todos neste repositório.
