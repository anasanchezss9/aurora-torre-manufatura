# Databricks notebook source
# MAGIC %md
# MAGIC # Aurora · Manufatura (dados sintéticos para demonstração)
# MAGIC Gera fábricas, linhas, equipamentos, produção por turno (OEE), paradas, defeitos de qualidade,
# MAGIC lotes de componentes, sensores por hora e ordens de manutenção em
# MAGIC `<catalogo>.<schema>` (widgets no topo; padrão `main.manufatura_demo`).
# MAGIC
# MAGIC História plantada: na semana de 10 a 16/11/2026 o OEE da linha SOR-PERF-03 despenca por dois motivos
# MAGIC (lote de válvulas VLX-2611 com vazamento e rosqueadora RSQ-PERF03 com vibração crescente até quebrar em 13/11).
# MAGIC Em 25/11 a rosqueadora RSQ-PERF05 mostra a mesma assinatura e está com a preventiva adiada.

# COMMAND ----------

import numpy as np
import pandas as pd

dbutils.widgets.text("catalogo", "main", "Catálogo")
dbutils.widgets.text("schema", "manufatura_demo", "Schema")
CAT = dbutils.widgets.get("catalogo").strip()
SCH = dbutils.widgets.get("schema").strip()
FQ = f"{CAT}.{SCH}"
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {FQ} COMMENT 'Aurora Cosméticos · Manufatura - dados sintéticos de demonstração: OEE, paradas, qualidade, sensores e manutenção das fábricas de Sorocaba e Manaus.'")

rng = np.random.default_rng(42)
INICIO = pd.Timestamp("2026-08-03")
FIM = pd.Timestamp("2026-11-25")
dias = [d for d in pd.date_range(INICIO, FIM, freq="D") if d.dayofweek != 6]
TURNOS = {"A": 6, "B": 14, "C": 22}

# COMMAND ----------

fabricas = pd.DataFrame([
    ("SOR", "Fábrica Sorocaba", "Sorocaba", "SP", "Perfumaria, cabelos, corpo e maquiagem"),
    ("MAN", "Fábrica Manaus", "Manaus", "AM", "Sabonetes e óleos corporais"),
], columns=["fabrica_id", "fabrica_nome", "cidade", "uf", "especialidade"])

linhas = pd.DataFrame([
    ("SOR-PERF-01", "SOR", "Envase Perfumaria 01", "Perfumaria", 2400, 14000, ["Colônia Cítrica 150ml", "Colônia Floral 150ml"]),
    ("SOR-PERF-03", "SOR", "Envase Perfumaria 03", "Perfumaria", 2200, 16000, ["Perfume Amadeirado 100ml", "Perfume Floral 100ml"]),
    ("SOR-PERF-05", "SOR", "Envase Perfumaria 05", "Perfumaria", 2000, 15000, ["Eau de Parfum Oriental 75ml", "Eau de Parfum Frutal 75ml"]),
    ("SOR-CAB-02", "SOR", "Envase Cabelos 02", "Cabelos", 4200, 9000, ["Shampoo Hidratante 300ml", "Condicionador Hidratante 300ml"]),
    ("SOR-CORP-04", "SOR", "Envase Corpo 04", "Corpo", 3600, 9500, ["Hidratante Corporal Ameixa 400ml", "Hidratante Corporal Macadâmia 400ml"]),
    ("SOR-MAQ-06", "SOR", "Maquiagem 06", "Maquiagem", 3000, 11000, ["Batom Matte Vermelho", "Batom Cremoso Nude"]),
    ("MAN-SAB-01", "MAN", "Saboaria 01", "Sabonetes", 9000, 7000, ["Sabonete Vegetal Aveia", "Sabonete Vegetal Lavanda"]),
    ("MAN-OLEO-02", "MAN", "Envase Óleos 02", "Óleos", 2600, 8500, ["Óleo Corporal Trifásico 200ml", "Óleo Corporal Amêndoas 200ml"]),
], columns=["linha_id", "fabrica_id", "linha_nome", "categoria", "capacidade_un_hora", "custo_hora_parada_brl", "skus"])

TIPOS = {
    "padrao": [("ENC", "Enchedora"), ("RSQ", "Rosqueadora de válvulas e tampas"), ("ROT", "Rotuladora"), ("ENCT", "Encartuchadeira"), ("ENX", "Encaixotadora")],
    "Sabonetes": [("EXT", "Extrusora"), ("CRT", "Cortadora"), ("PRS", "Prensa de estampagem"), ("EMB", "Embrulhadeira"), ("ENX", "Encaixotadora")],
    "Maquiagem": [("FUS", "Fusor de massa"), ("MOL", "Moldadora de batom"), ("ROT", "Rotuladora"), ("ENCT", "Encartuchadeira"), ("ENX", "Encaixotadora")],
}
FABRICANTES = {"ENC": "Krones", "RSQ": "Zalkin", "ROT": "Sidel", "ENCT": "IMA", "ENX": "Bosch", "EXT": "Mazzoni", "CRT": "Mazzoni", "PRS": "Binacchi", "EMB": "ACMA", "FUS": "Weckerle", "MOL": "Weckerle"}

eq_rows = []
for _, l in linhas.iterrows():
    curto = l.linha_id.split("-", 1)[1].replace("-", "")
    for cod, nome in TIPOS.get(l.categoria, TIPOS["padrao"]):
        eq_rows.append((f"{cod}-{curto}", l.linha_id, nome, cod, FABRICANTES[cod],
                        pd.Timestamp("2016-01-01") + pd.Timedelta(days=int(rng.integers(0, 2900)))))
equipamentos = pd.DataFrame(eq_rows, columns=["equipamento_id", "linha_id", "equipamento_nome", "tipo", "fabricante", "data_instalacao"])
EQS = list(equipamentos.equipamento_id)

# COMMAND ----------

# Eventos de falha (corretiva) com sinal precursor nos sensores
falhas = []
CAUSAS = {
    "ENC": ["Vazamento no bico de envase", "Desgaste da bomba dosadora"],
    "RSQ": ["Rolamento do cabeçote de rosqueamento danificado", "Embreagem magnética do cabeçote com desgaste"],
    "ROT": ["Falha no motor de passo do aplicador", "Correia do transportador rompida"],
    "ENCT": ["Desalinhamento do magazine de cartuchos", "Falha na ventosa de transferência"],
    "ENX": ["Falha no cilindro pneumático", "Sensor de presença danificado"],
    "EXT": ["Desgaste da rosca extrusora", "Superaquecimento do redutor"],
    "CRT": ["Lâmina de corte quebrada", "Falha no servo motor"],
    "PRS": ["Matriz de estampagem trincada", "Vazamento hidráulico"],
    "EMB": ["Falha na selagem térmica", "Correia de tração rompida"],
    "FUS": ["Resistência de aquecimento queimada", "Falha no agitador"],
    "MOL": ["Molde com desgaste", "Falha no sistema de resfriamento"],
}
candidatos = [e for e in EQS if e not in ("RSQ-PERF03", "RSQ-PERF05")]
for i in range(26):
    eq = candidatos[int(rng.integers(len(candidatos)))]
    ts = pd.Timestamp("2026-08-18") + pd.Timedelta(hours=int(rng.integers(0, 24 * 80)))
    if ts.dayofweek == 6:
        ts += pd.Timedelta(days=1)
    tipo = eq.split("-")[0]
    falhas.append(dict(equipamento_id=eq, ts=ts, precursor_dias=float(rng.uniform(5, 11)), amp_vib=float(rng.uniform(2.2, 3.8)),
                       amp_temp=float(rng.uniform(4, 10)), duracao_min=int(rng.integers(90, 300)), causa=CAUSAS[tipo][int(rng.integers(2))]))
falhas.append(dict(equipamento_id="ENX-CAB02", ts=pd.Timestamp("2026-11-06 15:20"), precursor_dias=6.0, amp_vib=2.4, amp_temp=5.0, duracao_min=140, causa="Falha no cilindro pneumático"))
falhas.append(dict(equipamento_id="RSQ-PERF03", ts=pd.Timestamp("2026-11-13 08:40"), precursor_dias=10.0, amp_vib=3.9, amp_temp=9.0, duracao_min=820, causa="Rolamento do cabeçote de rosqueamento danificado; linha aguardou peça de reposição"))
falhas = pd.DataFrame(falhas)

# Sinais que não viraram falha (lubrificação corrigida na rotina) para o modelo não ficar trivial
alarmes_falsos = []
for i in range(14):
    eq = candidatos[int(rng.integers(len(candidatos)))]
    ini = pd.Timestamp("2026-08-10") + pd.Timedelta(hours=int(rng.integers(0, 24 * 100)))
    alarmes_falsos.append((eq, ini, float(rng.uniform(2, 4)), float(rng.uniform(0.9, 1.8))))

# Degradação em curso (sem falha ainda): RSQ-PERF05 forte, ENC-OLEO02 leve
em_curso = [
    dict(equipamento_id="RSQ-PERF05", inicio=pd.Timestamp("2026-11-16"), fim_virtual=pd.Timestamp("2026-11-29 10:00"), amp_vib=3.9, amp_temp=9.0),
    dict(equipamento_id="ENC-OLEO02", inicio=pd.Timestamp("2026-11-20"), fim_virtual=pd.Timestamp("2026-12-08"), amp_vib=2.2, amp_temp=4.0),
]

# COMMAND ----------

# Sensores por hora
horas = pd.date_range(INICIO, FIM + pd.Timedelta(hours=23), freq="h")
sens = []
base = {}
for _, e in equipamentos.iterrows():
    b = dict(vib=rng.uniform(1.8, 2.8), temp=rng.uniform(38, 50), cor=rng.uniform(8, 20),
             torque=2.2 if e.tipo == "RSQ" else None, pressao=3.5 if e.tipo == "ENC" else None)
    base[e.equipamento_id] = b
    n = len(horas)
    t_h = (horas - INICIO).total_seconds().values / 3600.0
    vib = b["vib"] + rng.normal(0, 0.15, n) + 0.08 * np.sin(2 * np.pi * t_h / 24)
    temp = b["temp"] + rng.normal(0, 0.8, n) + 1.2 * np.sin(2 * np.pi * (t_h - 8) / 24)
    cor = b["cor"] + rng.normal(0, 0.4, n)
    tq_sd = np.full(n, 0.04)
    for _, f in falhas[falhas.equipamento_id == e.equipamento_id].iterrows():
        ini = f.ts - pd.Timedelta(days=f.precursor_dias)
        m = (horas >= ini) & (horas < f.ts)
        frac = ((horas[m] - ini) / (f.ts - ini)).values.astype(float)
        vib[m] += f.amp_vib * frac ** 1.5
        temp[m] += f.amp_temp * frac ** 1.5
        cor[m] += 2.0 * frac ** 2
        tq_sd[m] += 0.22 * frac ** 1.5
    for eq, ini, d, amp in alarmes_falsos:
        if eq != e.equipamento_id:
            continue
        fim = ini + pd.Timedelta(days=d)
        m = (horas >= ini) & (horas < fim)
        frac = ((horas[m] - ini) / (fim - ini)).values.astype(float)
        vib[m] += amp * np.sin(np.pi * frac)
    for c in em_curso:
        if c["equipamento_id"] != e.equipamento_id:
            continue
        m = horas >= c["inicio"]
        frac = ((horas[m] - c["inicio"]) / (c["fim_virtual"] - c["inicio"])).values.astype(float)
        vib[m] += c["amp_vib"] * frac ** 1.5
        temp[m] += c["amp_temp"] * frac ** 1.5
        cor[m] += 2.0 * frac ** 2
        tq_sd[m] += 0.22 * frac ** 1.5
    torque = b["torque"] + rng.normal(0, 1, n) * tq_sd if b["torque"] else np.full(n, np.nan)
    pressao = b["pressao"] + rng.normal(0, 0.06, n) if b["pressao"] else np.full(n, np.nan)
    sens.append(pd.DataFrame(dict(data_hora=horas, equipamento_id=e.equipamento_id, vibracao_mm_s=vib.round(3),
                                  temperatura_c=temp.round(2), corrente_a=cor.round(2), torque_nm=np.round(torque, 3),
                                  pressao_bar=np.round(pressao, 3))))
sensores = pd.concat(sens, ignore_index=True)

def frac_precursor(eq, ts):
    """0..1: quão avançada está a degradação do equipamento no instante ts."""
    for _, f in falhas[falhas.equipamento_id == eq].iterrows():
        ini = f.ts - pd.Timedelta(days=f.precursor_dias)
        if ini <= ts < f.ts:
            return (ts - ini) / (f.ts - ini)
    for c in em_curso:
        if c["equipamento_id"] == eq and ts >= c["inicio"]:
            return min(1.0, (ts - c["inicio"]) / (c["fim_virtual"] - c["inicio"]))
    return 0.0

# COMMAND ----------

# Lotes de componentes (válvulas spray) das linhas de perfumaria
lotes = [
    ("VLX-2608", "Válvula spray 20mm", "Valvex Componentes", "SOR-PERF-03", "2026-08-03", "2026-09-06"),
    ("APK-2609", "Válvula spray 20mm", "AeroPack do Brasil", "SOR-PERF-03", "2026-09-07", "2026-10-18"),
    ("VLX-2610", "Válvula spray 20mm", "Valvex Componentes", "SOR-PERF-03", "2026-10-19", "2026-11-09"),
    ("VLX-2611", "Válvula spray 20mm", "Valvex Componentes", "SOR-PERF-03", "2026-11-10", "2026-11-16"),
    ("APK-2611", "Válvula spray 20mm", "AeroPack do Brasil", "SOR-PERF-03", "2026-11-17", "2026-11-25"),
    ("APK-2608", "Válvula spray 20mm", "AeroPack do Brasil", "SOR-PERF-01", "2026-08-03", "2026-10-04"),
    ("VLX-2610", "Válvula spray 20mm", "Valvex Componentes", "SOR-PERF-01", "2026-10-05", "2026-11-11"),
    ("VLX-2611", "Válvula spray 20mm", "Valvex Componentes", "SOR-PERF-01", "2026-11-12", "2026-11-14"),
    ("APK-2611", "Válvula spray 20mm", "AeroPack do Brasil", "SOR-PERF-01", "2026-11-15", "2026-11-25"),
    ("APK-2608", "Válvula spray 18mm", "AeroPack do Brasil", "SOR-PERF-05", "2026-08-03", "2026-10-11"),
    ("APK-2610", "Válvula spray 18mm", "AeroPack do Brasil", "SOR-PERF-05", "2026-10-12", "2026-11-25"),
]
lotes = pd.DataFrame(lotes, columns=["lote_componente", "componente", "fornecedor", "linha_id", "data_inicio_uso", "data_fim_uso"])
lotes["data_inicio_uso"] = pd.to_datetime(lotes.data_inicio_uso).dt.date
lotes["data_fim_uso"] = pd.to_datetime(lotes.data_fim_uso).dt.date

def lote_do_dia(linha, dia):
    d = dia.date()
    m = lotes[(lotes.linha_id == linha) & (lotes.data_inicio_uso <= d) & (lotes.data_fim_uso >= d)]
    return None if m.empty else m.iloc[0].lote_componente

# COMMAND ----------

# Produção por turno, paradas e defeitos
prod, paradas, defeitos = [], [], []
pid = 0
carry = {}
falha_turno = {}
for _, f in falhas.iterrows():
    falha_turno.setdefault(f.equipamento_id, []).append(f)

MICRO = ["Falta de material", "Microparada - atolamento", "Ajuste de qualidade", "Troca de bobina de rótulo", "Aguardando liberação da qualidade"]
for dia in dias:
    for _, l in linhas.iterrows():
        eqs_l = list(equipamentos[equipamentos.linha_id == l.linha_id].equipamento_id)
        sku_dia = l.skus[int(dia.dayofyear % 2)]
        lote = lote_do_dia(l.linha_id, dia)
        for turno, h0 in TURNOS.items():
            ini_t = dia + pd.Timedelta(hours=h0)
            fim_t = ini_t + pd.Timedelta(hours=8)
            meio = ini_t + pd.Timedelta(hours=4)
            ps = []
            if carry.get(l.linha_id):
                eq_c, rest, causa_c = carry.pop(l.linha_id)
                ps.append(("Não planejada", "Falha mecânica", eq_c, rest, causa_c + " (continuação)", ini_t))
            if rng.random() < 0.33:
                ps.append(("Planejada", "Setup - troca de SKU", eqs_l[0], int(rng.integers(25, 46)), "Troca de formato e limpeza de linha"))
            if turno == "C" and l.categoria != "Sabonetes":
                ps.append(("Planejada", "Limpeza CIP", eqs_l[0], int(rng.integers(35, 61)), "Limpeza em circuito fechado programada"))
            for _ in range(rng.poisson(1.1)):
                ps.append(("Não planejada", MICRO[int(rng.integers(len(MICRO)))], eqs_l[int(rng.integers(len(eqs_l)))], int(rng.integers(5, 21)), "Parada curta registrada pelo operador"))
            fr_max, eq_deg = 0.0, None
            for eq in eqs_l:
                fr = frac_precursor(eq, meio)
                if fr > fr_max:
                    fr_max, eq_deg = fr, eq
            if fr_max > 0.35:
                for _ in range(rng.poisson(3.0 * fr_max)):
                    motivo = "Microparada - torque fora do padrão" if eq_deg.startswith("RSQ") else "Microparada - vibração anormal"
                    ps.append(("Não planejada", motivo, eq_deg, int(rng.integers(6, 19)), "Operador reiniciou o equipamento após alarme"))
            lote_ruim = lote == "VLX-2611"
            if lote_ruim:
                for _ in range(rng.poisson(1.6 if l.linha_id == "SOR-PERF-03" else 0.8)):
                    ps.append(("Não planejada", "Ajuste de qualidade - vazamento", eqs_l[1], int(rng.integers(10, 26)), f"Inspeção de vazamento em válvulas do lote {lote}"))
            for eq in eqs_l:
                for f in falha_turno.get(eq, []):
                    if ini_t <= f.ts < fim_t:
                        livre = int((fim_t - f.ts).total_seconds() // 60)
                        ps.append(("Não planejada", "Falha mecânica", eq, min(int(f.duracao_min), livre), f.causa, f.ts))
                        if f.duracao_min > livre:
                            carry[l.linha_id] = (eq, int(f.duracao_min) - livre, f.causa)
            total = 0
            for item in ps:
                tipo, motivo, eq, dur, desc = item[:5]
                dur_ok = max(0, min(dur, 480 - total))
                if dur_ok == 0:
                    continue
                pid += 1
                inicio = item[5] if len(item) > 5 else ini_t + pd.Timedelta(minutes=int(rng.integers(0, max(1, 480 - dur_ok))))
                paradas.append((f"PAR-{pid:06d}", inicio, dia.date(), turno, l.linha_id, eq, tipo, motivo, dur_ok, desc))
                total += dur_ok
            operando = 480 - total
            perf = float(np.clip(rng.normal(0.91, 0.02) - 0.12 * fr_max, 0.6, 0.98))
            planejadas = int(l.capacidade_un_hora * 8)
            produzidas = int(l.capacidade_un_hora * operando / 60 * perf)
            taxa = {"Vazamento": 0.0015, "Válvula mal posicionada": 0.0010, "Rótulo desalinhado": 0.0015, "Tampa solta": 0.0008, "Volume abaixo do especificado": 0.0010}
            if l.categoria in ("Sabonetes", "Maquiagem"):
                taxa = {"Peso fora da especificação": 0.0025, "Quebra/trinca": 0.0015, "Embalagem danificada": 0.0020}
            if lote_ruim:
                taxa["Vazamento"] += 0.065 if l.linha_id == "SOR-PERF-03" else 0.028
                taxa["Válvula mal posicionada"] += 0.010
            if eq_deg and eq_deg.startswith("RSQ") and fr_max > 0.3:
                taxa["Válvula mal posicionada"] += 0.025 * fr_max
                taxa["Tampa solta"] += 0.010 * fr_max
            refugo = 0
            for dfe, tx in taxa.items():
                q = int(rng.poisson(max(0.0, tx * rng.uniform(0.7, 1.3)) * produzidas))
                if q > 0:
                    defeitos.append((dia.date(), turno, l.linha_id, sku_dia, lote, dfe, q))
                    refugo += q
            boas = produzidas - refugo
            disp = operando / 480
            perf_r = produzidas / (l.capacidade_un_hora * operando / 60) if operando > 0 else 0.0
            qual = boas / produzidas if produzidas > 0 else 0.0
            prod.append((dia.date(), turno, l.fabrica_id, l.linha_id, sku_dia, 480, total, operando, planejadas, produzidas, refugo, boas,
                         round(disp, 4), round(perf_r, 4), round(qual, 4), round(disp * perf_r * qual, 4)))

producao = pd.DataFrame(prod, columns=["data", "turno", "fabrica_id", "linha_id", "sku", "tempo_planejado_min", "tempo_parado_min", "tempo_operando_min",
                                       "unidades_planejadas", "unidades_produzidas", "unidades_refugadas", "unidades_boas",
                                       "disponibilidade", "performance", "qualidade", "oee"])
paradas = pd.DataFrame(paradas, columns=["parada_id", "data_hora_inicio", "data", "turno", "linha_id", "equipamento_id", "tipo_parada", "motivo", "duracao_min", "descricao"])
defeitos = pd.DataFrame(defeitos, columns=["data", "turno", "linha_id", "sku", "lote_componente", "defeito", "quantidade"])

# COMMAND ----------

# Ordens de manutenção
os_rows = []
n = 0
for _, e in equipamentos.iterrows():
    d = INICIO + pd.Timedelta(days=int(rng.integers(0, 30)))
    while d <= FIM:
        n += 1
        status, desc = "Concluída", "Preventiva mensal: lubrificação, inspeção de rolamentos e reaperto"
        if e.equipamento_id == "RSQ-PERF05" and d > pd.Timestamp("2026-09-30"):
            status, desc = "Adiada", "Preventiva mensal adiada por prioridade de produção do ciclo de Natal"
        os_rows.append((f"OS-{n:05d}", e.equipamento_id, d.date(), "Preventiva", status, desc, float(round(rng.uniform(900, 2600), 2)), float(round(rng.uniform(1.5, 4.0), 1))))
        d += pd.Timedelta(days=30)
for _, f in falhas.iterrows():
    n += 1
    custo = 38400.0 if f.equipamento_id == "RSQ-PERF03" else float(round(rng.uniform(6000, 32000), 2))
    os_rows.append((f"OS-{n:05d}", f.equipamento_id, f.ts.date(), "Corretiva", "Concluída", f.causa, custo, round(f.duracao_min / 60, 1)))
ordens = pd.DataFrame(os_rows, columns=["os_id", "equipamento_id", "data_abertura", "tipo_manutencao", "status", "descricao", "custo_brl", "horas_tecnico"])
ordens = ordens[pd.to_datetime(ordens.data_abertura) <= FIM]

falhas_hist = falhas.rename(columns={"ts": "data_hora_falha"})[["equipamento_id", "data_hora_falha", "causa", "duracao_min"]]

# COMMAND ----------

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

salvar(fabricas, "dim_fabrica", "Fábricas da Aurora Cosméticos (dados sintéticos).",
       {"fabrica_id": "Código da fábrica (SOR, MAN)", "fabrica_nome": "Nome da fábrica", "especialidade": "Categorias produzidas"})
salvar(linhas.drop(columns=["skus"]), "dim_linha", "Linhas de produção por fábrica, com capacidade nominal e custo estimado da hora parada.",
       {"linha_id": "Código da linha, ex.: SOR-PERF-03", "capacidade_un_hora": "Capacidade nominal em unidades por hora",
        "custo_hora_parada_brl": "Custo estimado de uma hora de linha parada, em R$ (margem perdida + mão de obra)"})
salvar(equipamentos, "dim_equipamento", "Equipamentos de cada linha (enchedora, rosqueadora, rotuladora etc.).",
       {"equipamento_id": "Código do equipamento, ex.: RSQ-PERF03 = rosqueadora da linha SOR-PERF-03", "tipo": "Sigla do tipo de equipamento"})
salvar(producao, "fato_producao_turno", "Produção por linha, dia e turno com os componentes do OEE. OEE = disponibilidade x performance x qualidade. Para agregar OEE use somas: (sum(tempo_operando_min)/sum(tempo_planejado_min)) x (sum(unidades_produzidas)/capacidade teórica) x (sum(unidades_boas)/sum(unidades_produzidas)), ou a média ponderada por tempo_planejado_min.",
       {"turno": "A (06h-14h), B (14h-22h), C (22h-06h)", "tempo_parado_min": "Minutos parados no turno (planejado + não planejado)",
        "disponibilidade": "tempo_operando_min / tempo_planejado_min", "performance": "unidades_produzidas / (capacidade x tempo operando)",
        "qualidade": "unidades_boas / unidades_produzidas", "oee": "Overall Equipment Effectiveness do turno (0 a 1)"})
salvar(paradas, "fato_paradas", "Cada parada de linha com motivo, equipamento e duração.",
       {"tipo_parada": "Planejada ou Não planejada", "motivo": "Motivo da parada", "duracao_min": "Duração em minutos", "descricao": "Detalhe registrado pelo operador ou pela manutenção"})
salvar(defeitos, "fato_defeitos_qualidade", "Defeitos de qualidade por linha, turno, tipo de defeito e lote de componente (válvula spray).",
       {"lote_componente": "Lote de válvula spray em uso na linha (só perfumaria); ver dim_lote_componente", "defeito": "Tipo de defeito", "quantidade": "Unidades refugadas"})
salvar(lotes, "dim_lote_componente", "Lotes de componentes (válvulas spray) usados em cada linha, com fornecedor e período de uso.",
       {"fornecedor": "Fornecedor do componente", "data_inicio_uso": "Primeiro dia de uso na linha", "data_fim_uso": "Último dia de uso na linha"})
salvar(sensores, "fato_sensores_equipamento", "Leituras horárias de sensores IoT por equipamento.",
       {"vibracao_mm_s": "Vibração RMS em mm/s (normal entre 1,8 e 3,0)", "temperatura_c": "Temperatura do mancal em °C",
        "corrente_a": "Corrente do motor em A", "torque_nm": "Torque de aperto (só rosqueadoras), alvo 2,2 Nm", "pressao_bar": "Pressão de envase (só enchedoras)"})
salvar(ordens, "fato_ordens_manutencao", "Ordens de manutenção preventiva e corretiva por equipamento.",
       {"tipo_manutencao": "Preventiva ou Corretiva", "status": "Concluída, Adiada ou Aberta", "custo_brl": "Custo da ordem em R$"})
salvar(falhas_hist, "fato_falhas_equipamento", "Histórico de falhas mecânicas (quebras) usado para treinar o modelo de manutenção preditiva.",
       {"data_hora_falha": "Momento da quebra", "causa": "Causa raiz registrada pela manutenção", "duracao_min": "Tempo de reparo em minutos"})

print(producao.shape, paradas.shape, defeitos.shape, sensores.shape, ordens.shape)

# COMMAND ----------

display(spark.sql(f"""
SELECT linha_id, date_trunc('week', data) semana, round(sum(oee*tempo_planejado_min)/sum(tempo_planejado_min),3) oee
FROM {FQ}.fato_producao_turno WHERE linha_id IN ('SOR-PERF-03','SOR-PERF-05') AND data >= '2026-10-19'
GROUP BY ALL ORDER BY 1,2"""))
