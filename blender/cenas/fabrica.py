"""Galpão da fábrica com N linhas: produção, manipulação, utilidades, logística e entorno.

Uso: Blender -b --factory-startup -P blender/cenas/fabrica.py -- --saida frontend/public/planta3d --linhas 6 [--poster 1]
Gera fabrica_<N>.glb e fabrica_<N>.3d.json (posição de cada linha no Three.js, zonas e câmera inicial).
As máquinas não estão aqui: o app as coloca por cima, a partir de maq_<TIPO>.glb, nas posições POS_MAQ de cada linha.
"""
import math
import os
import random
import sys

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import base3d as b  # noqa: E402
import fabrica3d as f  # noqa: E402

COMPRIMENTO = 30
POS_MAQ = [-11, -5.5, 0, 5.5, 11]
ESPACO = 7.5
ALT = 8.0  # pé-direito do galpão
X0, X1 = -19.0, 19.0  # nave de produção
XM = -33.0  # início da manipulação
XL = 44.0  # fim da logística (docas)


def args_extra():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    n = int(argv[argv.index("--linhas") + 1]) if "--linhas" in argv else 6
    return n


def linha_y(i, n):
    return -((i - (n - 1) / 2) * ESPACO)  # Three.js z → Blender -y


# ------------------------------------------------------------------------------------------------ produção
def esteira(y, mm):
    x0, x1 = -COMPRIMENTO / 2, COMPRIMENTO / 2
    b.caixa("esteira_corrente", (0, y, f.ESTEIRA_Z - 0.04), (COMPRIMENTO, 0.82, 0.06), mm["pintura_grafite"])
    for s in (-0.46, 0.46):
        b.caixa("esteira_lateral", (0, y + s, f.ESTEIRA_Z - 0.1), (COMPRIMENTO, 0.04, 0.18), mm["inox"])
        b.caixa("esteira_guia", (0, y + s * 0.62, f.ESTEIRA_Z + 0.2), (COMPRIMENTO, 0.02, 0.02), mm["inox_escovado"])
    for k in range(int(COMPRIMENTO / 1.5) + 1):
        x = x0 + k * 1.5
        for s in (-0.38, 0.38):
            b.cilindro("esteira_pe", (x, y + s, (f.ESTEIRA_Z - 0.2) / 2), 0.035, f.ESTEIRA_Z - 0.2, mm["inox_escovado"], verts=10)
            b.cilindro("esteira_sapata", (x, y + s, 0.02), 0.06, 0.04, mm["borracha"], verts=10)
        b.caixa("esteira_trav", (x, y, 0.35), (0.04, 0.76, 0.04), mm["inox_escovado"])
        for s in (-0.3, 0.3):
            b.caixa("guia_suporte", (x, y + s, f.ESTEIRA_Z + 0.12), (0.03, 0.03, 0.16), mm["inox_escovado"])
    for x in (x0 - 0.3, x1 + 0.3):
        b.cilindro("esteira_tambor", (x, y, f.ESTEIRA_Z - 0.06), 0.1, 0.84, mm["inox"], rot=(math.pi / 2, 0, 0))
    b.cilindro("esteira_motor", (x1 + 0.4, y - 0.65, f.ESTEIRA_Z - 0.25), 0.16, 0.4, mm["pintura_azul"], rot=(math.pi / 2, 0, 0))
    # painel elétrico, eletrocalha e luminárias da linha
    f.painel("painel_eletrico", (x0 - 2.2, y + 1.6, 1.1), (1.2, 0.5, 2.2), mm["parede"], bevel=0.02)
    b.caixa("painel_led", (x0 - 2.2, y + 1.34, 1.9), (0.5, 0.02, 0.12), mm["tela"])
    b.caixa("eletrocalha", (0, y + 1.6, 4.4), (COMPRIMENTO + 4, 0.4, 0.08), mm["amarelo"])
    for k in range(7):
        x = -15 + k * 5
        b.cilindro("tirante", (x, y + 1.6, 6.2), 0.015, 3.6, mm["aco_escuro"], verts=6)
        b.caixa("luminaria_corpo", (x, y, 6.0), (1.4, 0.35, 0.08), mm["aco_escuro"])
        b.caixa("luminaria_luz", (x, y, 5.95), (1.3, 0.28, 0.02), mm["luminaria"])
        b.cilindro("luminaria_cabo", (x, y, 7.0), 0.01, 2.0, mm["aco_escuro"], verts=6)
    # tubulação de produto descendo até a envasadora (x = -11) e ar comprimido ao longo da linha
    f.tubo("produto", [(X0 - 1, y + 1.0, 5.2), (-11, y + 1.0, 5.2), (-11, y + 1.0, 4.6)], 0.06, mm["inox"])
    f.tubo("ar_linha", [(X0, y + 1.9, 3.2), (X1 - 2, y + 1.9, 3.2)], 0.035, mm["tubo_ar"])
    for x in POS_MAQ:
        f.tubo("ar_desce", [(x + 1.2, y + 1.9, 3.2), (x + 1.2, y + 1.9, 1.3)], 0.02, mm["tubo_ar"])


def piso_producao(n, mm):
    meio = n * ESPACO / 2 + 1.5
    b.caixa("piso_producao", ((X0 + X1) / 2, 0, -0.05), (X1 - X0 + 2, 2 * meio + 2, 0.1), mm["piso"])
    for i in range(n + 1):
        y = linha_y(i - 0.5, n)
        b.caixa("faixa_corredor", (0, y + 0.9, 0.003), (COMPRIMENTO + 6, 0.1, 0.01), mm["faixa"])
        b.caixa("faixa_corredor", (0, y - 0.9, 0.003), (COMPRIMENTO + 6, 0.1, 0.01), mm["faixa"])
        for k in range(6):
            b.caixa("faixa_pedestre", (X0 + 1.5, y - 0.6 + k * 0.25, 0.004), (1.6, 0.12, 0.01), mm["faixa_branca"])
    return meio


def paletizacao(n, mm):
    """Uma célula robótica de paletização para cada duas linhas, com envolvedora de filme."""
    for k in range(0, n, 2):
        y = (linha_y(k, n) + linha_y(min(k + 1, n - 1), n)) / 2
        cx = 17.5
        f.corrimao(f"cerca{k}", [(cx - 1.5, y - 3.2, 0), (cx + 3.5, y - 3.2, 0), (cx + 3.5, y + 3.2, 0), (cx - 1.5, y + 3.2, 0)], mm, altura=1.4)
        b.cilindro(f"robo_base{k}", (cx + 1.5, y, 0.35), 0.45, 0.7, mm["laranja"], verts=32)
        g = f.girador(f"robo_gira{k}", (cx + 1.5, y, 0.7))
        b.oscilar(g, "rotation_euler", 2, 1.2, freq=4)
        pecas = [
            b.cilindro("robo_ombro", (cx + 1.5, y, 0.95), 0.38, 0.5, mm["laranja"], verts=32),
            b.caixa("robo_braco1", (cx + 1.5, y, 1.9), (0.35, 0.35, 1.8), mm["laranja"], bevel=0.05),
            b.caixa("robo_braco2", (cx + 2.4, y, 2.75), (1.8, 0.28, 0.28), mm["laranja"], bevel=0.05),
            b.cilindro("robo_punho", (cx + 3.3, y, 2.45), 0.12, 0.5, mm["pintura_grafite"], verts=16),
            b.caixa("robo_garra", (cx + 3.3, y, 2.12), (0.6, 0.5, 0.12), mm["pintura_grafite"]),
        ]
        f.parentar(g, *pecas)
        f.palete(f"pal_robo{k}a", (cx + 2.2, y + 1.9, 0), mm, camadas=2)
        f.palete(f"pal_robo{k}b", (cx + 2.2, y - 1.9, 0), mm, camadas=1)
        # envolvedora
        b.cilindro(f"envolv_mesa{k}", (cx + 5.5, y, 0.1), 1.0, 0.2, mm["pintura_grafite"], verts=40)
        b.caixa(f"envolv_torre{k}", (cx + 6.7, y, 1.5), (0.3, 0.3, 3.0), mm["verde_maq"])
        gm = f.girador(f"gira_envolvedora{k}", (cx + 5.5, y, 0.2))
        b.girar(gm, eixo=2, voltas=8)
        f.parentar(gm, *objs_palete(f"pal_env{k}", (cx + 5.5, y, 0.2), mm))


def objs_palete(nome, loc, mm):
    antes = set(bpy.context.scene.objects)
    f.palete(nome, loc, mm, camadas=3)
    return [o for o in bpy.context.scene.objects if o not in antes]


# ------------------------------------------------------------------------------------------------ prédio
def predio(meio, mm):
    ys = (-meio - 1, meio + 1)
    xs = [XM + i * 7.5 for i in range(int((XL - XM) / 7.5) + 1)]
    for x in xs:
        for y in ys:
            f.pilar_i("pilar", (x, y, 0), ALT, mm)
        f.trelica_telhado("tesoura", x, ys[0], ys[1], ALT, mm)
    for y in ys:
        f.viga("viga_borda", (XM, y, ALT), (xs[-1], y, ALT), mm)
    for k in range(9):  # terças
        y = ys[0] + (ys[1] - ys[0]) * (k + 0.5) / 9
        zz = ALT + 2.2 * math.sin(math.pi * (k + 0.5) / 9)
        b.caixa("terca", ((XM + xs[-1]) / 2, y, zz + 0.1), (xs[-1] - XM, 0.08, 0.15), mm["estrutura"])
    # telhado aberto: só a faixa de claraboia sobre o fundo, para ver as linhas de cima
    k = 7
    y = ys[0] + (ys[1] - ys[0]) * (k + 0.5) / 9
    zz = ALT + 2.2 * math.sin(math.pi * (k + 0.5) / 9)
    b.caixa("claraboia", ((XM + xs[-1]) / 2, y, zz + 0.2), (xs[-1] - XM, (ys[1] - ys[0]) / 9, 0.04), mm["vidro"])
    # parede do fundo com janelas, laterais baixas e mureta na frente
    yf = ys[1]
    b.caixa("parede_fundo", ((XM + xs[-1]) / 2, yf + 0.1, ALT / 2), (xs[-1] - XM, 0.15, ALT), mm["parede"])
    b.caixa("janelas_fundo", ((XM + xs[-1]) / 2, yf - 0.0, ALT * 0.78), (xs[-1] - XM - 2, 0.05, 1.0), mm["vidro"])
    for x in (XM, xs[-1]):
        b.caixa("parede_lado", (x, 0, 1.8), (0.15, ys[1] - ys[0], 3.6), mm["parede"])
    b.caixa("mureta_frente", ((XM + xs[-1]) / 2, ys[0] - 0.1, 0.5), (xs[-1] - XM, 0.15, 1.0), mm["parede"])
    # divisórias de vidro entre manipulação e produção (sala limpa)
    b.caixa("divisoria", (X0 - 1.2, 0, 1.6), (0.08, 2 * meio, 3.2), mm["vidro"])
    for y in (-meio * 0.5, meio * 0.5):
        b.caixa("divisoria_moldura", (X0 - 1.2, y, 1.6), (0.12, 0.12, 3.2), mm["inox_escovado"])
    # sinalização de rota de fuga e hidrantes
    for x in (-30, 0, 30):
        b.caixa("hidrante", (x, yf - 0.25, 1.0), (0.5, 0.25, 0.8), mm["tubo_incendio"])
    f.tubo("sprinkler", [(XM, yf - 1, ALT - 0.4), (xs[-1], yf - 1, ALT - 0.4)], 0.07, mm["tubo_incendio"])
    return ys, xs


# ------------------------------------------------------------------------------------------------ manipulação
def manipulacao(meio, mm, n):
    x0, x1 = XM + 1, X0 - 2
    b.caixa("piso_manip", ((x0 + x1) / 2, 0, -0.04), (x1 - x0 + 1, 2 * meio + 1, 0.1), mm["faixa_branca"])
    zm = 3.4
    b.caixa("mezanino", ((x0 + x1) / 2 + 1, 0, zm), (x1 - x0 - 2, 2 * meio - 4, 0.12), mm["aco_escuro"])
    for x in (x0 + 1.5, (x0 + x1) / 2, x1 - 1.5):
        for y in (-meio + 2.5, 0, meio - 2.5):
            b.cilindro("mez_pilar", (x, y, zm / 2), 0.1, zm, mm["amarelo"], verts=12)
    f.corrimao("mez_corr", [(x1 - 0.5, -meio + 2, zm), (x1 - 0.5, meio - 2, zm)], mm)
    f.escada("mez_escada", (x1 - 1.0, -meio + 1.0, 0), zm, mm, direcao=(0, 1))
    nreat = max(3, n)
    for k in range(nreat):
        y = -meio + 4 + k * (2 * meio - 8) / max(nreat - 1, 1)
        x = (x0 + x1) / 2 + 1.5
        # reator encamisado com agitador, sobre o mezanino
        b.cilindro("reator", (x, y, zm + 1.6), 1.15, 2.4, mm["inox"])
        b.esfera("reator_tampo", (x, y, zm + 2.8), 1.15, mm["inox"], escala=(1, 1, 0.35))
        b.esfera("reator_fundo", (x, y, zm + 0.4), 1.15, mm["inox"], escala=(1, 1, 0.45))
        b.toro("reator_camisa", (x, y, zm + 1.0), 1.18, 0.06, mm["inox_escovado"])
        b.toro("reator_camisa", (x, y, zm + 2.2), 1.18, 0.06, mm["inox_escovado"])
        b.cilindro("reator_motor", (x, y, zm + 3.55), 0.3, 0.7, mm["pintura_azul"], verts=24)
        b.caixa("reator_redutor", (x, y, zm + 3.1), (0.5, 0.5, 0.3), mm["pintura_azul"])
        g = f.girador(f"gira_agitador_reator{k}", (x, y, zm + 3.2))
        b.girar(g, eixo=2, voltas=10)
        f.parentar(g, b.cilindro("reator_eixo_visivel", (x, y, zm + 3.25), 0.08, 0.15, mm["amarelo"], verts=12),
                   b.caixa("reator_ventoinha", (x, y, zm + 3.95), (0.5, 0.08, 0.03), mm["amarelo"]))
        for a in range(3):
            ang = math.tau * a / 3
            b.cilindro("reator_bocal", (x + math.cos(ang) * 0.6, y + math.sin(ang) * 0.6, zm + 3.0), 0.08, 0.25, mm["inox"], verts=12)
        f.tubo("reator_saida", [(x, y, zm - 0.3), (x, y, 1.2), (x1 - 0.5, y, 1.2), (x1 - 0.5, y, 5.2), (X0 - 1, y, 5.2)], 0.06, mm["inox"])
        b.caixa("reator_visor", (x - 1.16, y, zm + 1.6), (0.02, 0.3, 0.5), mm["vidro"])
        f.hmi(f"reator_hmi{k}", (x - 1.6, y + 0.8, zm + 0.9), mm, rot_z=math.pi / 2)
    # tanques de matéria-prima no térreo e cabine de pesagem
    for k in range(4):
        y = -meio + 3 + k * 3
        b.cilindro("tanque_mp", (x0 + 1.8, y, 1.5), 0.9, 3.0, mm["inox_escovado"])
        b.cone("tanque_mp_fundo", (x0 + 1.8, y, -0.1 + 0.4), 0.9, 0.2, 0.6, mm["inox_escovado"])
    for k in range(3):
        y = meio - 4 - k * 3
        b.caixa("ibc_gaiola", (x0 + 1.8, y, 0.65), (1.1, 1.1, 1.1), mm["inox_escovado"])
        b.caixa("ibc_tanque", (x0 + 1.8, y, 0.65), (1.0, 1.0, 1.0), mm["faixa_branca"])
        f.palete(f"ibc_pal{k}", (x0 + 1.8, y, 0), mm, carga=False)
    b.caixa("cabine_pesagem", (x0 + 5, meio - 3, 1.4), (3, 3, 2.8), mm["vidro"])
    b.caixa("balanca", (x0 + 5, meio - 3, 0.5), (1.0, 1.0, 1.0), mm["inox"])


# ------------------------------------------------------------------------------------------------ utilidades
def utilidades(meio, mm):
    y0 = meio + 4
    b.caixa("piso_util", (-12, y0 + 7, -0.04), (44, 15, 0.1), mm["concreto"])
    # caldeira horizontal com chaminé
    b.vaso_horizontal("caldeira", (-28, y0 + 5, 1.8), 6, 1.4, mm["tubo_vapor"])
    b.cilindro("chamine", (-31, y0 + 5, 6), 0.4, 9, mm["aco_escuro"], verts=24)
    b.cilindro("queimador", (-24.6, y0 + 5, 1.8), 0.7, 1.0, mm["laranja"], rot=(0, math.pi / 2, 0))
    f.tubo("vapor", [(-28, y0 + 5, 3.3), (-28, y0 + 5, 7.0), (-28, meio + 1.2, 7.0), (XM + 6, meio + 1.2, 7.0)], 0.12, mm["tubo_vapor"])
    # chillers com ventiladores no topo
    for k in range(2):
        x = -18 + k * 6
        f.painel(f"chiller{k}", (x, y0 + 5, 1.2), (5, 2.2, 2.4), mm["parede"], bevel=0.05)
        for j in range(3):
            g = f.girador(f"gira_chiller{k}{j}", (x - 1.6 + j * 1.6, y0 + 5, 2.45))
            b.girar(g, eixo=2, voltas=12 + j)
            f.parentar(g, *[b.caixa("pa_chiller", (x - 1.6 + j * 1.6, y0 + 5, 2.48), (1.2, 0.18, 0.02), mm["aco_escuro"]) for _ in range(1)],
                       b.caixa("pa_chiller", (x - 1.6 + j * 1.6, y0 + 5, 2.48), (0.18, 1.2, 0.02), mm["aco_escuro"]))
            b.toro("grade_chiller", (x - 1.6 + j * 1.6, y0 + 5, 2.5), 0.65, 0.03, mm["aco_escuro"])
    f.tubo("agua_gelada", [(-18, y0 + 3.8, 1.0), (-18, meio + 1.2, 1.0), (-18, meio + 1.2, 6.5), (X0, meio + 1.2, 6.5)], 0.12, mm["tubo_agua"])
    # compressores de ar e secador
    for k in range(3):
        f.painel(f"compressor{k}", (-6 + k * 2.4, y0 + 4.5, 0.9), (2, 1.4, 1.8), mm["verde_maq"], bevel=0.05)
    b.vaso_horizontal("pulmao_ar", (-0.5, y0 + 8.5, 1.3), 3, 0.7, mm["tubo_ar"])
    # torre de resfriamento
    b.caixa("torre_resfr", (4, y0 + 6, 2.2), (4.5, 4.5, 4.4), mm["azul_rack"])
    b.cilindro("torre_boca", (4, y0 + 6, 4.6), 1.6, 0.6, mm["azul_rack"], verts=40)
    g = f.girador("gira_torre_resfr", (4, y0 + 6, 4.75))
    b.girar(g, eixo=2, voltas=10)
    f.parentar(g, *[b.caixa("pa_torre", (4, y0 + 6, 4.8), (2.8, 0.25, 0.03), mm["aco_escuro"]), b.caixa("pa_torre", (4, y0 + 6, 4.8), (0.25, 2.8, 0.03), mm["aco_escuro"])])
    # tanques de água e transformador
    for k in range(2):
        b.tanque(f"tanque_agua{k}", (11 + k * 4.5, y0 + 6, 0), 1.8, 5.5, mm["inox_escovado"])
    f.escada("escada_tanque", (11 - 2.1, y0 + 6, 0), 5.5, mm, direcao=(0, 1))
    f.painel("transformador", (-35, y0 + 10, 1.2), (2.5, 2, 2.4), mm["pintura_grafite"])
    for k in range(3):
        b.cilindro("isolador", (-35.8 + k * 0.8, y0 + 10, 2.7), 0.1, 0.6, mm["laranja"], verts=12)
    f.corrimao("cerca_trafo", [(-37, y0 + 8.3, 0), (-33, y0 + 8.3, 0), (-33, y0 + 11.7, 0)], mm, altura=2.0)


# ------------------------------------------------------------------------------------------------ logística
def logistica(meio, mm, xs):
    # parede baixa separando a produção do armazém, com duas passagens
    for y0, y1 in ((-meio, -meio * 0.35), (-meio * 0.15, meio * 0.15), (meio * 0.35, meio)):
        b.caixa("parede_armazem", (21.2, (y0 + y1) / 2, 1.5), (0.15, y1 - y0, 3.0), mm["parede"])
    # estantes perpendiculares às linhas, em fileiras duplas com corredor
    comp = 2 * meio - 6
    for k, x in enumerate((25.5, 26.7, 31.0, 32.2, 36.5, 37.7)):
        f.porta_palete(f"rack{k}", -comp / 2, x, comp, 3, mm, carga=0.6, semente=k, eixo="y")
    xd = xs[-1]
    for k, y in enumerate((-meio + 6, -meio + 16, meio - 16, meio - 6)):
        if abs(y) > meio:
            continue
        b.caixa("doca_porta", (xd, y, 2.0), (0.2, 3.2, 4.0), mm["pintura_grafite"])
        b.caixa("doca_abrigo", (xd + 0.6, y, 2.4), (1.2, 3.8, 4.4), mm["borracha"])
        b.caixa("doca_nivelador", (xd - 1.2, y, 0.05), (2.4, 2.4, 0.1), mm["amarelo"])
        b.caixa("doca_luz", (xd - 0.15, y + 1.9, 3.2), (0.1, 0.2, 0.2), mm["luminaria"])
        if k % 2 == 0:
            f.caminhao(f"caminhao{k}", (xd + 6.0, y, 0.2), mm, rot=math.pi)
    # empilhadeira e AGV andando em circuito
    for nome, cria, pontos, voltas in (
        ("empilhadeira", lambda: f.empilhadeira("empilhadeira", (0, 0, 0), mm), [(21.5, -meio + 2.5), (38, -meio + 2.5), (38, meio - 2.5), (21.5, meio - 2.5)], 1),
        ("agv", lambda: f.agv("agv", (0, 0, 0), mm), [(15.5, -meio + 1.5), (21, -meio + 1.5), (21, meio - 1.5), (15.5, meio - 1.5)], 2),
    ):
        raiz = cria()
        circuito(nome, raiz, pontos, voltas)
        for (xa, ya), (xb, yb) in zip(pontos, pontos[1:] + pontos[:1]):
            b.caixa(f"{nome}_faixa", ((xa + xb) / 2, (ya + yb) / 2, 0.004), (abs(xb - xa) + 0.12, abs(yb - ya) + 0.12, 0.01), mm["faixa"] if nome == "empilhadeira" else mm["luz_azul"])


def circuito(nome, raiz, pontos, voltas):
    """Anda pelo retângulo em velocidade constante, virando nas quinas (curva poli + Follow Path)."""
    cd = bpy.data.curves.new(nome + "_rota", "CURVE")
    cd.dimensions = "3D"
    sp = cd.splines.new("POLY")
    pts = pontos + [pontos[0]]
    sp.points.add(len(pts) - 1)
    for p, (x, y) in zip(sp.points, pts):
        p.co = (x, y, 0, 1)
    rota = bpy.data.objects.new(nome + "_rota", cd)
    bpy.context.collection.objects.link(rota)
    cd.use_path = True
    c = raiz.constraints.new("FOLLOW_PATH")
    c.target = rota
    c.use_curve_follow = True
    c.use_fixed_location = True
    c.forward_axis = "FORWARD_X"
    periodo = b.LOOP / voltas
    c.offset_factor = 0.0
    c.keyframe_insert("offset_factor", frame=1)
    c.offset_factor = 1.0
    c.keyframe_insert("offset_factor", frame=1 + periodo)
    fc = b._fcurve(raiz, f'constraints["{c.name}"].offset_factor') if hasattr(raiz.animation_data.action, "fcurves") else b._fcurve_layered(raiz, f'constraints["{c.name}"].offset_factor')
    b._ciclo_linear(fc)


# ------------------------------------------------------------------------------------------------ entorno
def entorno(meio, mm):
    rnd = random.Random(7)
    b.caixa("terreno", (5, 6, -0.12), (160, 130, 0.1), mm["grama"])
    b.caixa("patio", (5, 0, -0.08), ((XL - XM) + 26, 2 * meio + 22, 0.06), mm["asfalto"])
    for y in (-meio - 6.5, meio + 21):
        b.caixa("rua", (5, y, -0.05), (150, 7, 0.04), mm["asfalto"])
        for k in range(30):
            b.caixa("rua_faixa", (-68 + k * 5, y, -0.025), (2.2, 0.15, 0.01), mm["faixa_branca"])
    for k in range(12):  # vagas do estacionamento
        b.caixa("vaga", (XM - 9, -meio + 2 + k * 2.6, -0.045), (5, 0.1, 0.01), mm["faixa_branca"])
    for k in range(22):
        x = XM - 16 + k * 4.3
        f.arvore(f"arvore_f{k}", (x + rnd.uniform(-0.8, 0.8), -meio - 11 + rnd.uniform(-1, 1), 0), mm, h=rnd.uniform(4, 6.5), semente=k)
    for k in range(14):
        y = -meio - 6 + k * 4.5
        f.arvore(f"arvore_l{k}", (XM - 16 + rnd.uniform(-1, 1), y, 0), mm, h=rnd.uniform(4, 6), semente=100 + k)
    for k in range(8):
        f.poste(f"poste{k}", (XM - 6 + k * 11, -meio - 4, 0), mm)
    for x in (XM - 12, XL + 14):
        f.corrimao(f"alambrado{x:.0f}", [(x, -meio - 9, 0), (x, meio + 18, 0)], mm, altura=2.2)


# ------------------------------------------------------------------------------------------------ cena
def main():
    args = f.argumentos()
    n = args_extra()
    saida = os.path.abspath(args.saida)
    b.LOOP = 480  # 20 s de circuito para a empilhadeira e o AGV
    f.nova_cena()
    bpy.context.scene.frame_end = b.LOOP
    mm = f.M()
    meio = piso_producao(n, mm)
    for i in range(n):
        esteira(linha_y(i, n), mm)
    paletizacao(n, mm)
    ys, xs = predio(meio, mm)
    manipulacao(meio, mm, n)
    utilidades(meio, mm)
    logistica(meio, mm, xs)
    entorno(meio, mm)
    f.ancora("zona_manipulacao", ((XM + X0) / 2, -meio + 1, 6.5))
    f.ancora("zona_utilidades", (-12, meio + 9, 7.5))
    f.ancora("zona_logistica", (31, -meio + 1, 6.5))
    f.ancora("zona_paletizacao", (19.5, -meio + 1, 4.5))
    if args.poster:
        sc = bpy.context.scene
        b.mundo(cor_alto=(0.03, 0.05, 0.1), cor_baixo=(0.08, 0.1, 0.14), forca=1.0)
        b.luz_sol(rot=(55, 0, 25), energia=3.0)
        b.camera((38, -75, 52), (2, 2, 0), lente=32)
        sc.render.resolution_x, sc.render.resolution_y = 1600, 900
        sc.render.filepath = os.path.join(saida, f"_poster_fabrica_{n}.jpg")
        sc.render.image_settings.file_format = "JPEG"
        bpy.ops.render.render(write_still=True)
        return
    linhas = [round(-linha_y(i, n), 3) for i in range(n)]
    meta = f.exportar(f"fabrica_{n}", saida, animado=True, meta_extra={
        "linhas_z": linhas, "pos_maq": POS_MAQ, "comprimento": COMPRIMENTO,
        "limites": {"x": [XM - 20, XL + 20], "z": [-(meio + 25), meio + 15]},
        "camera": {"posicao": [30, 52, 75], "alvo": [2, 0, -2]},
        "loop_s": b.LOOP / b.FPS,
    })
    f.salvar_meta(saida, f"fabrica_{n}.3d.json", meta)


main()
