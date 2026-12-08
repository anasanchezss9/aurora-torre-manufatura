# Databricks notebook source
# MAGIC %md
# MAGIC # Aurora · Manufatura · dados da planta ao vivo (sintéticos)
# MAGIC Complementa `01_dados_manufatura` com o que a nova versão da Torre de Controle usa:
# MAGIC catálogo de tags dos CLPs, SKUs com preço e custo, perdas de OEE em R$, lotes de produto e expedição
# MAGIC (rastreabilidade), energia e água por turno e as features atuais do modelo de manutenção preditiva.
# MAGIC
# MAGIC História mantida: o lote de válvulas VLX-2611 passou pelas linhas SOR-PERF-01 e SOR-PERF-03 entre 10 e 16/11.
# MAGIC A qualidade bloqueou o componente em 16/11; o que foi produzido antes e ainda não tinha saído ficou em quarentena.

# COMMAND ----------

import numpy as np
import pandas as pd

dbutils.widgets.text("catalogo", "main", "Catálogo")
dbutils.widgets.text("schema", "manufatura_demo", "Schema")
CAT = dbutils.widgets.get("catalogo").strip()
SCH = dbutils.widgets.get("schema").strip()
FQ = f"{CAT}.{SCH}"
HOJE = pd.Timestamp("2026-11-25")
BLOQUEIO_VLX = pd.Timestamp("2026-11-16")
rng = np.random.default_rng(2611)


def salvar(df, nome, comentario, colunas):
    from pyspark.sql import functions as F
    sdf = spark.createDataFrame(df)
    for c, t in sdf.dtypes:
        if t == "double":
            sdf = sdf.withColumn(c, F.when(F.isnan(c), None).otherwise(F.col(c)))
    sdf.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{FQ}.{nome}")
    spark.sql(f"COMMENT ON TABLE {FQ}.{nome} IS '{comentario}'")
    for c, t in colunas.items():
        spark.sql(f"ALTER TABLE {FQ}.{nome} ALTER COLUMN {c} COMMENT '{t}'")


linhas = spark.table(f"{FQ}.dim_linha").toPandas()
equip = spark.table(f"{FQ}.dim_equipamento").toPandas()
prod = spark.table(f"{FQ}.fato_producao_turno").toPandas()
paradas = spark.table(f"{FQ}.fato_paradas").toPandas()
lotes_comp = spark.table(f"{FQ}.dim_lote_componente").toPandas()
defeitos = spark.table(f"{FQ}.fato_defeitos_qualidade").toPandas()
for df, c in [(prod, "data"), (paradas, "data"), (defeitos, "data"), (lotes_comp, "data_inicio_uso"), (lotes_comp, "data_fim_uso")]:
    df[c] = pd.to_datetime(df[c]).astype("datetime64[us]")

# COMMAND ----------

# MAGIC %md ## SKUs com preço e custo

# COMMAND ----------

PRECO = {  # preço médio de venda e custo unitário fictícios, em R$
    "Colônia Cítrica 150ml": (139.9, 31.0), "Colônia Floral 150ml": (139.9, 31.0),
    "Perfume Amadeirado 100ml": (189.9, 38.0), "Perfume Floral 100ml": (279.9, 52.0),
    "Eau de Parfum Oriental 75ml": (219.9, 44.0), "Eau de Parfum Frutal 75ml": (164.9, 35.0),
    "Shampoo Hidratante 300ml": (52.9, 9.8), "Condicionador Hidratante 300ml": (56.9, 10.4),
    "Hidratante Corporal Ameixa 400ml": (69.9, 12.1), "Hidratante Corporal Macadâmia 400ml": (69.9, 12.1),
    "Batom Cremoso Nude": (34.9, 6.2), "Batom Matte Vermelho": (74.9, 11.8),
    "Sabonete Vegetal Lavanda": (17.9, 3.1), "Sabonete Vegetal Aveia": (17.9, 3.1),
    "Óleo Corporal Amêndoas 200ml": (99.9, 18.5), "Óleo Corporal Trifásico 200ml": (109.9, 19.9),
}
skus = prod[["sku", "linha_id"]].drop_duplicates().merge(linhas[["linha_id", "categoria"]], on="linha_id")
skus["marca"] = skus.sku.str.split().str[0]
skus["preco_venda_brl"] = skus.sku.map(lambda s: PRECO[s][0])
skus["custo_unitario_brl"] = skus.sku.map(lambda s: PRECO[s][1])
salvar(skus, "dim_sku", "SKUs produzidos em cada linha, com preço médio de venda e custo unitário fictícios.",
       {"sku": "Produto acabado", "marca": "Marca do produto", "preco_venda_brl": "Preço médio de venda, em R$ (fictício)",
        "custo_unitario_brl": "Custo unitário de material e conversão, em R$ (fictício). Usado para valorar o refugo."})

# COMMAND ----------

# MAGIC %md ## Catálogo de tags dos CLPs (limites usados pela telemetria ao vivo)

# COMMAND ----------

sens = spark.sql(f"""
SELECT equipamento_id, percentile(vibracao_mm_s, 0.5) vib, percentile(temperatura_c, 0.5) temp
FROM {FQ}.fato_sensores_equipamento WHERE data_hora < '2026-08-17' GROUP BY 1""").toPandas()
tags = []
for _, e in equip.merge(sens, on="equipamento_id").iterrows():
    tags += [
        (e.linha_id, e.equipamento_id, "vibracao_mm_s", "mm/s", round(e.vib, 2), round(e.vib * 1.35, 2), round(e.vib * 1.8, 2), "maior_pior", "Vibração RMS do mancal principal"),
        (e.linha_id, e.equipamento_id, "temperatura_c", "°C", round(e.temp, 1), round(e.temp + 6, 1), round(e.temp + 10, 1), "maior_pior", "Temperatura do motor"),
        (e.linha_id, e.equipamento_id, "estado", "", 1.0, None, 0.0, "estado", "Estado do equipamento: 1 rodando, 0 parado"),
    ]
POT = {"Perfumaria": 55, "Cabelos": 70, "Corpo": 75, "Maquiagem": 90, "Sabonetes": 160, "Óleos": 60}
AGUA = {"Perfumaria": 6, "Cabelos": 14, "Corpo": 12, "Maquiagem": 4, "Sabonetes": 38, "Óleos": 9}
for _, l in linhas.iterrows():
    v = l.capacidade_un_hora / 60
    tags += [
        (l.linha_id, None, "velocidade_un_min", "un/min", round(v * 0.92, 1), round(v * 0.75, 1), round(v * 0.5, 1), "menor_pior", "Velocidade da linha"),
        (l.linha_id, None, "refugo_pct", "%", 1.0, 2.0, 4.0, "maior_pior", "Refugo no último minuto (rejeição da balança e do inspetor de vazamento)"),
        (l.linha_id, None, "potencia_kw", "kW", float(POT[l.categoria]), round(POT[l.categoria] * 1.15, 1), round(POT[l.categoria] * 1.3, 1), "maior_pior", "Potência elétrica da linha"),
        (l.linha_id, None, "agua_l_min", "L/min", float(AGUA[l.categoria]), round(AGUA[l.categoria] * 1.3, 1), round(AGUA[l.categoria] * 1.6, 1), "maior_pior", "Vazão de água da linha"),
    ]
dim_tag = pd.DataFrame(tags, columns=["linha_id", "equipamento_id", "tag", "unidade", "valor_normal", "limite_alerta", "limite_critico", "sentido", "descricao"])
salvar(dim_tag, "dim_tag", "Catálogo de tags dos CLPs da planta, com valor normal e limites de alerta e crítico. Usado pelo pipeline da telemetria ao vivo para classificar a severidade de cada leitura.",
       {"tag": "Nome da tag no CLP", "valor_normal": "Valor típico em operação normal", "limite_alerta": "Limite de alerta",
        "limite_critico": "Limite crítico", "sentido": "maior_pior, menor_pior ou estado"})

# COMMAND ----------

# MAGIC %md ## Perdas de OEE em R$ (seis grandes perdas)

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE TABLE {FQ}.fato_perdas_oee
COMMENT 'Perdas de OEE por linha, dia e turno, abertas nas seis grandes perdas e valoradas em R$. Os minutos somados de todas as perdas reconciliam com o OEE da metric view mv_oee_manufatura (OEE = 1 - minutos perdidos / tempo planejado). Tempo perdido vale o custo da hora parada da linha; refugo vale o custo unitário do SKU.'
AS
WITH p AS (
  SELECT linha_id, data, turno,
    CASE
      WHEN motivo = 'Falha mecânica' THEN 'Quebras de equipamento'
      WHEN motivo IN ('Setup - troca de SKU', 'Limpeza CIP') THEN 'Setup e limpeza'
      WHEN motivo LIKE 'Microparada%' OR motivo = 'Troca de bobina de rótulo' THEN 'Pequenas paradas'
      ELSE 'Esperas e ajustes'
    END perda,
    sum(duracao_min) minutos
  FROM {FQ}.fato_paradas GROUP BY ALL),
t AS (
  SELECT f.*, l.capacidade_un_hora, l.custo_hora_parada_brl, s.custo_unitario_brl
  FROM {FQ}.fato_producao_turno f JOIN {FQ}.dim_linha l USING (linha_id) JOIN {FQ}.dim_sku s USING (sku, linha_id)),
perdas AS (
  SELECT t.data, t.turno, t.fabrica_id, t.linha_id, t.sku, p.perda, 'Disponibilidade' pilar, p.minutos, CAST(NULL AS DOUBLE) unidades,
         p.minutos * t.custo_hora_parada_brl / 60 valor_brl
  FROM t JOIN p USING (linha_id, data, turno)
  UNION ALL
  SELECT data, turno, fabrica_id, linha_id, sku, 'Velocidade reduzida', 'Performance',
         greatest(tempo_operando_min - unidades_produzidas / (capacidade_un_hora / 60), 0),
         greatest(capacidade_un_hora / 60 * tempo_operando_min - unidades_produzidas, 0),
         greatest(tempo_operando_min - unidades_produzidas / (capacidade_un_hora / 60), 0) * custo_hora_parada_brl / 60
  FROM t
  UNION ALL
  SELECT data, turno, fabrica_id, linha_id, sku, 'Refugo e retrabalho', 'Qualidade',
         unidades_refugadas / (capacidade_un_hora / 60), unidades_refugadas, unidades_refugadas * custo_unitario_brl
  FROM t)
SELECT data, turno, fabrica_id, linha_id, sku, perda, pilar, round(minutos, 1) minutos, round(unidades) unidades, round(valor_brl, 2) valor_brl
FROM perdas WHERE minutos > 0
""")
for c, t in {"perda": "Uma das seis grandes perdas: Quebras de equipamento, Setup e limpeza, Esperas e ajustes, Pequenas paradas, Velocidade reduzida, Refugo e retrabalho",
             "pilar": "Pilar do OEE afetado: Disponibilidade, Performance ou Qualidade", "minutos": "Minutos de produção perdidos (refugo convertido em minutos equivalentes de capacidade)",
             "unidades": "Unidades perdidas (velocidade reduzida e refugo)", "valor_brl": "Valor da perda, em R$"}.items():
    spark.sql(f"ALTER TABLE {FQ}.fato_perdas_oee ALTER COLUMN {c} COMMENT '{t}'")

display(spark.sql(f"""
WITH pl AS (SELECT linha_id, sum(tempo_planejado_min) planejado FROM {FQ}.fato_producao_turno GROUP BY 1)
SELECT linha_id, round(1 - sum(minutos) / first(planejado), 4) oee_reconciliado, round(sum(valor_brl) / 1e6, 2) perdas_mi_brl
FROM {FQ}.fato_perdas_oee JOIN pl USING (linha_id) GROUP BY linha_id ORDER BY 1"""))

# COMMAND ----------

# MAGIC %md ## Lotes de produto acabado e expedição (rastreabilidade)

# COMMAND ----------

def lote_comp(linha, data):
    m = lotes_comp[(lotes_comp.linha_id == linha) & (lotes_comp.data_inicio_uso <= data) & (lotes_comp.data_fim_uso >= data)]
    return m.lote_componente.iloc[0] if len(m) else None

taxa_def = defeitos.groupby(["linha_id", "data", "turno"]).quantidade.sum()
lp = prod[prod.unidades_boas > 0].copy()
lp["lote_componente"] = [lote_comp(l, d) for l, d in zip(lp.linha_id, lp.data)]
lp["lote_produto"] = lp.linha_id.str.replace("SOR-", "C").str.replace("MAN-", "B").str.replace("-", "") + "-" + lp.data.dt.strftime("%y%m%d") + lp.turno
lp["defeitos"] = [taxa_def.get((l, d, t), 0) for l, d, t in zip(lp.linha_id, lp.data, lp.turno)]
lp["taxa_defeito"] = (lp.defeitos / lp.unidades_produzidas.clip(lower=1)).round(4)

remessas = []
CDS = [("CD Sudeste", ["SP", "RJ", "MG", "ES"], 0.42), ("CD Nordeste", ["BA", "PE", "CE", "MA", "PB"], 0.22), ("CD Sul", ["RS", "PR", "SC"], 0.16),
       ("CD Centro-Oeste", ["GO", "DF", "MT", "MS"], 0.10), ("CD Norte", ["PA", "AM", "TO"], 0.10)]
CANAIS = (["Consultoria de beleza", "E-commerce", "Lojas próprias", "Varejo parceiro"], [0.55, 0.2, 0.15, 0.1])
status_lote = []
n_rem = 0
for _, r in lp.iterrows():
    vlx = r.lote_componente == "VLX-2611"
    restante = int(r.unidades_boas)
    dia_exp = r.data + pd.Timedelta(days=int(rng.integers(1, 4)))
    enviado = 0
    while restante > 0 and dia_exp <= HOJE:
        if vlx and dia_exp >= BLOQUEIO_VLX:
            break
        q = min(restante, int(rng.integers(600, 4200)))
        cd = rng.choice(len(CDS), p=[c[2] for c in CDS])
        n_rem += 1
        lead = int(rng.integers(2, 7))
        remessas.append((f"REM-{n_rem:06d}", r.lote_produto, f"PED-{rng.integers(100000, 999999)}", dia_exp, CDS[cd][0], rng.choice(CDS[cd][1]),
                         rng.choice(CANAIS[0], p=CANAIS[1]), q, "Entregue" if dia_exp + pd.Timedelta(days=lead) <= HOJE else "Em trânsito"))
        restante -= q
        enviado += q
        dia_exp += pd.Timedelta(days=int(rng.integers(0, 3)))
    if vlx and restante > 0:
        status_lote.append(("Em quarentena", restante))
    elif r.taxa_defeito > 0.04 and restante > 0:
        status_lote.append(("Em análise", restante))
    else:
        status_lote.append(("Liberado", restante))

lp["status_qualidade"] = [s for s, _ in status_lote]
lp["unidades_em_estoque"] = [q for _, q in status_lote]
lotes = lp[["lote_produto", "data", "turno", "fabrica_id", "linha_id", "sku", "unidades_boas", "lote_componente", "taxa_defeito", "status_qualidade", "unidades_em_estoque"]] \
    .rename(columns={"data": "data_producao", "unidades_boas": "quantidade"})
salvar(lotes, "fato_lote_produto", "Lotes de produto acabado (um por linha, dia e turno), com o lote de componente usado, taxa de defeito e situação na qualidade.",
       {"lote_produto": "Código do lote de produto acabado", "lote_componente": "Lote de válvula spray em uso na linha (só perfumaria)",
        "taxa_defeito": "Defeitos de qualidade / unidades produzidas no turno", "status_qualidade": "Liberado, Em análise ou Em quarentena",
        "unidades_em_estoque": "Unidades do lote que ainda não foram expedidas"})
exp = pd.DataFrame(remessas, columns=["remessa_id", "lote_produto", "pedido_id", "data_expedicao", "centro_distribuicao", "uf_destino", "canal", "quantidade", "status_entrega"])
salvar(exp, "fato_expedicao", "Remessas de produto acabado da fábrica para os centros de distribuição, por lote de produto, pedido, canal e UF de destino.",
       {"centro_distribuicao": "Centro de distribuição de destino", "canal": "Canal de venda do pedido", "status_entrega": "Entregue ou Em trânsito"})

display(spark.sql(f"""
SELECT l.lote_componente, count(DISTINCT l.lote_produto) lotes, sum(l.quantidade) unidades, sum(l.unidades_em_estoque) em_quarentena,
       sum(e.quantidade) expedidas, count(DISTINCT e.uf_destino) ufs
FROM {FQ}.fato_lote_produto l LEFT JOIN {FQ}.fato_expedicao e USING (lote_produto)
WHERE l.lote_componente = 'VLX-2611' GROUP BY 1"""))

# COMMAND ----------

# MAGIC %md ## Energia e água por turno

# COMMAND ----------

KWH_UN = {"Perfumaria": 0.0042, "Cabelos": 0.0031, "Corpo": 0.0035, "Maquiagem": 0.0058, "Sabonetes": 0.0026, "Óleos": 0.0039}
L_UN = {"Perfumaria": 0.006, "Cabelos": 0.11, "Corpo": 0.09, "Maquiagem": 0.004, "Sabonetes": 0.08, "Óleos": 0.05}
cip = paradas[paradas.motivo == "Limpeza CIP"].groupby(["linha_id", "data", "turno"]).size()
setup = paradas[paradas.motivo == "Setup - troca de SKU"].groupby(["linha_id", "data", "turno"]).size()
vib = spark.sql(f"""SELECT linha_id, data_referencia data, max(vibracao_media_mm_s / vibracao_normal_mm_s) vib_rel
                    FROM {FQ}.fato_previsao_falha_diaria GROUP BY ALL""").toPandas()
vib["data"] = pd.to_datetime(vib.data).astype("datetime64[us]")
vib = vib.set_index(["linha_id", "data"]).vib_rel
u = prod.merge(linhas[["linha_id", "categoria"]], on="linha_id")
kwh, agua = [], []
for _, r in u.iterrows():
    k = (r.linha_id, r.data, r.turno)
    base = POT[r.categoria]
    desgaste = max(vib.get((r.linha_id, r.data), 1.0) - 1.0, 0) * 0.35
    retrabalho = 1 + min(r.unidades_refugadas / max(r.unidades_produzidas, 1), 0.2) * 1.5
    e = (base * (r.tempo_operando_min / 60) * (1 + desgaste) + base * 0.45 * (r.tempo_parado_min / 60) + KWH_UN[r.categoria] * r.unidades_produzidas) * retrabalho
    a = AGUA[r.categoria] * 0.35 * r.tempo_operando_min + L_UN[r.categoria] * r.unidades_produzidas + cip.get(k, 0) * rng.uniform(1800, 3400) + setup.get(k, 0) * rng.uniform(250, 450)
    kwh.append(e * rng.normal(1, 0.035))
    agua.append(a * rng.normal(1, 0.05))
u["energia_kwh"] = np.round(kwh, 1)
u["agua_l"] = np.round(agua, 0)
util = u[["data", "turno", "fabrica_id", "linha_id", "sku", "unidades_produzidas", "unidades_boas", "energia_kwh", "agua_l"]]
salvar(util, "fato_utilidades_turno", "Consumo de energia elétrica e água por linha, dia e turno. Para intensidade use kWh e litros por mil unidades boas.",
       {"energia_kwh": "Energia elétrica consumida no turno, em kWh", "agua_l": "Água consumida no turno, em litros (inclui limpezas CIP e setups)"})

semana = util.assign(semana=util.data.dt.to_period("W").dt.start_time).groupby(["linha_id", "semana"])[["energia_kwh", "agua_l", "unidades_boas"]].sum()
meta = semana.assign(kwh_mil=lambda d: d.energia_kwh / d.unidades_boas * 1000, l_mil=lambda d: d.agua_l / d.unidades_boas * 1000).reset_index() \
    .groupby("linha_id").agg(meta_kwh_mil_un=("kwh_mil", lambda s: round(s.quantile(0.3), 2)), meta_l_mil_un=("l_mil", lambda s: round(s.quantile(0.3), 1))).reset_index()
salvar(meta, "dim_meta_utilidades", "Meta de intensidade de energia (kWh por mil unidades boas) e de água (litros por mil unidades boas) por linha.",
       {"meta_kwh_mil_un": "Meta de kWh por mil unidades boas", "meta_l_mil_un": "Meta de litros de água por mil unidades boas"})

# COMMAND ----------

# MAGIC %md ## Features atuais do modelo (base do simulador "e se")

# COMMAND ----------

diario = spark.sql(f"""
SELECT s.equipamento_id, e.linha_id, date(s.data_hora) AS dia, avg(vibracao_mm_s) vib_media, avg(temperatura_c) temp_media,
       coalesce(stddev(torque_nm), 0) torque_desvio
FROM {FQ}.fato_sensores_equipamento s JOIN {FQ}.dim_equipamento e USING (equipamento_id) GROUP BY ALL""").toPandas()
diario["dia"] = pd.to_datetime(diario.dia)
diario = diario.sort_values(["equipamento_id", "dia"])
base = diario[diario.dia < diario.dia.min() + pd.Timedelta(days=14)].groupby("equipamento_id")[["vib_media", "temp_media", "torque_desvio"]].median()
diario = diario.join(base, on="equipamento_id", rsuffix="_normal")
diario["vib_relativa"] = diario.vib_media / diario.vib_media_normal
diario["temp_delta"] = diario.temp_media - diario.temp_media_normal
g = diario.groupby("equipamento_id")
diario["vib_tendencia_7d"] = (diario.vib_media - g.vib_media.shift(7)).fillna(0)
diario["temp_tendencia_7d"] = (diario.temp_media - g.temp_media.shift(7)).fillna(0)
prev = spark.sql(f"SELECT equipamento_id, max(data_abertura) ultima FROM {FQ}.fato_ordens_manutencao WHERE status = 'Concluída' GROUP BY 1").toPandas()
atual = diario[diario.dia == diario.dia.max()].merge(prev, on="equipamento_id", how="left")
atual["dias_desde_manutencao"] = (atual.dia - pd.to_datetime(atual.ultima)).dt.days.fillna(60).clip(upper=120)
custos = spark.sql(f"""SELECT equipamento_id, avg(CASE WHEN tipo_manutencao = 'Preventiva' THEN custo_brl END) custo_preventiva_brl,
                          avg(CASE WHEN tipo_manutencao = 'Corretiva' THEN custo_brl END) custo_corretiva_brl
                   FROM {FQ}.fato_ordens_manutencao GROUP BY 1""").toPandas()
atual = atual.merge(custos, on="equipamento_id", how="left")
feat = atual[["equipamento_id", "linha_id", "dia", "vib_relativa", "vib_tendencia_7d", "temp_delta", "temp_tendencia_7d", "torque_desvio", "dias_desde_manutencao",
              "vib_media", "vib_media_normal", "temp_media", "temp_media_normal", "torque_desvio_normal", "custo_preventiva_brl", "custo_corretiva_brl"]] \
    .rename(columns={"dia": "data_referencia"})
feat["dias_desde_manutencao"] = feat.dias_desde_manutencao.astype(float)
salvar(feat, "features_equipamento_atual", "Features de hoje de cada equipamento, no mesmo formato do modelo modelo_falha_equipamento@champion. Base do simulador e se da Torre de Controle.",
       {"vib_relativa": "Vibração média do dia / vibração normal do equipamento", "temp_delta": "Temperatura média do dia - temperatura normal, em °C",
        "torque_desvio": "Desvio-padrão do torque no dia", "custo_preventiva_brl": "Custo médio de uma preventiva neste equipamento, em R$",
        "custo_corretiva_brl": "Custo médio de uma corretiva neste equipamento, em R$"})
display(spark.table(f"{FQ}.features_equipamento_atual").orderBy("vib_relativa", ascending=False).limit(5))
