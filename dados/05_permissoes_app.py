# Databricks notebook source
# MAGIC %md
# MAGIC # Aurora · Permissões do app
# MAGIC Dá ao service principal do app o que ele usa e que o bundle não declara como recurso:
# MAGIC leitura no schema (tabelas, metric view e modelo), escrita só na bronze da telemetria,
# MAGIC `CAN_MANAGE` no pipeline (o app liga o pipeline quando alguém abre a tela) e `CAN_RUN` no Genie.
# MAGIC Rode depois do `bundle deploy` (que cria o app) e do Genie.

# COMMAND ----------

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.iam import AccessControlRequest, PermissionLevel

dbutils.widgets.text("catalogo", "main", "Catálogo")
dbutils.widgets.text("schema", "manufatura_demo", "Schema")
dbutils.widgets.text("app", "aurora-torre-manufatura", "Nome do app")
dbutils.widgets.text("pipeline_id", "", "Pipeline telemetria_planta")
dbutils.widgets.text("genie_space_id", "", "Genie (vazio procura pelo título)")
CAT = dbutils.widgets.get("catalogo").strip()
SCH = dbutils.widgets.get("schema").strip()
FQ = f"{CAT}.{SCH}"
APP = dbutils.widgets.get("app").strip()
PIPELINE = dbutils.widgets.get("pipeline_id").strip()
GENIE = dbutils.widgets.get("genie_space_id").strip()

w = WorkspaceClient()
sp = w.apps.get(APP).service_principal_client_id
print(f"service principal do app {APP}: {sp}")

# COMMAND ----------

for g in [
    f"GRANT USE CATALOG ON CATALOG `{CAT}` TO `{sp}`",
    f"GRANT USE SCHEMA, SELECT, EXECUTE ON SCHEMA {FQ} TO `{sp}`",
    f"GRANT MODIFY, SELECT ON TABLE {FQ}.bronze_telemetria_planta TO `{sp}`",
]:
    spark.sql(g)
    print(g)

# COMMAND ----------

if PIPELINE:
    w.permissions.update("pipelines", PIPELINE, access_control_list=[
        AccessControlRequest(service_principal_name=sp, permission_level=PermissionLevel.CAN_MANAGE)])
    print(f"CAN_MANAGE no pipeline {PIPELINE}")

if not GENIE:
    try:
        GENIE = dbutils.jobs.taskValues.get(taskKey="genie", key="genie_space_id", default="")
    except Exception:  # noqa: BLE001
        GENIE = ""
if GENIE:
    w.api_client.do("PATCH", f"/api/2.0/permissions/genie/{GENIE}", body={
        "access_control_list": [{"service_principal_name": sp, "permission_level": "CAN_RUN"}]})
    print(f"CAN_RUN no Genie {GENIE}")
