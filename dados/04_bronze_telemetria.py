# Databricks notebook source
# MAGIC %md
# MAGIC # Aurora · Bronze da telemetria da planta
# MAGIC Tabela que o coletor de borda (o próprio app) escreve ao vivo pelo Zerobus Ingest.
# MAGIC Rode depois do `01_dados_manufatura` (que cria o schema) e antes do pipeline `telemetria_planta`.
# MAGIC Depois de criar o app, dê ao service principal dele `MODIFY` e `SELECT` nesta tabela.

# COMMAND ----------

dbutils.widgets.text("catalogo", "main", "Catálogo")
dbutils.widgets.text("schema", "manufatura_demo", "Schema")
FQ = f"{dbutils.widgets.get('catalogo').strip()}.{dbutils.widgets.get('schema').strip()}"

# COMMAND ----------

spark.sql(f"""
CREATE TABLE IF NOT EXISTS {FQ}.bronze_telemetria_planta (
  event_id STRING NOT NULL COMMENT 'Identificador único da leitura (o Zerobus entrega pelo menos uma vez; deduplicar por ele)',
  event_ts TIMESTAMP NOT NULL COMMENT 'Instante da leitura no CLP',
  fabrica_id STRING COMMENT 'Fábrica (SOR = Sorocaba, MAN = Manaus)',
  linha_id STRING COMMENT 'Linha de produção',
  equipamento_id STRING COMMENT 'Equipamento da linha (vazio para tags da linha ou da utilidade)',
  tag STRING NOT NULL COMMENT 'Tag do CLP: vibracao_mm_s, temperatura_c, velocidade_un_min, contagem_boas, contagem_refugo, energia_kwh, agua_l, estado',
  valor DOUBLE COMMENT 'Valor numérico da tag',
  unidade STRING COMMENT 'Unidade da tag',
  qualidade STRING COMMENT 'Qualidade do sinal: GOOD, UNCERTAIN, BAD',
  tipo_evento STRING COMMENT 'leitura, alarme ou estado',
  lote_componente STRING COMMENT 'Lote de componente em uso na linha no momento da leitura',
  cenario STRING COMMENT 'Cenário da simulação ativo (normal, lote_vlx2611)',
  coletor_ts TIMESTAMP COMMENT 'Instante em que o coletor de borda enviou a leitura'
) COMMENT 'Bronze da telemetria da planta, escrita ao vivo pelo coletor de borda (Databricks App) via Zerobus Ingest. Dados sintéticos de demonstração.'
TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true')
""")
print(f"{FQ}.bronze_telemetria_planta pronta")
