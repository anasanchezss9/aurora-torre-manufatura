"""Ordens de serviço no Lakebase (Postgres): a parte transacional do app.

No Databricks Apps, o recurso postgres injeta PGHOST, PGUSER, PGDATABASE e o endpoint (LAKEBASE_ENDPOINT); a senha é
uma credencial OAuth gerada com o service principal do app e renovada antes de expirar. O app é dono do schema.
"""
import os
import random
import re
import threading
import time
from datetime import date, datetime, timedelta
from decimal import Decimal

import psycopg
from psycopg.rows import dict_row

from .db import ws

# Cada app (homolog e produção) tem seu service principal, e o schema pertence a quem o criou: um schema por app.
SCHEMA = os.environ.get("LAKEBASE_SCHEMA") or re.sub(r"\W", "_", os.environ.get("DATABRICKS_APP_NAME", "torre")).lower()
PROJETO = os.environ.get("LAKEBASE_PROJECT", "manufatura-demo-ops")
_tok = {"v": None, "exp": 0.0}
_cfg: dict = {}
_lock = threading.Lock()

DDL = f"""
CREATE SCHEMA IF NOT EXISTS {SCHEMA};
CREATE TABLE IF NOT EXISTS {SCHEMA}.ordens_servico (
  os_id text PRIMARY KEY,
  numero_sap text,
  equipamento_id text NOT NULL,
  linha_id text NOT NULL,
  origem text NOT NULL,
  tipo text NOT NULL,
  prioridade text NOT NULL,
  acao text NOT NULL,
  peca text,
  responsavel text,
  prazo date,
  prob_falha_7d numeric,
  custo_estimado_brl numeric,
  custo_evitado_brl numeric,
  justificativa text,
  justificativa_fonte text,
  status text NOT NULL,
  criado_em timestamptz NOT NULL DEFAULT now(),
  criado_por text,
  aprovado_por text,
  aprovado_em timestamptz,
  concluido_em timestamptz
);
CREATE TABLE IF NOT EXISTS {SCHEMA}.eventos_os (
  id bigserial PRIMARY KEY,
  os_id text NOT NULL,
  ts timestamptz NOT NULL DEFAULT now(),
  usuario text,
  evento text NOT NULL,
  detalhe text
);
"""


def _config() -> dict:
    if _cfg:
        return _cfg
    w = ws()
    endpoint = os.environ.get("LAKEBASE_ENDPOINT")
    if not endpoint:
        eps = list(w.postgres.list_endpoints(parent=f"projects/{PROJETO}/branches/production"))
        endpoint = eps[0].name
    host = os.environ.get("PGHOST") or w.postgres.get_endpoint(endpoint).status.hosts.host
    user = os.environ.get("PGUSER") or w.current_user.me().user_name
    _cfg.update(endpoint=endpoint, host=host, user=user, db=os.environ.get("PGDATABASE", "databricks_postgres"))
    return _cfg


def _senha() -> str:
    with _lock:
        if _tok["v"] and time.time() < _tok["exp"]:
            return _tok["v"]
        c = _config()
        _tok["v"] = ws().postgres.generate_database_credential(endpoint=c["endpoint"]).token
        _tok["exp"] = time.time() + 40 * 60
        return _tok["v"]


def conectar():
    c = _config()
    return psycopg.connect(host=c["host"], dbname=c["db"], user=c["user"], password=_senha(), port=int(os.environ.get("PGPORT", "5432")),
                           sslmode="require", connect_timeout=15, row_factory=dict_row, autocommit=True)


def preparar():
    with conectar() as cx:
        cx.execute(DDL)


def _limpo(r: dict) -> dict:
    out = {}
    for k, v in r.items():
        if isinstance(v, Decimal):
            v = float(v)
        elif isinstance(v, (datetime, date)):
            v = v.isoformat()
        out[k] = v
    return out


def listar() -> list[dict]:
    with conectar() as cx:
        rows = cx.execute(f"SELECT * FROM {SCHEMA}.ordens_servico ORDER BY criado_em DESC LIMIT 60").fetchall()
        ev = cx.execute(f"SELECT os_id, ts, usuario, evento, detalhe FROM {SCHEMA}.eventos_os ORDER BY ts DESC LIMIT 200").fetchall()
    eventos: dict[str, list] = {}
    for e in ev:
        eventos.setdefault(e["os_id"], []).append(_limpo(e))
    return [_limpo(r) | {"eventos": eventos.get(r["os_id"], [])} for r in rows]


def abertas_por_equipamento() -> dict[str, dict]:
    with conectar() as cx:
        rows = cx.execute(f"SELECT * FROM {SCHEMA}.ordens_servico WHERE status IN ('Proposta', 'Aprovada', 'Em execução')").fetchall()
    return {r["equipamento_id"]: _limpo(r) for r in rows}


def criar(o: dict, usuario: str) -> dict:
    os_id = f"OS-{datetime.now():%y%m%d}-{random.randint(1000, 9999)}"
    prazo = date.today() + timedelta(days=1 if o["prioridade"] == "Urgente" else 3)
    with conectar() as cx:
        cx.execute(f"""INSERT INTO {SCHEMA}.ordens_servico (os_id, equipamento_id, linha_id, origem, tipo, prioridade, acao, peca, responsavel, prazo,
                       prob_falha_7d, custo_estimado_brl, custo_evitado_brl, justificativa, justificativa_fonte, status, criado_por)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Proposta',%s)""",
                   (os_id, o["equipamento_id"], o["linha_id"], o["origem"], o["tipo"], o["prioridade"], o["acao"], o.get("peca"), o.get("responsavel"), prazo,
                    o.get("prob_falha_7d"), o.get("custo_estimado_brl"), o.get("custo_evitado_brl"), o.get("justificativa"), o.get("justificativa_fonte"), usuario))
        cx.execute(f"INSERT INTO {SCHEMA}.eventos_os (os_id, usuario, evento, detalhe) VALUES (%s,%s,'Proposta criada',%s)", (os_id, usuario, o["origem"]))
        return _limpo(cx.execute(f"SELECT * FROM {SCHEMA}.ordens_servico WHERE os_id = %s", (os_id,)).fetchone())


def aprovar(os_id: str, usuario: str) -> dict:
    sap = f"41{random.randint(10_000_000, 99_999_999)}"
    with conectar() as cx:
        r = cx.execute(f"""UPDATE {SCHEMA}.ordens_servico SET status = 'Em execução', numero_sap = %s, aprovado_por = %s, aprovado_em = now()
                           WHERE os_id = %s AND status = 'Proposta' RETURNING *""", (sap, usuario, os_id)).fetchone()
        if not r:
            raise ValueError("OS não está mais pendente de aprovação")
        cx.execute(f"INSERT INTO {SCHEMA}.eventos_os (os_id, usuario, evento, detalhe) VALUES (%s,%s,'Aprovada',%s)", (os_id, usuario, f"Ordem SAP PM {sap} gerada"))
        return _limpo(r)


def rejeitar(os_id: str, usuario: str, motivo: str) -> None:
    with conectar() as cx:
        cx.execute(f"UPDATE {SCHEMA}.ordens_servico SET status = 'Rejeitada' WHERE os_id = %s AND status = 'Proposta'", (os_id,))
        cx.execute(f"INSERT INTO {SCHEMA}.eventos_os (os_id, usuario, evento, detalhe) VALUES (%s,%s,'Rejeitada',%s)", (os_id, usuario, motivo))


def concluir(os_id: str) -> None:
    with conectar() as cx:
        cx.execute(f"UPDATE {SCHEMA}.ordens_servico SET status = 'Concluída', concluido_em = now() WHERE os_id = %s", (os_id,))
        cx.execute(f"INSERT INTO {SCHEMA}.eventos_os (os_id, usuario, evento, detalhe) VALUES (%s,'coletor de borda','Concluída','Equipamento voltou a operar dentro do limite de vibração')", (os_id,))


def limpar_demo() -> None:
    with conectar() as cx:
        cx.execute(f"DELETE FROM {SCHEMA}.eventos_os")
        cx.execute(f"DELETE FROM {SCHEMA}.ordens_servico")
