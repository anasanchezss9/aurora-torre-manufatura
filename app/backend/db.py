"""Acesso ao SQL warehouse (Statement Execution API) com o service principal do app, e cache em memória."""
import os
import re
import threading
import time


from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import Disposition, Format, StatementState

FQ = os.environ["SCHEMA_FQ"]
WAREHOUSE = os.environ["WAREHOUSE_ID"]
ID = re.compile(r"^[A-Z]{2,5}-[A-Z0-9-]{3,12}$")

_w = None
_lock = threading.Lock()
NUM = {"INT", "LONG", "BIGINT", "DOUBLE", "FLOAT", "DECIMAL", "SHORT", "BYTE"}


def ws() -> WorkspaceClient:
    global _w
    with _lock:
        if _w is None:
            _w = WorkspaceClient()
        return _w


def sql(statement: str) -> list[dict]:
    w = ws()
    r = w.statement_execution.execute_statement(
        warehouse_id=WAREHOUSE, statement=statement, wait_timeout="30s", format=Format.JSON_ARRAY, disposition=Disposition.INLINE)
    while r.status and r.status.state in (StatementState.PENDING, StatementState.RUNNING):
        time.sleep(0.6)
        r = w.statement_execution.get_statement(r.statement_id)
    if not r.status or r.status.state != StatementState.SUCCEEDED:
        erro = r.status.error.message if r.status and r.status.error else str(r.status)
        raise RuntimeError(erro[:600])
    cols = [(c.name, c.type_name.value if c.type_name else "") for c in r.manifest.schema.columns]
    out = []
    for row in (r.result.data_array if r.result and r.result.data_array else []):
        out.append({n: (None if v is None else float(v) if t in NUM else v) for (n, t), v in zip(cols, row)})
    return out


def id_valido(v: str | None) -> str:
    if not v or not ID.match(v):
        raise ValueError("identificador inválido")
    return v


_cache: dict[str, tuple[float, object]] = {}
_cache_locks: dict[str, threading.Lock] = {}


def cached(chave: str, fn, ttl: float = 600):
    hit = _cache.get(chave)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    lk = _cache_locks.setdefault(chave, threading.Lock())
    with lk:
        hit = _cache.get(chave)
        if hit and time.time() - hit[0] < ttl:
            return hit[1]
        v = fn()
        _cache[chave] = (time.time(), v)
        return v


def invalidar(chave: str):
    _cache.pop(chave, None)
