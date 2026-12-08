import dlt
from pyspark.sql import functions as F

FQ = f"{spark.conf.get('catalogo')}.{spark.conf.get('schema')}"


@dlt.table(
    name="silver_telemetria_planta",
    comment="Telemetria da planta deduplicada (o Zerobus entrega pelo menos uma vez) e classificada pelos limites do catálogo de tags dim_tag. Dados sintéticos.",
)
@dlt.expect_or_drop("valor_presente", "valor IS NOT NULL")
@dlt.expect("sinal_bom", "qualidade <> 'BAD'")
def silver_telemetria_planta():
    tags = spark.read.table(f"{FQ}.dim_tag").select(
        "linha_id", F.coalesce("equipamento_id", F.lit("")).alias("eq_key"), "tag", "valor_normal", "limite_alerta", "limite_critico", "sentido")
    bronze = (
        spark.readStream.table(f"{FQ}.bronze_telemetria_planta")
        .where("tipo_evento <> 'teste'")
        .withWatermark("event_ts", "10 minutes")
        .dropDuplicatesWithinWatermark(["event_id"])
        .withColumn("eq_key", F.coalesce("equipamento_id", F.lit("")))
    )
    v, a, c = F.col("valor"), F.col("limite_alerta"), F.col("limite_critico")
    severidade = (
        F.when(F.col("sentido") == "estado", F.when(v == 0, "critico").otherwise("normal"))
        .when(F.col("sentido") == "menor_pior", F.when(v <= c, "critico").when(v <= a, "alerta").otherwise("normal"))
        .when(v >= c, "critico").when(v >= a, "alerta").otherwise("normal")
    )
    return (
        bronze.join(F.broadcast(tags), ["linha_id", "eq_key", "tag"], "left")
        .withColumn("severidade", F.when(F.col("sentido").isNull(), "sem_limite").otherwise(severidade))
        .withColumn("atraso_ingestao_s", (F.unix_micros("coletor_ts") - F.unix_micros("event_ts")) / 1e6)
        .withColumn("chave_tag", F.concat_ws("|", "linha_id", "eq_key", "tag"))
        .drop("eq_key", "sentido")
    )


dlt.create_streaming_table(
    name="gold_tag_estado",
    comment="Último valor de cada tag da planta (um registro por linha, equipamento e tag), mantido por AUTO CDC a partir da silver.",
)
dlt.apply_changes(
    target="gold_tag_estado",
    source="silver_telemetria_planta",
    keys=["chave_tag"],
    sequence_by=F.col("event_ts"),
    except_column_list=["event_id"],
    stored_as_scd_type=1,
)


@dlt.table(
    name="gold_telemetria_minuto",
    comment="Telemetria da planta agregada por minuto e linha: velocidade, refugo, potência, água e a pior vibração relativa entre os equipamentos.",
)
def gold_telemetria_minuto():
    s = dlt.read("silver_telemetria_planta").withColumn("minuto", F.date_trunc("minute", "event_ts"))
    return s.groupBy("fabrica_id", "linha_id", "minuto").agg(
        F.avg(F.when(F.col("tag") == "velocidade_un_min", F.col("valor"))).alias("velocidade_un_min"),
        F.avg(F.when(F.col("tag") == "refugo_pct", F.col("valor"))).alias("refugo_pct"),
        F.avg(F.when(F.col("tag") == "potencia_kw", F.col("valor"))).alias("potencia_kw"),
        F.avg(F.when(F.col("tag") == "agua_l_min", F.col("valor"))).alias("agua_l_min"),
        F.max(F.when(F.col("tag") == "vibracao_mm_s", F.col("valor") / F.col("valor_normal"))).alias("vibracao_relativa_max"),
        F.max(F.when(F.col("tag") == "temperatura_c", F.col("valor") - F.col("valor_normal"))).alias("temperatura_delta_max"),
        F.count(F.when(F.col("severidade").isin("alerta", "critico"), 1)).alias("leituras_fora_do_limite"),
        F.count("*").alias("leituras"),
    )


@dlt.table(
    name="gold_alarmes_planta",
    comment="Alarmes da telemetria ao vivo: leituras acima do limite de alerta ou crítico, agrupadas por equipamento, tag e minuto.",
)
def gold_alarmes_planta():
    s = dlt.read("silver_telemetria_planta").where("severidade IN ('alerta', 'critico')")
    return s.groupBy("fabrica_id", "linha_id", "equipamento_id", "tag", F.date_trunc("minute", "event_ts").alias("minuto")).agg(
        F.max("severidade").alias("severidade"),
        F.max("valor").alias("valor_max"),
        F.min("valor").alias("valor_min"),
        F.first("limite_alerta").alias("limite_alerta"),
        F.first("limite_critico").alias("limite_critico"),
        F.first("lote_componente").alias("lote_componente"),
        F.count("*").alias("leituras"),
    )
