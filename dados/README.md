# Dados, modelo e permissões

Notebooks que o job `aurora-preparar-demo` roda em sequência, em serverless. Todos têm os widgets
`catalogo` e `schema`, que o job preenche com as variáveis do bundle.

| Notebook | O que faz | Tempo no teste |
|---|---|---|
| `01_dados_manufatura.py` | fábricas, linhas, equipamentos, produção por turno (OEE), paradas, defeitos, lotes, sensores por hora e ordens de manutenção, de 03/08 a 25/11/2026 | ~7 min |
| `02_modelo_manutencao_preditiva.py` | treina o modelo de falha em 7 dias, registra no Unity Catalog com alias `champion`, grava as previsões e cria a metric view `mv_oee_manufatura` | ~3 min |
| `03_dados_planta_ao_vivo.py` | catálogo de tags dos CLPs, SKUs com preço e custo, perdas de OEE em R$, lotes de produto e expedição, energia e água, features atuais do modelo | ~3 min |
| `04_bronze_telemetria.py` | a bronze que o coletor do app escreve pelo Zerobus | segundos |
| `05_permissoes_app.py` | grants do service principal do app no schema e na bronze, `CAN_MANAGE` no pipeline e `CAN_RUN` no Genie | segundos |

## A história plantada

- Semana de 09/11/2026: o OEE da SOR-PERF-03 cai de cerca de 82% para 59%. Duas causas: o lote de
  válvulas VLX-2611 (fornecedor Valvex) com vazamento, que entrou em 10/11, e a rosqueadora
  RSQ-PERF03, com vibração subindo desde 04/11, que quebrou em 13/11.
- Hoje (25/11): a rosqueadora RSQ-PERF05 repete a assinatura, com 99% de risco de quebra em 7 dias
  e a preventiva adiada.
- O lote VLX-2611 virou 26 lotes de produto; parte segue em quarentena e parte já foi expedida.

O "hoje" dos notebooks é `HOJE = 2026-11-25`; as datas são fixas para a história bater em
qualquer dia em que você rodar.

## Com dado real

Não rode o `01` nem o `03` inteiros: eles geram dado sintético. Preencha as tabelas de cadastro e
os fatos com os mesmos nomes de colunas, rode o `02` inteiro e, do `03`, só os trechos que derivam
tabelas a partir das outras (`fato_perdas_oee` e `features_equipamento_atual`). O AUC de 0,99 do
modelo é do dado sintético; com dado real será menor.
