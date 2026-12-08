"""Torre de Controle da Manufatura · backend FastAPI do Databricks App."""
import os
import random
import threading
import time
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ia, lakebase, modelo
from .db import FQ, cached, id_valido, invalidar, sql, ws
from .simulador import EQ_QUEBRA, Planta
from .zerobus import Coletor

HOST = os.environ.get("DATABRICKS_HOST", "")
GENIE_ONE_URL = os.environ.get("GENIE_ONE_URL", f"https://{HOST}/one")
PIPELINE_ID = os.environ.get("PIPELINE_ID", "")
STATIC = Path(__file__).resolve().parent.parent / "static"

app = FastAPI(title="Torre de Controle da Manufatura")


def usuario(req: Request) -> str:
    return req.headers.get("x-forwarded-email") or req.headers.get("x-forwarded-preferred-username") or "usuario.local"


def token_usuario(req: Request) -> str | None:
    return req.headers.get("x-forwarded-access-token")


@app.exception_handler(Exception)
async def erro(_: Request, e: Exception):
    status = 400 if isinstance(e, ValueError) else 503 if "carregando" in str(e) else 500
    return JSONResponse({"erro": str(e)[:500]}, status_code=status)


# ---------------------------------------------------------------- ordens de serviço: Lakebase, com memória de reserva
class OSMemoria:
    def __init__(self):
        self.itens: dict[str, dict] = {}

    def listar(self):
        return sorted(self.itens.values(), key=lambda o: o["criado_em"], reverse=True)

    def abertas_por_equipamento(self):
        return {o["equipamento_id"]: o for o in self.itens.values() if o["status"] in ("Proposta", "Aprovada", "Em execução")}

    def criar(self, o, u):
        os_id = f"OS-{datetime.now():%y%m%d}-{random.randint(1000, 9999)}"
        self.itens[os_id] = {**o, "os_id": os_id, "status": "Proposta", "criado_em": datetime.now().isoformat(), "criado_por": u, "numero_sap": None,
                             "eventos": [{"ts": datetime.now().isoformat(), "usuario": u, "evento": "Proposta criada", "detalhe": o["origem"]}]}
        return self.itens[os_id]

    def aprovar(self, os_id, u):
        o = self.itens[os_id]
        if o["status"] != "Proposta":
            raise ValueError("OS não está mais pendente de aprovação")
        o.update(status="Em execução", numero_sap=f"41{random.randint(10_000_000, 99_999_999)}", aprovado_por=u, aprovado_em=datetime.now().isoformat())
        o["eventos"].insert(0, {"ts": datetime.now().isoformat(), "usuario": u, "evento": "Aprovada", "detalhe": f"Ordem SAP PM {o['numero_sap']} gerada"})
        return o

    def rejeitar(self, os_id, u, motivo):
        self.itens[os_id]["status"] = "Rejeitada"

    def concluir(self, os_id):
        if os_id in self.itens:
            self.itens[os_id].update(status="Concluída", concluido_em=datetime.now().isoformat())

    def limpar_demo(self):
        self.itens.clear()


class Ordens:
    def __init__(self):
        self.fonte, self.erro, self.mem = "carregando", None, OSMemoria()
        self.pronto = threading.Event()
        threading.Thread(target=self._preparar, daemon=True).start()

    def _preparar(self):
        try:
            lakebase.preparar()
            self.fonte = "lakebase"
        except Exception as e:  # noqa: BLE001
            self.fonte, self.erro = "memória", str(e)[:300]
        self.pronto.set()

    def __getattr__(self, nome):
        self.pronto.wait(timeout=45)
        alvo = lakebase if self.fonte == "lakebase" else self.mem
        return getattr(alvo, nome)


ordens = Ordens()
coletor = Coletor()


def base_planta() -> dict:
    linhas = sql(f"""
        SELECT l.*, c.lote_atual FROM {FQ}.dim_linha l
        LEFT JOIN (SELECT linha_id, max_by(lote_componente, data_fim_uso) lote_atual FROM {FQ}.dim_lote_componente GROUP BY 1) c USING (linha_id)
        ORDER BY l.linha_id""")
    eqs = sql(f"""
        SELECT e.equipamento_id, e.linha_id, e.tipo, e.equipamento_nome,
               tv.valor_normal vib_normal, tv.limite_alerta vib_alerta, tv.limite_critico vib_critico, tt.valor_normal temp_normal,
               coalesce(f.vib_relativa, 1.0) vib_rel_base, coalesce(f.temp_delta, 0.0) temp_delta_base, coalesce(p.prob_falha_7d, 0.01) prob
        FROM {FQ}.dim_equipamento e
        JOIN {FQ}.dim_tag tv ON tv.equipamento_id = e.equipamento_id AND tv.tag = 'vibracao_mm_s'
        JOIN {FQ}.dim_tag tt ON tt.equipamento_id = e.equipamento_id AND tt.tag = 'temperatura_c'
        LEFT JOIN {FQ}.features_equipamento_atual f ON f.equipamento_id = e.equipamento_id
        LEFT JOIN {FQ}.previsao_falha_equipamento p ON p.equipamento_id = e.equipamento_id""")
    for e in eqs:
        e["prob_base"] = e["prob"]
    return {"linhas": linhas, "equipamentos": eqs}


def concluir_os(os_id: str):
    try:
        ordens.concluir(os_id)
    except Exception:  # noqa: BLE001
        pass


planta = Planta(base_planta, coletor, concluir_os)
modelo.carregar()


# ---------------------------------------------------------------- pipeline sob demanda e caminho do dado
pipeline_estado: dict = {"estado": None, "ultima_atualizacao": None, "ultimo_disparo": 0.0, "erro": None}


def _vigiar_pipeline():
    while True:
        try:
            p = ws().pipelines.get(PIPELINE_ID)
            ult = (p.latest_updates or [None])[0]
            pipeline_estado.update(estado=p.state.value if p.state else None, ultima_atualizacao=ult.creation_time if ult else None,
                                   ultimo_status=ult.state.value if ult and ult.state else None, erro=None)
            rodando = p.state and p.state.value == "RUNNING"
            if not coletor.mock and planta.ativo() and not rodando and time.time() - pipeline_estado["ultimo_disparo"] > 120:
                ws().pipelines.start_update(PIPELINE_ID)
                pipeline_estado["ultimo_disparo"] = time.time()
        except Exception as e:  # noqa: BLE001
            pipeline_estado["erro"] = str(e)[:200]
        time.sleep(20)


threading.Thread(target=_vigiar_pipeline, daemon=True, name="pipeline").start()


def fluxo_lakehouse() -> dict:
    def q():
        [r] = sql(f"""SELECT
            (SELECT count(*) FROM {FQ}.bronze_telemetria_planta WHERE event_ts > current_timestamp() - INTERVAL 60 SECONDS) bronze_ultimo_min,
            (SELECT max(event_ts) FROM {FQ}.bronze_telemetria_planta) bronze_ultimo,
            (SELECT count(*) FROM {FQ}.silver_telemetria_planta) silver_linhas,
            (SELECT max(event_ts) FROM {FQ}.gold_tag_estado) gold_ultimo,
            (SELECT count_if(severidade IN ('alerta', 'critico')) FROM {FQ}.gold_tag_estado WHERE event_ts > current_timestamp() - INTERVAL 15 MINUTES) gold_alarmes,
            current_timestamp() agora""")
        return r
    try:
        return cached("fluxo", q, ttl=6)
    except Exception as e:  # noqa: BLE001
        return {"erro": str(e)[:200]}


# ---------------------------------------------------------------- rotas: visão histórica (as mesmas da primeira versão)
@app.get("/api/config")
def config(req: Request):
    return {"genieOneUrl": GENIE_ONE_URL, "fonte": FQ, "usuario": usuario(req), "zerobus": coletor.estado()["modo"], "ordens": ordens.fonte,
            "modelo": modelo.info(), "genie_space": ia.espaco(), "genie_identidade": "usuario" if token_usuario(req) else "app"}


@app.get("/api/kpis")
def kpis():
    def q():
        [p] = sql(f"""
          WITH m AS (SELECT max(data) d FROM {FQ}.fato_producao_turno)
          SELECT max(m.d) hoje,
            sum(CASE WHEN data > date_sub(m.d, 7) THEN oee * tempo_planejado_min END) / sum(CASE WHEN data > date_sub(m.d, 7) THEN tempo_planejado_min END) oee_7d,
            sum(CASE WHEN data <= date_sub(m.d, 7) THEN oee * tempo_planejado_min END) / sum(CASE WHEN data <= date_sub(m.d, 7) THEN tempo_planejado_min END) oee_7d_ant,
            sum(CASE WHEN data > date_sub(m.d, 7) THEN unidades_boas END) boas_7d,
            sum(CASE WHEN data <= date_sub(m.d, 7) THEN unidades_boas END) boas_7d_ant,
            sum(CASE WHEN data > date_sub(m.d, 7) THEN unidades_refugadas END) refugo_7d
          FROM {FQ}.fato_producao_turno, m WHERE data > date_sub(m.d, 14)""")
        [pa] = sql(f"""
          WITH m AS (SELECT max(data) d FROM {FQ}.fato_paradas)
          SELECT sum(CASE WHEN data > date_sub(m.d, 7) THEN duracao_min END) / 60 horas_7d,
                 sum(CASE WHEN data <= date_sub(m.d, 7) THEN duracao_min END) / 60 horas_7d_ant
          FROM {FQ}.fato_paradas, m WHERE tipo_parada = 'Não planejada' AND data > date_sub(m.d, 14)""")
        [r] = sql(f"SELECT count_if(nivel_risco = 'Alto') alto, count_if(nivel_risco = 'Médio') medio, count(*) total FROM {FQ}.previsao_falha_equipamento")
        return {**p, **pa, "risco": r}
    return cached("kpis", q)


@app.get("/api/heatmap")
def heatmap():
    return cached("heatmap", lambda: sql(f"""
        SELECT `Linha` linha_id, `Semana` semana, MEASURE(`OEE`) oee, MEASURE(`Disponibilidade`) disponibilidade,
               MEASURE(`Performance`) performance, MEASURE(`Qualidade`) qualidade, MEASURE(`Minutos parados`) minutos_parados
        FROM {FQ}.mv_oee_manufatura WHERE `Semana` >= '2026-08-31' GROUP BY ALL ORDER BY 1, 2"""))


@app.get("/api/linhas")
def linhas():
    return cached("linhas", lambda: sql(f"""
        WITH m AS (SELECT max(data) d FROM {FQ}.fato_producao_turno),
        o AS (
          SELECT linha_id,
            sum(CASE WHEN data > date_sub(m.d, 7) THEN oee * tempo_planejado_min END) / sum(CASE WHEN data > date_sub(m.d, 7) THEN tempo_planejado_min END) oee_7d,
            sum(CASE WHEN data <= date_sub(m.d, 7) THEN oee * tempo_planejado_min END) / sum(CASE WHEN data <= date_sub(m.d, 7) THEN tempo_planejado_min END) oee_7d_ant
          FROM {FQ}.fato_producao_turno, m WHERE data > date_sub(m.d, 14) GROUP BY linha_id),
        r AS (SELECT linha_id, max(prob_falha_7d) risco_max, max_by(equipamento_id, prob_falha_7d) equipamento_risco FROM {FQ}.previsao_falha_equipamento GROUP BY linha_id)
        SELECT l.linha_id, l.linha_nome, l.categoria, l.capacidade_un_hora, l.custo_hora_parada_brl, f.fabrica_id, f.fabrica_nome, f.cidade, f.uf,
               o.oee_7d, o.oee_7d_ant, r.risco_max, r.equipamento_risco
        FROM {FQ}.dim_linha l JOIN {FQ}.dim_fabrica f USING (fabrica_id) JOIN o USING (linha_id) JOIN r USING (linha_id) ORDER BY l.linha_id"""))


@app.get("/api/risco")
def risco():
    return cached("risco", lambda: sql(f"""
        SELECT p.*, e.tipo, e.fabricante FROM {FQ}.previsao_falha_equipamento p JOIN {FQ}.dim_equipamento e USING (equipamento_id, linha_id)
        ORDER BY prob_falha_7d DESC"""))


@app.get("/api/equipamentos")
def equipamentos(linha: str):
    linha = id_valido(linha)
    return cached("eqs:" + linha, lambda: sql(f"""
        SELECT e.equipamento_id, e.equipamento_nome, e.tipo, p.prob_falha_7d, p.nivel_risco
        FROM {FQ}.dim_equipamento e LEFT JOIN {FQ}.previsao_falha_equipamento p USING (equipamento_id)
        WHERE e.linha_id = '{linha}' ORDER BY CASE e.tipo WHEN 'ENC' THEN 1 WHEN 'EXT' THEN 1 WHEN 'FUS' THEN 1 WHEN 'RSQ' THEN 2 WHEN 'CRT' THEN 2 WHEN 'MOL' THEN 2
          WHEN 'ROT' THEN 3 WHEN 'PRS' THEN 3 WHEN 'ENCT' THEN 4 WHEN 'EMB' THEN 4 ELSE 5 END"""))


@app.get("/api/equipamento")
def equipamento(id: str):
    id = id_valido(id)

    def q():
        serie = sql(f"""
            SELECT date(s.data_hora) dia, round(avg(vibracao_mm_s), 3) vibracao, round(avg(temperatura_c), 2) temperatura,
                   round(coalesce(stddev(torque_nm), 0), 3) torque_desvio, max(p.prob_falha_7d) prob_falha_7d
            FROM {FQ}.fato_sensores_equipamento s
            LEFT JOIN {FQ}.fato_previsao_falha_diaria p ON p.equipamento_id = s.equipamento_id AND p.data_referencia = date(s.data_hora)
            WHERE s.equipamento_id = '{id}' AND s.data_hora >= '2026-10-01' GROUP BY 1 ORDER BY 1""")
        falhas = sql(f"SELECT date(data_hora_falha) dia, causa, duracao_min FROM {FQ}.fato_falhas_equipamento WHERE equipamento_id = '{id}' AND data_hora_falha >= '2026-10-01'")
        os_ = sql(f"SELECT data_abertura, tipo_manutencao, status, descricao FROM {FQ}.fato_ordens_manutencao WHERE equipamento_id = '{id}' ORDER BY data_abertura DESC LIMIT 4")
        [info] = sql(f"""
            SELECT e.*, p.prob_falha_7d, p.nivel_risco, p.principais_fatores, p.acao_recomendada, p.vibracao_normal_mm_s, p.dias_desde_manutencao, p.modelo, p.versao_modelo
            FROM {FQ}.dim_equipamento e LEFT JOIN {FQ}.previsao_falha_equipamento p USING (equipamento_id) WHERE e.equipamento_id = '{id}'""")
        return {"info": info, "serie": serie, "falhas": falhas, "os": os_}
    return cached("eq:" + id, q)


@app.get("/api/linha")
def linha(id: str):
    id = id_valido(id)

    def q():
        paradas = sql(f"""
            SELECT motivo, round(sum(duracao_min) / 60, 1) horas, count(*) ocorrencias FROM {FQ}.fato_paradas
            WHERE linha_id = '{id}' AND tipo_parada = 'Não planejada' AND data > date_sub((SELECT max(data) FROM {FQ}.fato_paradas), 28)
            GROUP BY motivo ORDER BY horas DESC LIMIT 7""")
        defeitos = sql(f"""
            SELECT date_trunc('week', data) semana, defeito, sum(quantidade) quantidade FROM {FQ}.fato_defeitos_qualidade
            WHERE linha_id = '{id}' AND data >= '2026-10-12' GROUP BY ALL ORDER BY 1""")
        return {"paradas": paradas, "defeitos": defeitos}
    return cached("linha:" + id, q)


# ---------------------------------------------------------------- planta ao vivo
@app.get("/api/planta")
def planta_ao_vivo():
    planta.tocar()
    f = planta.foto()
    abertas = {}
    try:
        abertas = cached("os_abertas", ordens.abertas_por_equipamento, ttl=3)
    except Exception:  # noqa: BLE001
        pass
    f["os_abertas"] = {k: {"os_id": v["os_id"], "status": v["status"], "numero_sap": v.get("numero_sap")} for k, v in abertas.items()}
    f["fluxo"] = {"coletor": coletor.estado(), "lakehouse": fluxo_lakehouse(), "pipeline": {k: v for k, v in pipeline_estado.items() if k != "ultimo_disparo"}}
    return f


class Cenario(BaseModel):
    nome: str


@app.post("/api/planta/cenario")
def cenario(c: Cenario):
    if c.nome not in ("quebra", "lote", "reiniciar"):
        raise ValueError("cenário inválido")
    planta.tocar()
    planta.iniciar_cenario(c.nome)
    if c.nome == "reiniciar":
        try:
            ordens.limpar_demo()
        except Exception:  # noqa: BLE001
            pass
        invalidar("os_abertas")
    return {"ok": True}


@app.post("/api/planta/bloquear-lote")
def bloquear_lote():
    return {"ok": planta.bloquear_lote()}


@app.get("/api/planta/serie")
def serie(equipamento: str):
    eq = id_valido(equipamento)
    return cached("serie:" + eq, lambda: sql(f"""
        SELECT window(event_ts, '10 seconds').start t,
               round(avg(CASE WHEN tag = 'vibracao_mm_s' THEN valor END), 3) vibracao,
               round(avg(CASE WHEN tag = 'temperatura_c' THEN valor END), 2) temperatura
        FROM {FQ}.bronze_telemetria_planta
        WHERE equipamento_id = '{eq}' AND tag IN ('vibracao_mm_s', 'temperatura_c') AND event_ts > current_timestamp() - INTERVAL 5 MINUTES
        GROUP BY 1 ORDER BY 1"""), ttl=4)


# ---------------------------------------------------------------- perdas em R$
@app.get("/api/perdas")
def perdas(dias: int = 28, fabrica: str = "todas"):
    dias = max(7, min(int(dias), 120))
    if fabrica not in ("todas", "SOR", "MAN"):
        raise ValueError("fábrica inválida")
    filtro = "" if fabrica == "todas" else f"AND fabrica_id = '{fabrica}'"

    def q():
        janela = f"FROM {FQ}.fato_perdas_oee WHERE data > (SELECT max(data) FROM {FQ}.fato_perdas_oee) - INTERVAL {dias} DAYS {filtro}"
        por_perda = sql(f"SELECT perda, pilar, round(sum(valor_brl)) valor, round(sum(minutos) / 60, 1) horas, round(sum(unidades)) unidades {janela} GROUP BY ALL ORDER BY valor DESC")
        por_linha = sql(f"SELECT linha_id, perda, round(sum(valor_brl)) valor {janela} GROUP BY ALL")
        semanal = sql(f"""SELECT date_trunc('week', data) semana, perda, round(sum(valor_brl)) valor FROM {FQ}.fato_perdas_oee
                          WHERE data >= '2026-08-31' {filtro} GROUP BY ALL ORDER BY 1""")
        causas = sql(f"""
            SELECT p.motivo, p.linha_id, p.equipamento_id, count(*) ocorrencias, round(sum(p.duracao_min) / 60, 1) horas,
                   round(sum(p.duracao_min * l.custo_hora_parada_brl / 60)) valor
            FROM {FQ}.fato_paradas p JOIN {FQ}.dim_linha l USING (linha_id)
            WHERE p.data > (SELECT max(data) FROM {FQ}.fato_paradas) - INTERVAL {dias} DAYS AND p.tipo_parada = 'Não planejada' {filtro.replace('fabrica_id', 'l.fabrica_id')}
            GROUP BY ALL ORDER BY valor DESC LIMIT 8""")
        return {"dias": dias, "por_perda": por_perda, "por_linha": por_linha, "semanal": semanal, "causas": causas,
                "total": sum(p["valor"] for p in por_perda)}
    return cached(f"perdas:{dias}:{fabrica}", q)


# ---------------------------------------------------------------- rastreabilidade
@app.get("/api/rastreabilidade/componentes")
def componentes():
    return cached("componentes", lambda: sql(f"""
        WITH q AS (SELECT lote_componente, sum(unidades_em_estoque) FILTER (WHERE status_qualidade = 'Em quarentena') quarentena
                   FROM {FQ}.fato_lote_produto GROUP BY 1)
        SELECT c.lote_componente, first(c.fornecedor) fornecedor, first(c.componente) componente, min(c.data_inicio_uso) inicio, max(c.data_fim_uso) fim,
               concat_ws(', ', sort_array(collect_set(c.linha_id))) linhas, first(q.quarentena) quarentena
        FROM {FQ}.dim_lote_componente c LEFT JOIN q USING (lote_componente)
        GROUP BY 1 ORDER BY inicio DESC"""))


@app.get("/api/rastreabilidade")
def rastreabilidade(lote: str):
    lote = id_valido(lote)

    def q():
        [resumo] = sql(f"""
            SELECT count(*) lotes_produto, sum(quantidade) unidades, sum(unidades_em_estoque) FILTER (WHERE status_qualidade = 'Em quarentena') quarentena,
                   min(data_producao) primeiro, max(data_producao) ultimo, concat_ws(', ', sort_array(collect_set(sku))) skus,
                   round(sum(quantidade * taxa_defeito) / sum(quantidade), 4) taxa_defeito
            FROM {FQ}.fato_lote_produto WHERE lote_componente = '{lote}'""")
        [exp] = sql(f"""
            SELECT coalesce(sum(e.quantidade), 0) expedidas, count(DISTINCT e.pedido_id) pedidos, count(DISTINCT e.uf_destino) ufs,
                   coalesce(sum(e.quantidade) FILTER (WHERE e.status_entrega = 'Entregue'), 0) entregues,
                   coalesce(sum(e.quantidade) FILTER (WHERE e.status_entrega = 'Em trânsito'), 0) em_transito
            FROM {FQ}.fato_expedicao e JOIN {FQ}.fato_lote_produto l USING (lote_produto) WHERE l.lote_componente = '{lote}'""")
        por_uf = sql(f"""
            SELECT e.uf_destino uf, e.centro_distribuicao cd, sum(e.quantidade) unidades,
                   sum(e.quantidade) FILTER (WHERE e.status_entrega = 'Em trânsito') em_transito
            FROM {FQ}.fato_expedicao e JOIN {FQ}.fato_lote_produto l USING (lote_produto) WHERE l.lote_componente = '{lote}'
            GROUP BY ALL ORDER BY unidades DESC""")
        por_canal = sql(f"""
            SELECT e.canal, sum(e.quantidade) unidades FROM {FQ}.fato_expedicao e JOIN {FQ}.fato_lote_produto l USING (lote_produto)
            WHERE l.lote_componente = '{lote}' GROUP BY ALL ORDER BY unidades DESC""")
        lotes = sql(f"""
            SELECT l.lote_produto, l.data_producao, l.turno, l.linha_id, l.sku, l.quantidade, l.taxa_defeito, l.status_qualidade, l.unidades_em_estoque,
                   coalesce(sum(e.quantidade), 0) expedidas, count(DISTINCT e.pedido_id) pedidos
            FROM {FQ}.fato_lote_produto l LEFT JOIN {FQ}.fato_expedicao e USING (lote_produto)
            WHERE l.lote_componente = '{lote}' GROUP BY ALL ORDER BY l.data_producao, l.turno""")
        defeitos = sql(f"""SELECT defeito, sum(quantidade) quantidade FROM {FQ}.fato_defeitos_qualidade WHERE lote_componente = '{lote}'
                           GROUP BY 1 ORDER BY 2 DESC""")
        [comp] = sql(f"""SELECT first(fornecedor) fornecedor, first(componente) componente, concat_ws(', ', sort_array(collect_set(linha_id))) linhas
                         FROM {FQ}.dim_lote_componente WHERE lote_componente = '{lote}'""")
        return {"lote": lote, "componente": comp, "resumo": resumo, "expedicao": exp, "por_uf": por_uf, "por_canal": por_canal, "lotes": lotes, "defeitos": defeitos}
    return cached("rast:" + lote, q)


@app.get("/api/rastreabilidade/remessas")
def remessas(lote_produto: str):
    lp = id_valido(lote_produto if "-" in lote_produto else "X")
    return cached("rem:" + lp, lambda: sql(f"""
        SELECT remessa_id, pedido_id, data_expedicao, centro_distribuicao, uf_destino, canal, quantidade, status_entrega
        FROM {FQ}.fato_expedicao WHERE lote_produto = '{lp}' ORDER BY data_expedicao"""))


# ---------------------------------------------------------------- energia e água
@app.get("/api/utilidades")
def utilidades():
    def q():
        por_linha = sql(f"""
            SELECT u.linha_id, first(l.categoria) categoria, first(u.fabrica_id) fabrica_id,
                   round(sum(u.energia_kwh)) energia_kwh, round(sum(u.agua_l)) agua_l, sum(u.unidades_boas) unidades_boas,
                   round(sum(u.energia_kwh) / sum(u.unidades_boas) * 1000, 2) kwh_mil, first(m.meta_kwh_mil_un) meta_kwh_mil,
                   round(sum(u.agua_l) / sum(u.unidades_boas) * 1000, 1) l_mil, first(m.meta_l_mil_un) meta_l_mil
            FROM {FQ}.fato_utilidades_turno u JOIN {FQ}.dim_meta_utilidades m USING (linha_id) JOIN {FQ}.dim_linha l USING (linha_id)
            WHERE u.data > (SELECT max(data) FROM {FQ}.fato_utilidades_turno) - INTERVAL 28 DAYS
            GROUP BY u.linha_id ORDER BY u.linha_id""")
        semanal = sql(f"""
            SELECT date_trunc('week', data) semana, linha_id, round(sum(energia_kwh) / sum(unidades_boas) * 1000, 2) kwh_mil,
                   round(sum(agua_l) / sum(unidades_boas) * 1000, 1) l_mil
            FROM {FQ}.fato_utilidades_turno WHERE data >= '2026-08-31' GROUP BY ALL ORDER BY 1""")
        for r in por_linha:
            r["excesso_kwh"] = max(0.0, r["energia_kwh"] - r["meta_kwh_mil"] * r["unidades_boas"] / 1000)
            r["excesso_l"] = max(0.0, r["agua_l"] - r["meta_l_mil"] * r["unidades_boas"] / 1000)
        return {"por_linha": por_linha, "semanal": semanal, "tarifa_kwh": 0.78, "tarifa_m3": 14.5}
    return cached("utilidades", q)


# ---------------------------------------------------------------- e se
def base_whatif(linha: str) -> dict:
    def q():
        [l] = sql(f"""
            WITH h AS (
              SELECT linha_id, sum(tempo_operando_min) operando, sum(tempo_planejado_min) planejado, sum(unidades_produzidas) produzidas, sum(unidades_boas) boas
              FROM {FQ}.fato_producao_turno
              WHERE linha_id = '{linha}' AND data > (SELECT max(data) FROM {FQ}.fato_producao_turno) - INTERVAL 28 DAYS GROUP BY 1),
            s AS (SELECT linha_id, avg(custo_unitario_brl) custo_unitario_brl FROM {FQ}.dim_sku GROUP BY 1),
            o AS (SELECT avg(custo_brl) FILTER (WHERE tipo_manutencao = 'Corretiva') corretiva, avg(custo_brl) FILTER (WHERE tipo_manutencao = 'Preventiva') preventiva
                  FROM {FQ}.fato_ordens_manutencao),
            f AS (SELECT avg(duracao_min) / 60 horas FROM {FQ}.fato_falhas_equipamento)
            SELECT d.linha_id, d.linha_nome, d.capacidade_un_hora, d.custo_hora_parada_brl,
                   h.operando / h.planejado disponibilidade_base, h.produzidas / (d.capacidade_un_hora / 60 * h.operando) performance_base,
                   1 - h.boas / h.produzidas refugo_base, s.custo_unitario_brl, f.horas horas_media_quebra,
                   o.corretiva custo_corretiva_medio, o.preventiva custo_preventiva_medio
            FROM {FQ}.dim_linha d JOIN h USING (linha_id) JOIN s USING (linha_id) CROSS JOIN o CROSS JOIN f""")
        eqs = sql(f"""
            SELECT f.*, e.equipamento_nome, e.tipo, p.prob_falha_7d prob_atual, p.principais_fatores, p.acao_recomendada
            FROM {FQ}.features_equipamento_atual f JOIN {FQ}.dim_equipamento e USING (equipamento_id, linha_id)
            LEFT JOIN {FQ}.previsao_falha_equipamento p USING (equipamento_id, linha_id)
            WHERE f.linha_id = '{linha}'""")
        return {"linha": l, "equipamentos": eqs}
    return cached("whatif:" + linha, q)


@app.get("/api/whatif/base")
def whatif_base(linha: str):
    b = base_whatif(id_valido(linha))
    return {**b, "modelo": modelo.info()}


class WhatIf(BaseModel):
    linha_id: str
    equipamento_id: str
    velocidade: float = 1.0
    acao: str = "manter"


@app.post("/api/whatif")
def whatif(p: WhatIf):
    if p.acao not in ("manter", "preventiva_hoje", "adiar_7d"):
        raise ValueError("ação inválida")
    return modelo.simular(base_whatif(id_valido(p.linha_id)), max(0.7, min(p.velocidade, 1.2)), p.acao, id_valido(p.equipamento_id))


# ---------------------------------------------------------------- ordens de serviço
PECA = {"RSQ": "Rolamento do cabeçote de rosqueamento", "ENC": "Kit de vedação dos bicos de enchimento", "ROT": "Rolo aplicador de rótulo",
        "ENCT": "Correia dentada do magazine", "ENX": "Ventosas de pega", "EXT": "Rosca extrusora", "CRT": "Lâmina de corte", "PRS": "Molde da prensa",
        "EMB": "Resistência de selagem", "FUS": "Resistência do tanque de fusão", "MOL": "Molde de batom"}


def _custos(eq_id: str) -> dict:
    [r] = sql(f"""
        SELECT p.equipamento_id, p.equipamento_nome, p.linha_id, p.prob_falha_7d, p.principais_fatores, p.acao_recomendada, p.vibracao_normal_mm_s,
               p.dias_desde_manutencao, e.tipo, l.custo_hora_parada_brl,
               coalesce(f.custo_preventiva_brl, (SELECT avg(custo_brl) FROM {FQ}.fato_ordens_manutencao WHERE tipo_manutencao = 'Preventiva')) custo_preventiva,
               coalesce(f.custo_corretiva_brl, (SELECT avg(custo_brl) FROM {FQ}.fato_ordens_manutencao WHERE tipo_manutencao = 'Corretiva')) custo_corretiva,
               (SELECT avg(duracao_min) / 60 FROM {FQ}.fato_falhas_equipamento) horas_quebra
        FROM {FQ}.previsao_falha_equipamento p JOIN {FQ}.dim_equipamento e USING (equipamento_id, linha_id) JOIN {FQ}.dim_linha l USING (linha_id)
        LEFT JOIN {FQ}.features_equipamento_atual f USING (equipamento_id)
        WHERE p.equipamento_id = '{eq_id}'""")
    r["evitado"] = max(0.0, r["prob_falha_7d"] * (r["horas_quebra"] * r["custo_hora_parada_brl"] + r["custo_corretiva"])
                       - r["custo_preventiva"] - modelo.HORAS_PREVENTIVA * r["custo_hora_parada_brl"])
    return r


def _vivo(eq_id: str) -> dict:
    for l in planta.foto()["linhas"]:
        for e in l["equipamentos"]:
            if e["equipamento_id"] == eq_id:
                return e
    return {}


@app.get("/api/os")
def listar_os():
    lista = ordens.listar()
    abertas = {o["equipamento_id"] for o in lista if o["status"] in ("Proposta", "Aprovada", "Em execução")}
    sug = cached("sugestoes_base", lambda: sql(f"""
        SELECT equipamento_id, equipamento_nome, linha_id, prob_falha_7d, nivel_risco, principais_fatores, acao_recomendada
        FROM {FQ}.previsao_falha_equipamento WHERE nivel_risco IN ('Alto', 'Médio') ORDER BY prob_falha_7d DESC"""))
    vivos = {e["equipamento_id"]: e for l in planta.foto()["linhas"] for e in l["equipamentos"]}
    sugestoes = []
    for s in sug:
        if s["equipamento_id"] in abertas:
            continue
        v = vivos.get(s["equipamento_id"], {})
        sugestoes.append({**s, "origem": "Modelo de manutenção preditiva", "vib": v.get("vib"), "severidade": v.get("severidade"), "quebrado": v.get("quebrado")})
    for eid, v in vivos.items():
        if v["severidade"] == "critico" and eid not in abertas and eid not in {s["equipamento_id"] for s in sugestoes}:
            sugestoes.append({"equipamento_id": eid, "equipamento_nome": v["equipamento_nome"], "linha_id": next(l["linha_id"] for l in planta.foto()["linhas"] if any(e["equipamento_id"] == eid for e in l["equipamentos"])),
                              "prob_falha_7d": v["prob"], "nivel_risco": "Ao vivo", "principais_fatores": "Vibração acima do limite crítico na telemetria ao vivo",
                              "acao_recomendada": "Inspeção imediata", "origem": "Alarme da telemetria ao vivo", "vib": v["vib"], "severidade": "critico", "quebrado": v["quebrado"]})
    return {"ordens": lista, "sugestoes": sugestoes, "fonte": ordens.fonte, "erro": ordens.erro}


class NovaOS(BaseModel):
    equipamento_id: str


@app.post("/api/os")
def criar_os(n: NovaOS, req: Request):
    eq = id_valido(n.equipamento_id)
    if eq in ordens.abertas_por_equipamento():
        raise ValueError("Já existe uma OS aberta para esse equipamento")
    c = _custos(eq)
    v = _vivo(eq)
    quebrado = bool(v.get("quebrado"))
    ctx = {"equipamento_id": eq, "equipamento_nome": c["equipamento_nome"], "linha_id": c["linha_id"], "prob": c["prob_falha_7d"],
           "fatores": c["principais_fatores"] or "sem fatores relevantes", "vib": v.get("vib") or c["vibracao_normal_mm_s"] or 0,
           "vib_normal": v.get("vib_normal") or c["vibracao_normal_mm_s"] or 1, "dias_manut": c["dias_desde_manutencao"] or 0,
           "custo_hora": c["custo_hora_parada_brl"], "horas_quebra": c["horas_quebra"], "evitado": c["evitado"],
           "acao": c["acao_recomendada"] or "Inspeção e troca preventiva"}
    texto, fonte = ia.justificar(ctx)
    o = ordens.criar({
        "equipamento_id": eq, "linha_id": c["linha_id"], "tipo": "Corretiva" if quebrado else "Preventiva",
        "origem": "Alarme da telemetria ao vivo" if v.get("severidade") == "critico" and c["prob_falha_7d"] < 0.4 else "Modelo de manutenção preditiva",
        "prioridade": "Urgente" if quebrado or c["prob_falha_7d"] >= 0.8 or v.get("severidade") == "critico" else "Alta",
        "acao": ("Substituir peça danificada e liberar a linha" if quebrado else (c["acao_recomendada"] or "Inspeção e troca preventiva")),
        "peca": PECA.get(c["tipo"], "Inspeção geral"), "responsavel": "Manutenção mecânica · turno " + planta.foto()["linhas"][0]["turno"],
        "prob_falha_7d": c["prob_falha_7d"], "custo_estimado_brl": round(c["custo_corretiva"] if quebrado else c["custo_preventiva"]),
        "custo_evitado_brl": 0 if quebrado else round(c["evitado"]), "justificativa": texto, "justificativa_fonte": fonte,
    }, usuario(req))
    invalidar("os_abertas")
    return o


@app.post("/api/os/{os_id}/aprovar")
def aprovar_os(os_id: str, req: Request):
    o = ordens.aprovar(os_id, usuario(req))
    tipo = planta.manutencao(os_id, o["numero_sap"], o["equipamento_id"], float(o.get("custo_evitado_brl") or 0))
    invalidar("os_abertas")
    return {**o, "manutencao": tipo}


class Rejeicao(BaseModel):
    motivo: str = "Rejeitada pelo supervisor"


@app.post("/api/os/{os_id}/rejeitar")
def rejeitar_os(os_id: str, r: Rejeicao, req: Request):
    ordens.rejeitar(os_id, usuario(req), r.motivo)
    invalidar("os_abertas")
    return {"ok": True}


# ---------------------------------------------------------------- Genie
class Pergunta(BaseModel):
    pergunta: str
    conversa: str | None = None


@app.post("/api/genie")
def genie_perguntar(p: Pergunta, req: Request):
    return ia.perguntar(p.pergunta.strip()[:500], p.conversa, token_usuario(req))


@app.get("/api/genie/{conversa}/{mensagem}")
def genie_resposta(conversa: str, mensagem: str, req: Request):
    return ia.resposta(conversa, mensagem, token_usuario(req))


@app.get("/api/saude")
def saude():
    return {"ok": True, "planta": planta.foto()["carregado"], "erro_planta": planta.erro_carga, "modelo": modelo.info(), "ordens": ordens.fonte,
            "erro_ordens": ordens.erro, "coletor": coletor.estado(), "pipeline": {k: v for k, v in pipeline_estado.items() if k != "ultimo_disparo"}}


# ---------------------------------------------------------------- frontend
if STATIC.exists():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")


@app.get("/{caminho:path}")
def spa(caminho: str):
    alvo = (STATIC / caminho).resolve()
    if caminho and alvo.is_file() and STATIC in alvo.parents:
        return FileResponse(alvo)
    if (STATIC / "index.html").exists():
        return FileResponse(STATIC / "index.html")
    raise HTTPException(404, "frontend não compilado")
