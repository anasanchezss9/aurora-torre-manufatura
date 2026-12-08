"""Biblioteca de máquinas das linhas de envase e embalagem: um .glb por tipo + maquinas.3d.json com as âncoras.

Uso: Blender -b --factory-startup -P blender/cenas/maquinas.py -- --saida frontend/public/planta3d [--so ENC,RSQ] [--poster ENC]
Cada máquina fica centrada na origem, com a esteira passando em y = 0 (topo em z = 1,1) e o gabinete atrás (y > 0,5).
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import base3d as b  # noqa: E402
import fabrica3d as f  # noqa: E402

TAU = math.tau
Z = f.ESTEIRA_Z


def gabinete(mm, x0, x1, y0=0.5, y1=1.4, z1=1.15, m=None):
    f.painel("gab", ((x0 + x1) / 2, (y0 + y1) / 2, z1 / 2 + 0.08), (x1 - x0, y1 - y0, z1 - 0.08), m or mm["pintura"], bevel=0.04)
    b.caixa("gab_rodape", ((x0 + x1) / 2, (y0 + y1) / 2, 0.06), (x1 - x0 - 0.06, y1 - y0 - 0.06, 0.12), mm["pintura_grafite"])
    b.caixa("gab_tampo", ((x0 + x1) / 2, (y0 + y1) / 2 - 0.1, z1 + 0.02), (x1 - x0 + 0.04, y1 - y0 + 0.25, 0.04), mm["inox"])
    for i, x in enumerate((x0 + 0.35, (x0 + x1) / 2, x1 - 0.35)):
        b.caixa("gab_porta", (x, y0 - 0.005, z1 / 2 + 0.1), (0.5, 0.01, z1 * 0.7), mm["pintura"])
        b.caixa("gab_puxador", (x + 0.18, y0 - 0.02, z1 / 2 + 0.1), (0.03, 0.02, 0.18), mm["inox"])


def andon_e_rotulo(x, y, z_topo):
    f.ancora("andon", (x, y, z_topo + 0.3))
    f.ancora("rotulo", (0, 0.2, z_topo + 1.1))


# ------------------------------------------------------------------------------------------------ máquinas
def ENC(mm):
    """Envasadora rotativa: carrossel com 12 bicos sobre a esteira, tanque pulmão e estrelas de entrada/saída."""
    gabinete(mm, -1.6, 1.6)
    b.cilindro("base_carrossel", (0, 0.15, Z + 0.05), 0.95, 0.1, mm["inox"])
    g = f.girador("gira_carrossel", (0, 0.15, Z + 0.1))
    pecas = [b.cilindro("carrossel", (0, 0.15, Z + 0.18), 0.9, 0.12, mm["inox"], verts=48)]
    for i in range(12):
        a = TAU * i / 12
        x, y = math.cos(a) * 0.75, 0.15 + math.sin(a) * 0.75
        pecas.append(b.cilindro("bico_haste", (x, y, Z + 0.75), 0.03, 1.0, mm["inox_escovado"], verts=10))
        pecas.append(b.cilindro("bico_valvula", (x, y, Z + 0.45), 0.07, 0.18, mm["inox"], verts=14))
        pecas.append(b.cone("bico_ponta", (x, y, Z + 0.32), 0.05, 0.015, 0.08, mm["inox"]))
    pecas.append(b.cilindro("anel_superior", (0, 0.15, Z + 1.28), 0.8, 0.08, mm["inox"], verts=48))
    f.parentar(g, *pecas)
    b.cilindro("coluna_central", (0, 0.15, Z + 1.0), 0.12, 1.9, mm["inox_escovado"], verts=20)
    b.cilindro("tanque_pulmao", (0, 0.15, Z + 2.25), 0.55, 0.7, mm["inox"], verts=40)
    b.esfera("tanque_tampo", (0, 0.15, Z + 2.6), 0.55, mm["inox"], escala=(1, 1, 0.35))
    b.cilindro("visor_nivel", (0.56, 0.15, Z + 2.25), 0.025, 0.55, mm["acrilico"], verts=8)
    f.tubo("alimentacao", [(0, 0.15, Z + 2.75), (0, 0.15, Z + 3.2), (0, 1.0, Z + 3.2), (0, 1.0, 4.6)], 0.05, mm["inox"])
    for sx in (-1.15, 1.15):
        gs = f.girador(f"gira_estrela{sx:+.0f}", (sx, 0.05, Z + 0.15))
        est = [b.cilindro("estrela", (sx, 0.05, Z + 0.15), 0.32, 0.05, mm["borracha"], verts=8)]
        for i in range(6):
            a = TAU * i / 6
            est.append(b.caixa("estrela_dente", (sx + math.cos(a) * 0.3, 0.05 + math.sin(a) * 0.3, Z + 0.15), (0.1, 0.05, 0.05), mm["borracha"]))
        f.parentar(gs, *est)
    f.guarda("guarda", -1.55, 1.55, -0.6, 0.45, Z + 0.05, Z + 1.55, mm)
    f.hmi("hmi", (1.9, -0.1, Z + 0.3), mm)
    andon_e_rotulo(1.4, 1.2, Z + 0.05)


def RSQ(mm):
    """Rosqueadora: torre com 6 cabeçotes de aperto, alimentador vibratório de tampas e calha."""
    gabinete(mm, -1.4, 1.4, m=mm["pintura_azul"])
    b.cilindro("coluna", (0, 0.55, Z + 1.0), 0.16, 2.0, mm["inox_escovado"], verts=20)
    b.caixa("braco", (0, 0.3, Z + 1.85), (0.5, 0.7, 0.25), mm["pintura_azul"])
    g = f.girador("gira_torre", (0, 0.0, Z + 0.9))
    pecas = [b.cilindro("torre", (0, 0.0, Z + 1.35), 0.6, 0.35, mm["inox"], verts=40)]
    for i in range(6):
        a = TAU * i / 6
        x, y = math.cos(a) * 0.48, math.sin(a) * 0.48
        pecas.append(b.cilindro("cabecote_haste", (x, y, Z + 0.95), 0.035, 0.55, mm["inox_escovado"], verts=10))
        pecas.append(b.cilindro("cabecote_mandril", (x, y, Z + 0.62), 0.08, 0.14, mm["pintura_grafite"], verts=16))
        pecas.append(b.cilindro("cabecote_mola", (x, y, Z + 1.12), 0.06, 0.12, mm["amarelo"], verts=12))
    f.parentar(g, *pecas)
    b.cilindro("motor", (0, 0.0, Z + 1.8), 0.22, 0.45, mm["pintura_grafite"], verts=24)
    b.cilindro("tigela_base", (-0.9, 0.85, Z + 1.35), 0.12, 0.9, mm["inox_escovado"], verts=16)
    gt = f.girador("gira_tigela", (-0.9, 0.85, Z + 1.85))
    tig = [b.cilindro("tigela", (-0.9, 0.85, Z + 1.95), 0.55, 0.3, mm["inox"], verts=40)]
    for k in range(10):
        a = TAU * k / 10
        tig.append(b.caixa("tampa", (-0.9 + math.cos(a) * 0.35, 0.85 + math.sin(a) * 0.35, Z + 2.1), (0.09, 0.09, 0.05), mm["pintura_grafite"]))
    f.parentar(gt, *tig)
    f.tubo("calha", [(-0.9, 0.35, Z + 2.0), (-0.55, 0.1, Z + 1.3), (-0.4, 0.0, Z + 0.75)], 0.05, mm["inox_escovado"])
    f.guarda("guarda", -1.35, 1.35, -0.55, 0.42, Z + 0.05, Z + 1.5, mm)
    f.hmi("hmi", (1.65, -0.1, Z + 0.3), mm)
    andon_e_rotulo(1.2, 1.2, Z + 0.05)


def ROT(mm):
    """Rotuladora: bobina de rótulos desenrolando, cabeçote aplicador, rolos de retorno e escova."""
    gabinete(mm, -1.5, 1.5)
    b.caixa("placa_mae", (-0.2, 0.55, Z + 0.85), (1.5, 0.08, 1.4), mm["inox"])
    for nome, (x, z, r) in {"bobina": (-0.55, Z + 1.15, 0.38), "rebobinador": (0.25, Z + 1.25, 0.22)}.items():
        g = f.girador(f"gira_{nome}", (x, 0.45, z), rot=(math.pi / 2, 0, 0))
        pc = [b.cilindro(nome, (x, 0.45, z), r, 0.16, mm["faixa_branca"] if nome == "bobina" else mm["pintura_grafite"], rot=(math.pi / 2, 0, 0), verts=40)]
        pc.append(b.cilindro(nome + "_cubo", (x, 0.36, z), 0.07, 0.04, mm["inox"], rot=(math.pi / 2, 0, 0), verts=16))
        for k in range(3):
            a = TAU * k / 3
            pc.append(b.caixa(nome + "_raio", (x + math.cos(a) * r * 0.5, 0.36, z + math.sin(a) * r * 0.5), (r * 0.8, 0.02, 0.03), mm["inox"]))
            pc[-1].rotation_euler[1] = -a
        f.parentar(g, *pc)
    for i, (x, z) in enumerate(((-0.1, Z + 0.7), (0.45, Z + 0.55), (0.7, Z + 0.95))):
        b.cilindro(f"rolo{i}", (x, 0.45, z), 0.05, 0.14, mm["borracha"], rot=(math.pi / 2, 0, 0), verts=16)
    b.caixa("aplicador", (0.65, 0.2, Z + 0.35), (0.35, 0.35, 0.25), mm["pintura_azul"])
    b.caixa("lamina", (0.65, 0.02, Z + 0.3), (0.3, 0.02, 0.12), mm["inox"])
    gb = f.girador("gira_escova", (1.05, 0.25, Z + 0.3))
    f.parentar(gb, b.cilindro("escova", (1.05, 0.25, Z + 0.3), 0.12, 0.3, mm["borracha"], verts=20))
    f.guarda("guarda", -1.45, 1.45, -0.55, 0.42, Z + 0.05, Z + 0.9, mm)
    f.hmi("hmi", (1.75, -0.1, Z + 0.3), mm)
    andon_e_rotulo(1.3, 1.2, Z + 0.05)


def ENCT(mm):
    """Encartuchadeira: magazine de cartuchos, braço de vácuo, corrente de dedos sob acrílico e saída de cartuchos."""
    gabinete(mm, -1.8, 1.8, y1=1.2, z1=1.05)
    b.caixa("mesa", (0, 0.05, Z - 0.03), (3.6, 1.0, 0.06), mm["inox"])
    for i in range(14):
        b.caixa("dedo", (-1.6 + i * 0.25, -0.25, Z + 0.06), (0.03, 0.03, 0.12), mm["amarelo"])
    b.caixa("magazine", (-0.8, 0.55, Z + 0.75), (0.5, 0.5, 1.1), mm["inox_escovado"])
    for k in range(8):
        b.caixa("cartucho_pilha", (-0.8, 0.55, Z + 0.3 + k * 0.1), (0.42, 0.42, 0.08), mm["faixa_branca"])
    p = f.girador("pistao_vacuo", (-0.8, 0.2, Z + 0.7))
    f.parentar(p, b.cilindro("ventosa", (-0.8, 0.2, Z + 0.55), 0.06, 0.3, mm["borracha"], verts=12),
               b.caixa("braco_vacuo", (-0.8, 0.35, Z + 0.72), (0.08, 0.35, 0.06), mm["inox"]))
    for k in range(5):
        b.caixa("cartucho", (0.4 + k * 0.28, 0.1, Z + 0.12), (0.2, 0.22, 0.18), mm["faixa_branca"])
    f.guarda("guarda", -1.75, 1.75, -0.55, 0.5, Z + 0.05, Z + 1.3, mm)
    f.hmi("hmi", (2.05, -0.1, Z + 0.3), mm)
    andon_e_rotulo(1.5, 1.05, Z - 0.05)


def ENX(mm):
    """Encaixotadora: pórtico com cabeça de pega, magazine de caixas abertas, fitadora e saída de caixas."""
    gabinete(mm, -1.6, 1.6, y1=1.3, z1=0.9)
    for x in (-1.4, 1.4):
        for y in (-0.6, 0.9):
            b.caixa("portico_coluna", (x, y, 1.4), (0.12, 0.12, 2.8), mm["pintura_azul"])
    b.caixa("portico_viga", (0, -0.6, 2.8), (2.95, 0.15, 0.2), mm["pintura_azul"])
    b.caixa("portico_viga", (0, 0.9, 2.8), (2.95, 0.15, 0.2), mm["pintura_azul"])
    p = f.girador("pistao_pega", (0, 0.15, 2.4))
    f.parentar(p, b.caixa("carro", (0, 0.15, 2.65), (0.5, 1.6, 0.18), mm["inox"]),
               b.caixa("cabeca_pega", (0, 0.15, 2.0), (0.7, 0.55, 0.15), mm["pintura_grafite"]),
               b.cilindro("cilindro_pneu", (0, 0.15, 2.3), 0.05, 0.5, mm["inox"], verts=12))
    for k in range(4):
        f.caixa_papelao("caixa_magazine", (-1.05, 0.65, 1.0 + k * 0.42), (0.55, 0.5, 0.4), mm)
    b.caixa("fitadora", (1.1, 0.0, Z + 0.7), (0.5, 0.7, 0.35), mm["pintura_grafite"])
    gf = f.girador("gira_fita", (1.1, 0.3, Z + 0.95), rot=(math.pi / 2, 0, 0))
    f.parentar(gf, b.cilindro("rolo_fita", (1.1, 0.3, Z + 0.95), 0.14, 0.06, mm["papelao"], rot=(math.pi / 2, 0, 0), verts=24))
    f.caixa_papelao("caixa_saida", (1.15, 0.0, Z + 0.25), (0.55, 0.5, 0.4), mm)
    f.guarda("guarda", -1.55, 1.55, -0.65, 0.45, 0.3, 2.2, mm)
    f.hmi("hmi", (1.85, -0.75, Z + 0.3), mm)
    andon_e_rotulo(1.4, 0.9, 2.9)


def EXT(mm):
    """Extrusora de sabão (plodder): funil, canhão com rosca, motor e redutor, cone de saída da barra."""
    b.caixa("base", (0, 0.45, 0.35), (3.4, 1.2, 0.7), mm["verde_maq"])
    b.cilindro("canhao", (0, 0.4, 1.15), 0.42, 2.6, mm["inox"], rot=(0, math.pi / 2, 0))
    for x in (-1.0, -0.3, 0.4, 1.0):
        b.toro("flange", (x, 0.4, 1.15), 0.44, 0.04, mm["inox_escovado"], rot=(0, math.pi / 2, 0))
    b.cone("cone_saida", (1.55, 0.4, 1.15), 0.42, 0.14, 0.5, mm["inox"], rot=(0, math.pi / 2, 0))
    b.cilindro("barra_saida", (1.9, 0.0, Z + 0.1), 0.1, 0.6, mm["faixa"], rot=(0, math.pi / 2, 0))
    b.cone("funil", (-0.6, 0.4, 2.1), 0.75, 0.35, 0.9, mm["inox"])
    b.cilindro("funil_boca", (-0.6, 0.4, 2.6), 0.76, 0.1, mm["inox_escovado"])
    b.caixa("redutor", (-1.75, 0.4, 1.0), (0.6, 0.8, 0.9), mm["verde_maq"])
    b.cilindro("motor", (-2.1, 0.4, 1.7), 0.32, 0.8, mm["pintura_grafite"], rot=(0, math.pi / 2, 0))
    g = f.girador("gira_eixo", (-1.6, 0.4, 1.7), rot=(0, math.pi / 2, 0))
    f.parentar(g, b.cilindro("acoplamento", (-1.6, 0.4, 1.7), 0.14, 0.2, mm["amarelo"], rot=(0, math.pi / 2, 0), verts=12))
    f.corrimao("plataforma", [(-1.2, 1.2, 1.6), (0.0, 1.2, 1.6)], mm)
    b.caixa("piso_plat", (-0.6, 1.25, 1.6), (1.3, 0.6, 0.05), mm["aco_escuro"])
    f.hmi("hmi", (1.9, -0.5, Z + 0.3), mm)
    andon_e_rotulo(1.3, 0.95, 1.6)


def EMB(mm):
    """Embaladora flow-pack: bobina de filme, tubo formador, mordaças de selagem rotativas e saída."""
    gabinete(mm, -1.7, 1.7, y1=1.2, z1=1.0)
    g = f.girador("gira_filme", (-0.9, 0.7, Z + 1.0), rot=(math.pi / 2, 0, 0))
    f.parentar(g, b.cilindro("bobina_filme", (-0.9, 0.7, Z + 1.0), 0.4, 0.5, mm["filme"], rot=(math.pi / 2, 0, 0), verts=40),
               b.cilindro("bobina_eixo", (-0.9, 0.7, Z + 1.0), 0.06, 0.6, mm["inox"], rot=(math.pi / 2, 0, 0), verts=12))
    b.caixa("formador", (0, 0.05, Z + 0.25), (1.2, 0.5, 0.3), mm["inox"])
    for z in (Z + 0.15, Z + 0.55):
        gm = f.girador(f"gira_mordaca{z:.1f}", (0.8, 0.05, z), rot=(math.pi / 2, 0, 0))
        f.parentar(gm, b.cilindro("mordaca", (0.8, 0.05, z), 0.18, 0.55, mm["inox_escovado"], rot=(math.pi / 2, 0, 0), verts=6))
    f.guarda("guarda", -1.65, 1.65, -0.5, 0.45, Z + 0.05, Z + 1.0, mm)
    f.hmi("hmi", (1.95, -0.1, Z + 0.3), mm)
    andon_e_rotulo(1.4, 1.0, Z - 0.1)


def PRS(mm):
    """Prensa de sabonete: quadro em C, martelo com matriz, mesa rotativa de cavidades."""
    b.caixa("base", (0, 0.4, 0.45), (2.4, 1.6, 0.9), mm["verde_maq"])
    for x in (-0.8, 0.8):
        b.caixa("coluna", (x, 0.7, 1.9), (0.3, 0.3, 2.0), mm["verde_maq"])
    b.caixa("cabeca", (0, 0.55, 3.0), (2.0, 0.8, 0.5), mm["verde_maq"])
    b.cilindro("hidraulico", (0, 0.3, 3.4), 0.25, 0.6, mm["pintura_grafite"], verts=24)
    p = f.girador("pistao_martelo", (0, 0.05, 2.3))
    f.parentar(p, b.cilindro("haste", (0, 0.05, 2.5), 0.1, 0.9, mm["inox"], verts=20),
               b.caixa("matriz", (0, 0.05, 2.0), (0.8, 0.6, 0.18), mm["inox_escovado"]))
    g = f.girador("gira_mesa", (0, 0.05, Z + 0.15))
    mesa = [b.cilindro("mesa", (0, 0.05, Z + 0.15), 0.7, 0.12, mm["inox"], verts=40)]
    for k in range(8):
        a = TAU * k / 8
        mesa.append(b.cilindro("sabonete", (math.cos(a) * 0.5, 0.05 + math.sin(a) * 0.5, Z + 0.26), 0.11, 0.07, mm["faixa"], verts=16))
    f.parentar(g, *mesa)
    f.guarda("guarda", -1.15, 1.15, -0.75, 0.35, Z + 0.05, Z + 1.6, mm)
    f.hmi("hmi", (1.5, -0.2, Z + 0.3), mm)
    andon_e_rotulo(1.0, 0.9, 3.3)


def CRT(mm):
    """Cortadora: serra circular sobre a barra de sabão, motor e carenagem."""
    gabinete(mm, -1.2, 1.2, z1=1.0, m=mm["verde_maq"])
    b.caixa("carenagem", (0, 0.2, Z + 0.95), (1.4, 0.9, 0.8), mm["verde_maq"], bevel=0.05)
    g = f.girador("gira_serra", (0, -0.15, Z + 0.55), rot=(math.pi / 2, 0, 0))
    disco = [b.cilindro("serra", (0, -0.15, Z + 0.55), 0.5, 0.02, mm["inox"], rot=(math.pi / 2, 0, 0), verts=48)]
    for k in range(16):
        a = TAU * k / 16
        dente = b.caixa("dente", (math.cos(a) * 0.5, -0.15, Z + 0.55 + math.sin(a) * 0.5), (0.06, 0.025, 0.03), mm["inox_escovado"])
        dente.rotation_euler[1] = -a
        disco.append(dente)
    f.parentar(g, *disco)
    b.cilindro("motor", (0.7, 0.4, Z + 1.0), 0.25, 0.6, mm["pintura_grafite"], rot=(0, math.pi / 2, 0))
    f.guarda("guarda", -1.15, 1.15, -0.5, 0.4, Z + 0.05, Z + 0.7, mm)
    f.hmi("hmi", (1.45, -0.1, Z + 0.3), mm)
    andon_e_rotulo(1.0, 1.1, Z + 1.35)


def FUS(mm):
    """Fusora de maquiagem: tacho encamisado com agitador, plataforma e dosadora sobre a esteira."""
    for k in range(4):
        a = TAU * k / 4 + TAU / 8
        b.cilindro("perna", (math.cos(a) * 0.75, 0.9 + math.sin(a) * 0.75, 0.9), 0.06, 1.8, mm["inox_escovado"], verts=12)
    b.cilindro("tacho", (0, 0.9, 2.3), 0.9, 1.2, mm["inox"])
    b.esfera("fundo", (0, 0.9, 1.7), 0.9, mm["inox"], escala=(1, 1, 0.4))
    b.toro("camisa", (0, 0.9, 2.0), 0.92, 0.05, mm["inox_escovado"])
    b.cilindro("tampa", (0, 0.9, 2.95), 0.92, 0.08, mm["inox_escovado"])
    b.cilindro("motor_agit", (0, 0.9, 3.35), 0.22, 0.6, mm["pintura_azul"], verts=24)
    g = f.girador("gira_agitador", (0, 0.9, 3.0))
    f.parentar(g, b.cilindro("eixo_agit", (0, 0.9, 3.12), 0.04, 0.3, mm["inox"], verts=12),
               *[b.caixa("pa_agit", (math.cos(TAU * k / 3) * 0.3, 0.9 + math.sin(TAU * k / 3) * 0.3, 3.08), (0.5, 0.06, 0.04), mm["amarelo"]) for k in range(3)])
    f.tubo("descarga", [(0, 0.9, 1.4), (0, 0.9, 1.2), (0, 0.15, 1.2), (0, 0.15, Z + 0.55)], 0.05, mm["inox"])
    b.caixa("dosadora", (0, 0.05, Z + 0.45), (0.9, 0.4, 0.25), mm["inox"])
    for k in range(6):
        b.cilindro("bico", (-0.35 + k * 0.14, 0.0, Z + 0.28), 0.025, 0.12, mm["inox_escovado"], verts=10)
    f.corrimao("plat", [(-1.3, 1.9, 2.0), (1.3, 1.9, 2.0)], mm)
    b.caixa("piso_plat", (0, 1.95, 2.0), (2.6, 0.7, 0.05), mm["aco_escuro"])
    f.hmi("hmi", (1.3, -0.2, Z + 0.3), mm)
    andon_e_rotulo(1.0, 1.6, 3.0)


def MOL(mm):
    """Moldadora de batom/pó: mesa indexadora com moldes, cabeçote de dosagem e túnel de resfriamento."""
    gabinete(mm, -1.6, 1.6)
    g = f.girador("gira_mesa", (0, 0.2, Z + 0.15))
    mesa = [b.cilindro("mesa", (0, 0.2, Z + 0.15), 0.85, 0.1, mm["inox"], verts=48)]
    for k in range(12):
        a = TAU * k / 12
        mesa.append(b.cilindro("molde", (math.cos(a) * 0.65, 0.2 + math.sin(a) * 0.65, Z + 0.25), 0.07, 0.1, mm["pintura_grafite"], verts=14))
    f.parentar(g, *mesa)
    b.caixa("cabecote", (0, 0.65, Z + 0.95), (0.6, 0.5, 0.4), mm["pintura_azul"])
    b.caixa("tunel_frio", (1.0, 0.1, Z + 0.4), (1.0, 0.7, 0.5), mm["inox_escovado"], bevel=0.05)
    b.caixa("tunel_luz", (1.0, -0.26, Z + 0.4), (0.9, 0.01, 0.1), mm["luz_azul"])
    f.guarda("guarda", -1.55, 0.45, -0.55, 0.45, Z + 0.05, Z + 1.3, mm)
    f.hmi("hmi", (1.85, -0.1, Z + 0.3), mm)
    andon_e_rotulo(1.3, 1.2, Z + 0.05)


MAQUINAS = {"ENC": ENC, "RSQ": RSQ, "ROT": ROT, "ENCT": ENCT, "ENX": ENX, "EXT": EXT, "EMB": EMB, "PRS": PRS, "CRT": CRT, "FUS": FUS, "MOL": MOL}


def poster(tipo, saida):
    import bpy
    sc = bpy.context.scene
    b.mundo(cor_alto=(0.05, 0.07, 0.12), cor_baixo=(0.1, 0.12, 0.16), forca=1.2)
    b.luz_sol(rot=(50, 0, 30), energia=3.5)
    b.plano("chao", (0, 0, 0), (12, 12), f.M()["piso"])
    b.camera((5.5, -6.5, 4.2), (0, 0.3, 1.4), lente=40)
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.render.filepath = os.path.join(saida, f"_poster_{tipo}.jpg")
    sc.render.image_settings.file_format = "JPEG"
    bpy.ops.render.render(write_still=True)


def main():
    args = f.argumentos()
    saida = os.path.abspath(args.saida)
    os.makedirs(saida, exist_ok=True)
    tipos = [t for t in (args.so.split(",") if args.so else MAQUINAS)]
    meta_path = os.path.join(saida, "maquinas.3d.json")
    meta = {}
    if os.path.exists(meta_path):
        import json
        meta = json.load(open(meta_path))
    for t in tipos:
        f.nova_cena()
        mm = f.M()
        MAQUINAS[t](mm)
        if args.poster == t:
            poster(t, saida)
            continue
        m = f.exportar(f"maq_{t}", saida)
        meta[t] = m["ancoras"]
    f.salvar_meta(saida, "maquinas.3d.json", meta)


main()
