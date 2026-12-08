"""Simulador "e se" com o modelo de manutenção preditiva registrado no Unity Catalog (alias champion).

As alavancas mexem nas mesmas seis features com que o modelo foi treinado; quem calcula a probabilidade é o modelo.
O impacto em produção e em R$ é aritmética simples sobre essa probabilidade e os parâmetros da linha.
"""
import os
import threading

import pandas as pd

MODELO = os.environ.get("MODELO_UC") or os.environ["SCHEMA_FQ"] + ".modelo_falha_equipamento"
FEATURES = ["vib_relativa", "vib_tendencia_7d", "temp_delta", "temp_tendencia_7d", "torque_desvio", "dias_desde_manutencao"]
HORAS_7D = 6 * 24
HORAS_PREVENTIVA = 1.0  # feita na próxima janela de limpeza CIP: só 1 h a mais de linha parada
SENSIBILIDADE_VELOCIDADE = {"RSQ": 1.0, "ENC": 0.45, "ROT": 0.35, "ENCT": 0.3, "ENX": 0.25}

_estado = {"modelo": None, "versao": None, "erro": None}


def carregar():
    def _job():
        try:
            import mlflow
            from mlflow import MlflowClient
            mlflow.set_tracking_uri("databricks")
            mlflow.set_registry_uri("databricks-uc")
            _estado["versao"] = MlflowClient().get_model_version_by_alias(MODELO, "champion").version
            _estado["modelo"] = mlflow.sklearn.load_model(f"models:/{MODELO}@champion")
            _estado["erro"] = None
        except Exception as e:  # noqa: BLE001
            _estado["erro"] = str(e)[:400]
    threading.Thread(target=_job, daemon=True, name="modelo").start()


def info() -> dict:
    return {"nome": MODELO.split(".")[-1] + "@champion", "versao": _estado["versao"], "pronto": _estado["modelo"] is not None, "erro": _estado["erro"]}


def _prever(linhas: list[dict]) -> list[float]:
    m = _estado["modelo"]
    if m is None:
        raise RuntimeError("O modelo ainda está carregando do Unity Catalog. Tente de novo em alguns segundos.")
    return [float(p) for p in m.predict_proba(pd.DataFrame(linhas)[FEATURES])[:, 1]]


def _ajustar(f: dict, velocidade: float, acao: str, alvo: bool, torque_normal: float) -> dict:
    x = {k: float(f[k]) for k in FEATURES}
    if alvo and acao == "preventiva_hoje":
        x.update(vib_relativa=1.0, vib_tendencia_7d=0.0, temp_delta=0.0, temp_tendencia_7d=0.0, torque_desvio=torque_normal, dias_desde_manutencao=0.0)
    elif alvo and acao == "adiar_7d":
        x["dias_desde_manutencao"] += 7
        x["vib_relativa"] *= 1.08
        x["vib_tendencia_7d"] += 0.3
    v = (velocidade - 1) * SENSIBILIDADE_VELOCIDADE.get(f.get("tipo"), 0.3)
    x["vib_relativa"] *= 1 + v
    x["temp_delta"] += 6 * v
    x["vib_tendencia_7d"] += 0.5 * v
    return x


def simular(base: dict, velocidade: float, acao: str, equipamento_id: str) -> dict:
    eqs = base["equipamentos"]
    L = base["linha"]

    def cenario(vel: float, ac: str) -> dict:
        xs = [_ajustar(e, vel, ac, e["equipamento_id"] == equipamento_id, e["torque_desvio_normal"] or 0.0) for e in eqs]
        ps = _prever(xs)
        p_linha = 1.0
        for p in ps:
            p_linha *= 1 - p
        p_linha = 1 - p_linha
        alvo = next(e for e in eqs if e["equipamento_id"] == equipamento_id)
        horas_quebra = sum(p * L["horas_media_quebra"] for p in ps)
        horas_prev = HORAS_PREVENTIVA if ac == "preventiva_hoje" else 0.0
        disp = max(0.0, L["disponibilidade_base"] - (horas_quebra + horas_prev) / HORAS_7D)
        refugo = L["refugo_base"] + max(0.0, vel - 1) * 0.05
        unidades = L["capacidade_un_hora"] * HORAS_7D * disp * L["performance_base"] * vel * (1 - refugo)
        custo_parada = (horas_quebra + horas_prev) * L["custo_hora_parada_brl"]
        custo_manut = sum(p * (e["custo_corretiva_brl"] or L["custo_corretiva_medio"]) for p, e in zip(ps, eqs))
        if ac == "preventiva_hoje":
            custo_manut += alvo["custo_preventiva_brl"] or L["custo_preventiva_medio"]
        custo_refugo = L["capacidade_un_hora"] * HORAS_7D * disp * L["performance_base"] * vel * refugo * L["custo_unitario_brl"]
        oee = disp * L["performance_base"] * min(vel, 1.15) * (1 - refugo)
        return {"prob_quebra_linha": round(p_linha, 4), "horas_paradas": round(horas_quebra + horas_prev, 1), "unidades_boas": round(unidades),
                "oee": round(min(oee, 0.99), 4), "custo_parada_brl": round(custo_parada), "custo_manutencao_brl": round(custo_manut),
                "custo_refugo_brl": round(custo_refugo), "custo_total_brl": round(custo_parada + custo_manut + custo_refugo),
                "equipamentos": [{"equipamento_id": e["equipamento_id"], "equipamento_nome": e["equipamento_nome"], "prob": round(p, 4)} for e, p in zip(eqs, ps)]}

    atual = cenario(1.0, "manter")
    novo = cenario(velocidade, acao)
    return {"atual": atual, "cenario": novo, "modelo": info(),
            "delta": {k: round(novo[k] - atual[k], 4) for k in ("prob_quebra_linha", "unidades_boas", "custo_total_brl", "oee", "horas_paradas")}}
