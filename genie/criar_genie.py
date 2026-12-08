# Databricks notebook source
# MAGIC %md
# MAGIC # Aurora · Genie da Torre de Controle
# MAGIC Cria (ou atualiza) o espaço do Genie usado dentro do app, a partir de `genie_planta.json`:
# MAGIC tabelas, instruções, SQL de exemplo e perguntas sugeridas. Precisa das tabelas gold do pipeline
# MAGIC `telemetria_planta`, então rode depois da primeira atualização dele.

# COMMAND ----------

import json
import pathlib

from databricks.sdk import WorkspaceClient

dbutils.widgets.text("catalogo", "main", "Catálogo")
dbutils.widgets.text("schema", "manufatura_demo", "Schema")
dbutils.widgets.text("warehouse_id", "", "SQL warehouse")
dbutils.widgets.text("space_id", "", "Genie existente (vazio cria um novo)")
CAT = dbutils.widgets.get("catalogo").strip()
SCH = dbutils.widgets.get("schema").strip()
WAREHOUSE = dbutils.widgets.get("warehouse_id").strip()
SPACE = dbutils.widgets.get("space_id").strip()

# COMMAND ----------

w = WorkspaceClient()
modelo = json.loads((pathlib.Path.cwd() / "genie_planta.json").read_text(encoding="utf-8"))
espaco = json.dumps(modelo["serialized_space"], ensure_ascii=False).replace("{{CATALOGO}}", CAT).replace("{{SCHEMA}}", SCH)
corpo = {"title": modelo["title"], "description": modelo["description"], "warehouse_id": WAREHOUSE, "serialized_space": espaco}

def mesmo_schema(space_id: str) -> bool:
    s = w.api_client.do("GET", f"/api/2.0/genie/spaces/{space_id}", query={"include_serialized_space": "true"})
    return f"{CAT}.{SCH}." in (s.get("serialized_space") or "")


if not SPACE:
    existentes = w.api_client.do("GET", "/api/2.0/genie/spaces", query={"page_size": 100}).get("spaces", [])
    SPACE = next((s["space_id"] for s in existentes if (s.get("title") or "").startswith(modelo["title"]) and mesmo_schema(s["space_id"])), "")

r = w.api_client.do("PATCH", f"/api/2.0/genie/spaces/{SPACE}", body=corpo) if SPACE else w.api_client.do("POST", "/api/2.0/genie/spaces", body=corpo)
print(r.get("space_id"), r.get("title"))
dbutils.jobs.taskValues.set("genie_space_id", r.get("space_id"))
