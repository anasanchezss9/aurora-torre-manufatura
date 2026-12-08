"""Simulador dos CLPs das duas fábricas (o "coletor de borda").

A cada 2 s gera vibração, temperatura e estado de cada equipamento e velocidade, refugo, potência e água de cada linha,
e entrega tudo ao Zerobus. Parte do estado real de hoje (features do modelo e lotes em uso), então a rosqueadora
RSQ-PERF05, que o modelo marca com 99% de risco, já começa vibrando acima do limite crítico.

Cenários:
- quebra: a RSQ-PERF05 degrada até quebrar em ~90 s, a menos que a OS seja aprovada antes.
- lote: entra na SOR-PERF-01 o lote de válvulas VLX-2612, do mesmo fornecedor do VLX-2611, e o refugo sobe.
O simulador só roda enquanto alguém está com o app aberto (para em 10 min sem acesso).
"""
import collections
import random
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

TICK = 2.0
OCIOSO_S = 600
BRT = timezone(timedelta(hours=-3))
POT = {"Perfumaria": 55, "Cabelos": 70, "Corpo": 75, "Maquiagem": 90, "Sabonetes": 160, "Óleos": 60}
AGUA = {"Perfumaria": 6, "Cabelos": 14, "Corpo": 12, "Maquiagem": 4, "Sabonetes": 38, "Óleos": 9}
MICRO = ["Microparada - atolamento", "Microparada - vibração anormal", "Troca de bobina de rótulo", "Falta de material"]
EQ_QUEBRA, LINHA_QUEBRA = "RSQ-PERF05", "SOR-PERF-05"
LINHA_LOTE, LOTE_SUSPEITO = "SOR-PERF-01", "VLX-2612"
VIB_QUEBRA = 2.45


def agora_brt() -> datetime:
    return datetime.now(BRT)


def inicio_turno(t: datetime) -> tuple[str, datetime]:
    h = t.hour
    if 6 <= h < 14:
        return "A", t.replace(hour=6, minute=0, second=0, microsecond=0)
    if 14 <= h < 22:
        return "B", t.replace(hour=14, minute=0, second=0, microsecond=0)
    base = t if h >= 22 else t - timedelta(days=1)
    return "C", base.replace(hour=22, minute=0, second=0, microsecond=0)


class Planta:
    def __init__(self, carregar, coletor, ao_concluir_manutencao):
        self._carregar = carregar
        self.coletor = coletor
        self.ao_concluir = ao_concluir_manutencao
        self.linhas: dict[str, dict] = {}
        self.eqs: dict[str, dict] = {}
        self.cenario = {"nome": "normal", "fase": None, "inicio": None, "evitado_brl": 0.0}
        self.eventos: collections.deque = collections.deque(maxlen=40)
        self.ultimo_acesso = time.time()
        self.ticks = 0
        self.erro_carga: str | None = None
        self.lock = threading.RLock()
        threading.Thread(target=self._rodar, daemon=True, name="planta").start()

    # ------------------------------------------------------------------ carga e reinício
    def _montar(self, base: dict):
        turno, ini = inicio_turno(agora_brt())
        minutos = (agora_brt() - ini).total_seconds() / 60
        self.linhas, self.eqs = {}, {}
        for l in base["linhas"]:
            cap_min = l["capacidade_un_hora"] / 60
            self.linhas[l["linha_id"]] = {
                **l, "cap_min": cap_min, "estado": "rodando", "motivo": None, "ate": 0.0, "vel": cap_min * 0.93, "refugo": 0.8,
                "pot": POT[l["categoria"]], "agua": AGUA[l["categoria"]], "lote": l.get("lote_atual"), "lote_original": l.get("lote_atual"),
                "turno": turno, "boas_turno": cap_min * 0.78 * minutos, "refugo_turno": cap_min * 0.008 * minutos,
                "hist": collections.deque([(True, 0.92, 0.991)] * 60, maxlen=450), "manut": None, "parado_desde": None,
            }
        for e in base["equipamentos"]:
            self.eqs[e["equipamento_id"]] = {**e, "vib_rel": e["vib_rel_base"], "temp_delta": e["temp_delta_base"], "quebrado": False,
                                             "vib": e["vib_normal"] * e["vib_rel_base"], "temp": e["temp_normal"] + e["temp_delta_base"], "estado": 1}
        self.cenario = {"nome": "normal", "fase": None, "inicio": None, "evitado_brl": 0.0}

    def _rodar(self):
        base = None
        while base is None:
            try:
                base = self._carregar()
                with self.lock:
                    self._base = base
                    self._montar(base)
                self.erro_carga = None
                self.evento("info", None, "Coletor de borda conectado aos CLPs das duas fábricas")
            except Exception as e:  # noqa: BLE001
                self.erro_carga = str(e)[:300]
                time.sleep(10)
        while True:
            t0 = time.time()
            if t0 - self.ultimo_acesso < OCIOSO_S:
                try:
                    with self.lock:
                        linhas = self._tick(t0)
                    self.coletor.enviar(linhas)
                except Exception as e:  # noqa: BLE001
                    self.erro_carga = f"tick: {e}"[:300]
            time.sleep(max(0.05, TICK - (time.time() - t0)))

    def tocar(self):
        self.ultimo_acesso = time.time()

    def ativo(self) -> bool:
        return time.time() - self.ultimo_acesso < OCIOSO_S

    def evento(self, nivel: str, linha: str | None, texto: str):
        self.eventos.appendleft({"hora": agora_brt().strftime("%H:%M:%S"), "nivel": nivel, "linha": linha, "texto": texto})

    # ------------------------------------------------------------------ física
    def _tick(self, now: float) -> list[dict]:
        self.ticks += 1
        turno, _ = inicio_turno(agora_brt())
        c = self.cenario
        for l in self.linhas.values():
            if l["turno"] != turno:
                l.update(turno=turno, boas_turno=0.0, refugo_turno=0.0)
            eqs = [e for e in self.eqs.values() if e["linha_id"] == l["linha_id"]]
            if l["estado"] in ("microparada", "manutencao") and now >= l["ate"]:
                if l["estado"] == "manutencao":
                    self._concluir_manutencao(l)
                l.update(estado="rodando", motivo=None)
            if l["estado"] == "rodando" and c["nome"] == "normal" and random.random() < 0.0025:
                l.update(estado="microparada", motivo=random.choice(MICRO), ate=now + random.uniform(10, 30))
            if any(e["quebrado"] for e in eqs) and l["estado"] != "manutencao":
                l["estado"] = "parado"
            rodando = l["estado"] == "rodando"
            l["parado_desde"] = None if rodando or l["estado"] == "microparada" else (l["parado_desde"] or now)

            for e in eqs:
                if c["nome"] == "quebra" and e["equipamento_id"] == EQ_QUEBRA and c["fase"] == "degradando" and rodando:
                    e["vib_rel"] += 0.012
                    e["temp_delta"] += 0.07
                    if e["vib_rel"] >= VIB_QUEBRA:
                        self._quebrar(l, e, now)
                        rodando = False
            desgaste = max(max(e["vib_rel"] for e in eqs) - 1, 0)
            if rodando:
                l["vel"] = l["cap_min"] * 0.93 * (1 - 0.06 * min(desgaste, 1)) * random.gauss(1, 0.012)
                refugo = 0.8 + 0.5 * min(desgaste, 1)
                if c["nome"] == "lote" and l["linha_id"] == LINHA_LOTE and l["lote"] == LOTE_SUSPEITO:
                    refugo += min(4.8, (now - c["inicio"]) / 70 * 4.8)
                l["refugo"] = max(0.1, refugo * random.gauss(1, 0.07))
                l["pot"] = POT[l["categoria"]] * random.gauss(1, 0.02) * (1 + 0.3 * min(desgaste, 1))
                l["agua"] = AGUA[l["categoria"]] * random.gauss(1, 0.05)
                un = l["vel"] * TICK / 60
                l["boas_turno"] += un * (1 - l["refugo"] / 100)
                l["refugo_turno"] += un * l["refugo"] / 100
                l["hist"].append((True, l["vel"] / l["cap_min"], 1 - l["refugo"] / 100))
            else:
                l.update(vel=0.0, refugo=0.0, pot=POT[l["categoria"]] * 0.42 * random.gauss(1, 0.02), agua=AGUA[l["categoria"]] * 0.15)
                l["hist"].append((False, 0.0, 1.0))
            if c["nome"] == "lote" and l["linha_id"] == LINHA_LOTE and c["fase"] == "lote_suspeito" and l["refugo"] > 4:
                c["fase"] = "alarme"
                self.evento("critico", l["linha_id"], f"Refugo de {l['refugo']:.1f}% na SOR-PERF-01: vazamento nas válvulas do lote {LOTE_SUSPEITO}".replace(".", ",", 1))
            for e in eqs:
                if rodando and not e["quebrado"]:
                    e["vib"] = e["vib_normal"] * e["vib_rel"] * random.gauss(1, 0.03)
                    e["temp"] = e["temp_normal"] + e["temp_delta"] + random.gauss(0, 0.2)
                    e["estado"] = 1
                else:
                    e["vib"] = e["vib_normal"] * 0.08 * random.gauss(1, 0.1)
                    e["temp"] += (e["temp_normal"] - 5 - e["temp"]) * 0.01
                    e["estado"] = 0
        return self._leituras(now)

    def _quebrar(self, l: dict, e: dict, now: float):
        e["quebrado"] = True
        l.update(estado="parado", motivo="Falha mecânica: rolamento do cabeçote da rosqueadora", parado_desde=now)
        self.cenario["fase"] = "quebrou"
        self.evento("critico", l["linha_id"], f"{e['equipamento_id']} quebrou. Linha parada, custo de R$ {l['custo_hora_parada_brl']:,.0f} por hora".replace(",", "."))

    def _concluir_manutencao(self, l: dict):
        m = l["manut"] or {}
        for eid in m.get("eqs", []):
            e = self.eqs[eid]
            e.update(vib_rel=1.0, temp_delta=0.0, quebrado=False, prob=0.01)
        l["manut"] = None
        self.evento("ok", l["linha_id"], f"Manutenção concluída na {l['linha_id']}. Linha de volta à produção")
        if self.cenario["nome"] == "quebra":
            self.cenario["fase"] = "resolvido"
        if m.get("os_id"):
            threading.Thread(target=self.ao_concluir, args=(m["os_id"],), daemon=True).start()

    def _leituras(self, now: float) -> list[dict]:
        ts = int(now * 1e6)
        cen = self.cenario["nome"]
        out = []

        def r(l, eq, tag, valor, unidade):
            out.append({"event_id": uuid.uuid4().hex, "event_ts": ts, "fabrica_id": l["fabrica_id"], "linha_id": l["linha_id"], "equipamento_id": eq,
                        "tag": tag, "valor": round(valor, 3), "unidade": unidade, "qualidade": "GOOD" if random.random() > 0.002 else "UNCERTAIN",
                        "tipo_evento": "leitura", "lote_componente": l["lote"], "cenario": cen, "coletor_ts": int(time.time() * 1e6)})

        for l in self.linhas.values():
            r(l, None, "velocidade_un_min", l["vel"], "un/min")
            r(l, None, "refugo_pct", l["refugo"], "%")
            r(l, None, "potencia_kw", l["pot"], "kW")
            r(l, None, "agua_l_min", l["agua"], "L/min")
        for e in self.eqs.values():
            l = self.linhas[e["linha_id"]]
            r(l, e["equipamento_id"], "vibracao_mm_s", e["vib"], "mm/s")
            r(l, e["equipamento_id"], "temperatura_c", e["temp"], "°C")
            r(l, e["equipamento_id"], "estado", float(e["estado"]), "")
        return out

    # ------------------------------------------------------------------ ações
    def iniciar_cenario(self, nome: str):
        with self.lock:
            if nome == "reiniciar":
                self._montar(self._base)
                self.evento("info", None, "Demo reiniciada: todas as linhas rodando com o estado de hoje")
                return
            if nome == "quebra":
                e = self.eqs[EQ_QUEBRA]
                l = self.linhas[LINHA_QUEBRA]
                e.update(vib_rel=e["vib_rel_base"], temp_delta=e["temp_delta_base"], quebrado=False, prob=e["prob_base"])
                l.update(estado="rodando", motivo=None, manut=None)
                self.cenario = {"nome": "quebra", "fase": "degradando", "inicio": time.time(), "evitado_brl": 0.0}
                self.evento("alerta", LINHA_QUEBRA, "Vibração da RSQ-PERF05 subindo rápido. O modelo já previa 99% de risco de quebra em 7 dias")
            elif nome == "lote":
                l = self.linhas[LINHA_LOTE]
                l["lote"] = LOTE_SUSPEITO
                self.cenario = {"nome": "lote", "fase": "lote_suspeito", "inicio": time.time(), "evitado_brl": 0.0}
                self.evento("alerta", LINHA_LOTE, f"Entrou na SOR-PERF-01 o lote de válvulas {LOTE_SUSPEITO} (Valvex Componentes)")

    def bloquear_lote(self) -> bool:
        with self.lock:
            l = self.linhas[LINHA_LOTE]
            if l["lote"] != LOTE_SUSPEITO:
                return False
            l["lote"] = l["lote_original"]
            self.cenario["fase"] = "bloqueado"
            self.evento("ok", LINHA_LOTE, f"Lote {LOTE_SUSPEITO} bloqueado pela qualidade. A linha voltou ao lote {l['lote_original']}")
            return True

    def manutencao(self, os_id: str, numero_sap: str, equipamento_id: str, valor_evitado: float) -> str:
        with self.lock:
            e = self.eqs[equipamento_id]
            l = self.linhas[e["linha_id"]]
            corretiva = e["quebrado"]
            dur = 40 if corretiva else 30
            l.update(estado="manutencao", ate=time.time() + dur, manut={"os_id": os_id, "eqs": [equipamento_id]},
                     motivo=f"{'Corretiva' if corretiva else 'Preventiva'} em execução · OS SAP {numero_sap}")
            if self.cenario["nome"] == "quebra" and equipamento_id == EQ_QUEBRA and not corretiva:
                self.cenario.update(fase="evitada", evitado_brl=valor_evitado)
                self.evento("ok", l["linha_id"], f"Quebra evitada na {equipamento_id}: preventiva aprovada antes da falha (R$ {valor_evitado:,.0f} evitados)".replace(",", "."))
            else:
                self.evento("info", l["linha_id"], f"{'Corretiva' if corretiva else 'Preventiva'} iniciada na {equipamento_id} (OS SAP {numero_sap})")
            return "corretiva" if corretiva else "preventiva"

    # ------------------------------------------------------------------ leitura para a tela
    def foto(self) -> dict:
        with self.lock:
            linhas = []
            for l in self.linhas.values():
                h = list(l["hist"])
                rod = [x for x in h if x[0]]
                disp = len(rod) / len(h) if h else 0
                perf = sum(x[1] for x in rod) / len(rod) if rod else 0
                qual = sum(x[2] for x in rod) / len(rod) if rod else 1
                eqs = []
                for e in self.eqs.values():
                    if e["linha_id"] != l["linha_id"]:
                        continue
                    sev = "normal"
                    if e["quebrado"]:
                        sev = "critico"
                    elif e["estado"] == 1:
                        sev = "critico" if e["vib"] >= e["vib_critico"] else "alerta" if e["vib"] >= e["vib_alerta"] else "normal"
                    eqs.append({k: e[k] for k in ("equipamento_id", "equipamento_nome", "tipo", "vib_normal", "vib_alerta", "vib_critico", "temp_normal", "prob")}
                               | {"vib": round(e["vib"], 2), "temp": round(e["temp"], 1), "estado": e["estado"], "quebrado": e["quebrado"], "severidade": sev})
                ordem = {"ENC": 1, "EXT": 1, "FUS": 1, "RSQ": 2, "CRT": 2, "MOL": 2, "ROT": 3, "PRS": 3, "ENCT": 4, "EMB": 4, "ENX": 5}
                eqs.sort(key=lambda x: ordem.get(x["tipo"], 9))
                sev_l = "critico" if any(x["severidade"] == "critico" for x in eqs) or l["estado"] == "parado" or l["refugo"] > 4 else \
                    "alerta" if any(x["severidade"] == "alerta" for x in eqs) or l["refugo"] > 2 or l["estado"] in ("microparada", "manutencao") else "normal"
                linhas.append({
                    "linha_id": l["linha_id"], "linha_nome": l["linha_nome"], "fabrica_id": l["fabrica_id"], "categoria": l["categoria"],
                    "estado": l["estado"], "motivo": l["motivo"], "severidade": sev_l, "lote": l["lote"],
                    "velocidade": round(l["vel"], 1), "velocidade_nominal": round(l["cap_min"], 1), "refugo_pct": round(l["refugo"], 2),
                    "potencia_kw": round(l["pot"], 1), "agua_l_min": round(l["agua"], 1), "custo_hora_parada_brl": l["custo_hora_parada_brl"],
                    "oee": round(disp * perf * qual, 4), "disponibilidade": round(disp, 4), "performance": round(perf, 4), "qualidade": round(qual, 4),
                    "boas_turno": round(l["boas_turno"]), "refugo_turno": round(l["refugo_turno"]), "turno": l["turno"],
                    "parado_ha_s": round(time.time() - l["parado_desde"]) if l["parado_desde"] else 0,
                    "manutencao_restante_s": max(0, round(l["ate"] - time.time())) if l["estado"] == "manutencao" else 0,
                    "equipamentos": eqs,
                })
            c = dict(self.cenario)
            if c["nome"] == "quebra" and c["fase"] == "degradando":
                e = self.eqs[EQ_QUEBRA]
                c["vib_rel"] = round(e["vib_rel"], 2)
                c["segundos_para_quebra"] = max(0, round((VIB_QUEBRA - e["vib_rel"]) / 0.012 * TICK))
            return {"hora": agora_brt().strftime("%H:%M:%S"), "ativo": self.ativo(), "carregado": bool(self.linhas), "erro": self.erro_carga,
                    "cenario": c, "linhas": linhas, "eventos": list(self.eventos)[:14]}
