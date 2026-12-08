# Databricks notebook source
# MAGIC %md
# MAGIC # Aurora · Manutenção preditiva (dados sintéticos)
# MAGIC Probabilidade de quebra de cada equipamento nos próximos 7 dias, a partir dos sensores IoT e do histórico de manutenção.
# MAGIC Treina com MLflow, registra no Unity Catalog (`modelo_falha_equipamento`, alias `champion`) e grava os scores em
# MAGIC `fato_previsao_falha_diaria` (histórico) e `previsao_falha_equipamento` (hoje).

# COMMAND ----------

# MAGIC %pip install -q "mlflow>=2.16" scikit-learn

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

import mlflow
import numpy as np
import pandas as pd
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import average_precision_score, precision_score, recall_score, roc_auc_score

dbutils.widgets.text("catalogo", "main", "Catálogo")
dbutils.widgets.text("schema", "manufatura_demo", "Schema")
CAT = dbutils.widgets.get("catalogo").strip()
SCH = dbutils.widgets.get("schema").strip()
FQ = f"{CAT}.{SCH}"
MODELO = f"{FQ}.modelo_falha_equipamento"
HOJE = pd.Timestamp("2026-11-25")
mlflow.set_registry_uri("databricks-uc")
from databricks.sdk import WorkspaceClient
_w = WorkspaceClient()
_pasta = f"/Users/{_w.current_user.me().user_name}/{SCH}"
_w.workspace.mkdirs(_pasta)
mlflow.set_experiment(f"{_pasta}/manutencao_preditiva")

# COMMAND ----------

diario = spark.sql(f"""
SELECT s.equipamento_id, e.linha_id, e.equipamento_nome, e.tipo, date(s.data_hora) AS dia,
       avg(vibracao_mm_s) vib_media, max(vibracao_mm_s) vib_max, avg(temperatura_c) temp_media,
       avg(corrente_a) corrente_media, coalesce(stddev(torque_nm), 0) torque_desvio
FROM {FQ}.fato_sensores_equipamento s JOIN {FQ}.dim_equipamento e USING (equipamento_id)
GROUP BY ALL
""").toPandas()
diario["dia"] = pd.to_datetime(diario.dia)
diario = diario.sort_values(["equipamento_id", "dia"])

base = diario[diario.dia < diario.dia.min() + pd.Timedelta(days=14)].groupby("equipamento_id")[["vib_media", "temp_media", "corrente_media"]].median()
diario = diario.join(base, on="equipamento_id", rsuffix="_normal")
diario["vib_relativa"] = diario.vib_media / diario.vib_media_normal
diario["temp_delta"] = diario.temp_media - diario.temp_media_normal
diario["corrente_delta"] = diario.corrente_media - diario.corrente_media_normal
g = diario.groupby("equipamento_id")
diario["vib_tendencia_7d"] = diario.vib_media - g.vib_media.shift(7)
diario["temp_tendencia_7d"] = diario.temp_media - g.temp_media.shift(7)
diario = diario.fillna({"vib_tendencia_7d": 0, "temp_tendencia_7d": 0})

prev = spark.sql(f"SELECT equipamento_id, data_abertura FROM {FQ}.fato_ordens_manutencao WHERE status = 'Concluída'").toPandas()
prev["data_abertura"] = pd.to_datetime(prev.data_abertura)
diario = pd.merge_asof(diario.sort_values("dia"), prev.sort_values("data_abertura"), left_on="dia", right_on="data_abertura", by="equipamento_id", direction="backward")
diario["dias_desde_manutencao"] = (diario.dia - diario.data_abertura).dt.days.fillna(60).clip(upper=120)

falhas = spark.sql(f"SELECT equipamento_id, data_hora_falha FROM {FQ}.fato_falhas_equipamento").toPandas()
falhas["dia_falha"] = pd.to_datetime(falhas.data_hora_falha).dt.normalize()
def rotulo(r):
    f = falhas[falhas.equipamento_id == r.equipamento_id].dia_falha
    return int(((f > r.dia) & (f <= r.dia + pd.Timedelta(days=7))).any())
diario["falha_7d"] = diario.apply(rotulo, axis=1)

FEATURES = ["vib_relativa", "vib_tendencia_7d", "temp_delta", "temp_tendencia_7d", "torque_desvio", "dias_desde_manutencao"]
print(diario.falha_7d.value_counts())

# COMMAND ----------

treino = diario[diario.dia < "2026-10-15"]
teste = diario[(diario.dia >= "2026-10-15") & (diario.dia <= HOJE - pd.Timedelta(days=7))]

with mlflow.start_run(run_name="gbm_falha_7d") as run:
    # monotonic_cst: mais vibração, temperatura, instabilidade de torque ou dias sem manutenção nunca reduzem o risco
    params = dict(max_depth=3, learning_rate=0.05, max_iter=150, min_samples_leaf=40, l2_regularization=1.0, monotonic_cst=[1] * len(FEATURES), random_state=7)
    modelo = HistGradientBoostingClassifier(**params).fit(treino[FEATURES], treino.falha_7d)
    p = modelo.predict_proba(teste[FEATURES])[:, 1]
    metricas = dict(auc=roc_auc_score(teste.falha_7d, p), average_precision=average_precision_score(teste.falha_7d, p),
                    precisao_limiar_0_5=precision_score(teste.falha_7d, p >= 0.5, zero_division=0),
                    recall_limiar_0_5=recall_score(teste.falha_7d, p >= 0.5, zero_division=0))
    mlflow.log_params(params)
    mlflow.log_metrics(metricas)
    pi = permutation_importance(modelo, teste[FEATURES], teste.falha_7d, scoring="average_precision", n_repeats=5, random_state=7)
    imp = pd.DataFrame({"feature": FEATURES, "importancia": pi.importances_mean}).sort_values("importancia", ascending=False)
    mlflow.log_table(imp, "importancia_features.json")
    mlflow.set_tags({"dominio": "manufatura", "alvo": "quebra em 7 dias", "dados": "sintéticos de demonstração"})
    info = mlflow.sklearn.log_model(modelo, artifact_path="modelo", input_example=treino[FEATURES].head(5),
                                    signature=infer_signature(treino[FEATURES], modelo.predict_proba(treino[FEATURES])[:, 1]),
                                    registered_model_name=MODELO)
    print(metricas)
    print(imp)

cli = MlflowClient()
versao = max(int(v.version) for v in cli.search_model_versions(f"name='{MODELO}'"))
cli.set_registered_model_alias(MODELO, "champion", versao)
cli.update_registered_model(MODELO, description="Probabilidade de quebra de equipamento nos próximos 7 dias a partir de sensores IoT (vibração, temperatura, corrente, torque) e dias desde a última manutenção. Dados sintéticos de demonstração Aurora Cosméticos · Manufatura.")

# COMMAND ----------

# Score diário com o modelo champion do Unity Catalog
champion = mlflow.sklearn.load_model(f"models:/{MODELO}@champion")
janela = diario[diario.dia >= "2026-10-15"].copy()
janela["prob_falha_7d"] = champion.predict_proba(janela[FEATURES])[:, 1].round(4)
janela["nivel_risco"] = np.select([janela.prob_falha_7d >= 0.8, janela.prob_falha_7d >= 0.4], ["Alto", "Médio"], "Baixo")

def fatores(r):
    f = []
    if r.vib_relativa >= 1.25:
        f.append(f"vibração {r.vib_relativa:.1f}x acima do normal ({r.vib_media:.1f} mm/s)".replace(".", ","))
    if r.vib_tendencia_7d >= 0.5:
        f.append(f"vibração subiu {r.vib_tendencia_7d:.1f} mm/s em 7 dias".replace(".", ","))
    if r.temp_delta >= 3:
        f.append(f"temperatura do mancal +{r.temp_delta:.0f} °C")
    if r.torque_desvio >= 0.08:
        f.append(f"torque instável (desvio {r.torque_desvio:.2f} Nm)".replace(".", ","))
    if r.dias_desde_manutencao >= 45:
        f.append(f"{int(r.dias_desde_manutencao)} dias sem preventiva")
    return "; ".join(f) if f else "sinais dentro do normal"

def acao(r):
    if r.nivel_risco == "Alto":
        return "Programar parada para inspeção e troca preventiva nas próximas 48 h"
    if r.nivel_risco == "Médio":
        return "Inspecionar no próximo setup e acompanhar tendência diariamente"
    return "Manter plano de preventiva"

janela["principais_fatores"] = janela.apply(fatores, axis=1)
janela["acao_recomendada"] = janela.apply(acao, axis=1)
janela["modelo"] = MODELO
janela["versao_modelo"] = str(versao)
saida = janela.rename(columns={"dia": "data_referencia", "vib_media": "vibracao_media_mm_s", "vib_media_normal": "vibracao_normal_mm_s", "temp_media": "temperatura_media_c"})[
    ["data_referencia", "equipamento_id", "linha_id", "equipamento_nome", "prob_falha_7d", "nivel_risco", "vibracao_media_mm_s", "vibracao_normal_mm_s",
     "temperatura_media_c", "torque_desvio", "dias_desde_manutencao", "principais_fatores", "acao_recomendada", "modelo", "versao_modelo"]]
saida["data_referencia"] = saida.data_referencia.dt.date
saida["dias_desde_manutencao"] = saida.dias_desde_manutencao.astype(int)

spark.createDataFrame(saida).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{FQ}.fato_previsao_falha_diaria")
spark.sql(f"COMMENT ON TABLE {FQ}.fato_previsao_falha_diaria IS 'Histórico diário da probabilidade de quebra em 7 dias por equipamento, gerado pelo modelo de manutenção preditiva registrado no Unity Catalog.'")
spark.sql(f"""CREATE OR REPLACE TABLE {FQ}.previsao_falha_equipamento
COMMENT 'Previsão mais recente (hoje) de quebra em 7 dias por equipamento, com nível de risco, fatores e ação recomendada. Modelo: {MODELO} (alias champion).'
AS SELECT * FROM {FQ}.fato_previsao_falha_diaria WHERE data_referencia = (SELECT max(data_referencia) FROM {FQ}.fato_previsao_falha_diaria)""")
for c, t in {"prob_falha_7d": "Probabilidade de quebra nos próximos 7 dias (0 a 1)", "nivel_risco": "Alto (>= 0,8), Médio (>= 0,4) ou Baixo",
             "principais_fatores": "Sinais que mais pesaram na previsão", "acao_recomendada": "Ação sugerida para a manutenção"}.items():
    for tb in ("fato_previsao_falha_diaria", "previsao_falha_equipamento"):
        spark.sql(f"ALTER TABLE {FQ}.{tb} ALTER COLUMN {c} COMMENT '{t}'")

display(spark.sql(f"SELECT equipamento_id, prob_falha_7d, nivel_risco, principais_fatores FROM {FQ}.previsao_falha_equipamento ORDER BY prob_falha_7d DESC LIMIT 8"))
display(spark.sql(f"SELECT data_referencia, prob_falha_7d FROM {FQ}.fato_previsao_falha_diaria WHERE equipamento_id = 'RSQ-PERF03' AND data_referencia BETWEEN '2026-11-01' AND '2026-11-14' ORDER BY 1"))

# COMMAND ----------

# Metric view de OEE (fonte única das fórmulas para dashboard, Genie e app)
spark.sql(f"""
CREATE OR REPLACE VIEW {FQ}.mv_oee_manufatura
WITH METRICS LANGUAGE YAML
COMMENT 'Indicadores oficiais de OEE da manufatura (disponibilidade, performance, qualidade) por fábrica, linha, turno e período.'
AS $$
version: 0.1
source: {FQ}.fato_producao_turno
joins:
  - name: dl
    source: {FQ}.dim_linha
    on: source.linha_id = dl.linha_id
dimensions:
  - name: Data
    expr: data
  - name: Semana
    expr: date_trunc('WEEK', data)
  - name: Mês
    expr: date_trunc('MONTH', data)
  - name: Fábrica
    expr: fabrica_id
  - name: Linha
    expr: linha_id
  - name: Categoria
    expr: dl.categoria
  - name: Turno
    expr: turno
  - name: SKU
    expr: sku
measures:
  - name: OEE
    expr: SUM(oee * tempo_planejado_min) / SUM(tempo_planejado_min)
  - name: Disponibilidade
    expr: SUM(tempo_operando_min) / SUM(tempo_planejado_min)
  - name: Performance
    expr: SUM(unidades_produzidas) / SUM(dl.capacidade_un_hora * tempo_operando_min / 60)
  - name: Qualidade
    expr: SUM(unidades_boas) / SUM(unidades_produzidas)
  - name: Unidades boas
    expr: SUM(unidades_boas)
  - name: Unidades refugadas
    expr: SUM(unidades_refugadas)
  - name: Minutos parados
    expr: SUM(tempo_parado_min)
$$""")
display(spark.sql(f"SELECT `Semana`, MEASURE(`OEE`) oee FROM {FQ}.mv_oee_manufatura WHERE `Linha` = 'SOR-PERF-03' GROUP BY ALL ORDER BY 1"))
