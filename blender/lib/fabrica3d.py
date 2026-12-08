"""Peças e materiais da fábrica de cosméticos, sobre as primitivas de base3d.

Convenção: unidades em metros, Z para cima no Blender. Na exportação (glTF, Y para cima) o Blender (x, y, z)
vira (x, z, -y) no Three.js. As linhas correm ao longo de X; a esteira fica em y = 0 e tem o topo em z = 1,1.

Nomes que o app procura no glb:
  gira*      gira em torno do próprio eixo Z do Blender (Y no Three.js) conforme a linha roda
  pistao*    sobe e desce em Z quando a linha roda
  pintura_*  material tingido de vermelho quando o equipamento quebra
  TAG::*     âncoras (rótulo, andon) que viram coordenadas no .3d.json
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(__file__))
import base3d as b  # noqa: E402

TAU = math.tau
ESTEIRA_Z = 1.1


# ------------------------------------------------------------------------------------------------ primitivas rápidas
# bpy.ops.mesh.primitive_* fica quadrático com milhares de objetos na cena; estas criam a malha direto (bmesh)
# e reaproveitam malhas iguais. Substituem as de base3d, inclusive nas chamadas internas dele (tanque, vaso...).
import bmesh  # noqa: E402

_malhas = {}


def _malha(chave, construir, m):
    k = (chave, m.name)
    me = _malhas.get(k)
    if me is None:
        bm = bmesh.new()
        construir(bm)
        me = bpy.data.meshes.new(str(chave[0]))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(m)
        _malhas[k] = me
    return me


def _objeto(nome, me, loc, rot=(0, 0, 0), escala=(1, 1, 1)):
    o = bpy.data.objects.new(nome, me)
    o.location = loc
    o.rotation_euler = rot
    o.scale = escala
    bpy.context.collection.objects.link(o)
    return o


def _suave(me):
    me.shade_smooth() if hasattr(me, "shade_smooth") else None


def caixa(nome, loc, dim, m, bevel=0.0):
    dim = tuple(max(abs(d), 1e-4) for d in dim)

    def mk(bm):
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= dim[0]
            v.co.y *= dim[1]
            v.co.z *= dim[2]
        if bevel:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(dim) * 0.45), segments=2, affect="EDGES", profile=0.5)

    me = _malha(("caixa", tuple(round(d, 4) for d in dim), round(bevel, 4)), mk, m)
    return _objeto(nome, me, loc)


def cilindro(nome, loc, raio, altura, m, rot=(0, 0, 0), verts=40, suave=True):
    def mk(bm):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=raio, radius2=raio, depth=altura)

    me = _malha(("cil", round(raio, 4), round(altura, 4), verts), mk, m)
    if suave:
        _suave(me)
    return _objeto(nome, me, loc, rot)


def cone(nome, loc, r1, r2, altura, m, rot=(0, 0, 0)):
    def mk(bm):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=r1, radius2=r2, depth=altura)

    me = _malha(("cone", round(r1, 4), round(r2, 4), round(altura, 4)), mk, m)
    _suave(me)
    return _objeto(nome, me, loc, rot)


def esfera(nome, loc, raio, m, escala=(1, 1, 1)):
    def mk(bm):
        bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=14, radius=raio)

    me = _malha(("esf", round(raio, 4)), mk, m)
    _suave(me)
    return _objeto(nome, me, loc, escala=escala)


def toro(nome, loc, raio, espessura, m, rot=(0, 0, 0)):
    def mk(bm):
        N, K = 40, 8
        anel = []
        for i in range(N):
            a = TAU * i / N
            linha = []
            for j in range(K):
                c = TAU * j / K
                r = raio + espessura * math.cos(c)
                linha.append(bm.verts.new((r * math.cos(a), r * math.sin(a), espessura * math.sin(c))))
            anel.append(linha)
        for i in range(N):
            for j in range(K):
                bm.faces.new((anel[i][j], anel[(i + 1) % N][j], anel[(i + 1) % N][(j + 1) % K], anel[i][(j + 1) % K]))

    me = _malha(("toro", round(raio, 4), round(espessura, 4)), mk, m)
    _suave(me)
    return _objeto(nome, me, loc, rot)


def plano(nome, loc, dim, m):
    def mk(bm):
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)

    me = _malha(("plano",), mk, m)
    return _objeto(nome, me, loc, escala=(dim[0], dim[1], 1))


for _n, _fn in (("caixa", caixa), ("cilindro", cilindro), ("cone", cone), ("esfera", esfera), ("toro", toro), ("plano", plano)):
    setattr(b, _n, _fn)


# ------------------------------------------------------------------------------------------------ cena e materiais
def nova_cena():
    b._mats.clear()
    b._CAM.clear()
    _malhas.clear()
    return b.nova_cena()


def M():
    m = b.mat
    return {
        "inox": m("inox", (0.78, 0.8, 0.83), metal=0.92, rug=0.22),
        "inox_escovado": m("inox_escovado", (0.66, 0.68, 0.71), metal=0.88, rug=0.38),
        "pintura": m("pintura_maquina", (0.9, 0.91, 0.92), metal=0.15, rug=0.38),
        "pintura_azul": m("pintura_azul", (0.12, 0.32, 0.62), metal=0.25, rug=0.4),
        "pintura_grafite": m("pintura_grafite", (0.16, 0.17, 0.19), metal=0.3, rug=0.5),
        "aco_escuro": m("aco_escuro", (0.2, 0.22, 0.25), metal=0.8, rug=0.45),
        "borracha": m("borracha", (0.05, 0.05, 0.055), rug=0.85),
        "acrilico": m("acrilico", (0.8, 0.9, 0.96), rug=0.05, alpha=0.08),
        "tela": m("tela_hmi", (0.15, 0.55, 0.9), emissao=(0.2, 0.6, 1.0), forca=2.5),
        "amarelo": m("amarelo_seg", (0.95, 0.7, 0.06), metal=0.2, rug=0.45),
        "laranja": m("laranja_rack", (0.92, 0.38, 0.06), metal=0.3, rug=0.45),
        "azul_rack": m("azul_rack", (0.1, 0.25, 0.55), metal=0.4, rug=0.4),
        "papelao": m("papelao", (0.62, 0.45, 0.27), rug=0.85),
        "madeira": m("madeira_palete", (0.55, 0.4, 0.24), rug=0.9),
        "filme": m("filme_stretch", (0.9, 0.92, 0.95), rug=0.15, alpha=0.45),
        "piso": m("piso_epoxi", (0.28, 0.34, 0.33), metal=0.05, rug=0.32),
        "faixa": m("faixa_piso", (0.95, 0.75, 0.1), rug=0.5),
        "faixa_branca": m("faixa_branca", (0.85, 0.86, 0.88), rug=0.5),
        "concreto": m("concreto", (0.42, 0.42, 0.41), rug=0.92),
        "asfalto": m("asfalto", (0.08, 0.085, 0.09), rug=0.95),
        "grama": m("grama", (0.12, 0.26, 0.1), rug=1.0),
        "folha": m("folhagem", (0.1, 0.32, 0.14), rug=0.9),
        "tronco": m("tronco", (0.25, 0.16, 0.1), rug=1.0),
        "estrutura": m("estrutura_galpao", (0.32, 0.38, 0.46), metal=0.6, rug=0.45),
        "telha": m("telha", (0.55, 0.58, 0.62), metal=0.7, rug=0.4),
        "parede": m("parede_painel", (0.78, 0.79, 0.8), metal=0.3, rug=0.55),
        "vidro": m("vidro_janela", (0.55, 0.75, 0.9), metal=0.2, rug=0.05, alpha=0.18),
        "luminaria": m("luminaria", (1, 0.97, 0.9), emissao=(1, 0.95, 0.85), forca=2.2),
        "luz_azul": m("luz_azul", (0.4, 0.7, 1), emissao=(0.4, 0.75, 1), forca=5),
        "tubo_agua": m("tubo_agua", (0.1, 0.35, 0.7), metal=0.4, rug=0.4),
        "tubo_vapor": m("tubo_vapor", (0.75, 0.76, 0.78), metal=0.5, rug=0.6),
        "tubo_incendio": m("tubo_incendio", (0.75, 0.08, 0.06), metal=0.3, rug=0.45),
        "tubo_ar": m("tubo_ar", (0.15, 0.5, 0.3), metal=0.4, rug=0.45),
        "caminhao_cab": m("caminhao_cabine", (0.85, 0.86, 0.88), metal=0.4, rug=0.3),
        "caminhao_bau": m("caminhao_bau", (0.92, 0.93, 0.94), metal=0.2, rug=0.5),
        "pneu": m("pneu", (0.04, 0.04, 0.045), rug=0.9),
        "verde_maq": m("verde_maquina", (0.12, 0.45, 0.35), metal=0.3, rug=0.45),
        "cobre": m("cobre", (0.72, 0.45, 0.28), metal=0.9, rug=0.3),
    }


# ------------------------------------------------------------------------------------------------ peças genéricas
def painel(nome, loc, dim, m, bevel=0.03):
    return b.caixa(nome, loc, dim, m, bevel=bevel)


def tubo(nome, pontos, raio, m):
    return b.duto(nome, [Vector(p) for p in pontos], raio, m)


def guarda(nome, x0, x1, y0, y1, z0, z1, mm, montantes=True):
    """Proteção de máquina: moldura de alumínio com painéis de acrílico."""
    t = 0.025
    for (xa, ya), (xb, yb) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        c = ((xa + xb) / 2, (ya + yb) / 2, (z0 + z1) / 2)
        d = (abs(xb - xa) or t, abs(yb - ya) or t, z1 - z0)
        b.caixa(f"{nome}_ac{xa:.1f}{ya:.1f}", c, d, mm["acrilico"])
    if montantes:
        for x in (x0, x1):
            for y in (y0, y1):
                b.caixa(f"{nome}_mt", (x, y, (z0 + z1) / 2), (0.04, 0.04, z1 - z0), mm["inox_escovado"])
        for z in (z0, z1):
            b.caixa(f"{nome}_tr", ((x0 + x1) / 2, y0, z), (x1 - x0, 0.04, 0.04), mm["inox_escovado"])
            b.caixa(f"{nome}_tr", ((x0 + x1) / 2, y1, z), (x1 - x0, 0.04, 0.04), mm["inox_escovado"])
            b.caixa(f"{nome}_tr", (x0, (y0 + y1) / 2, z), (0.04, y1 - y0, 0.04), mm["inox_escovado"])
            b.caixa(f"{nome}_tr", (x1, (y0 + y1) / 2, z), (0.04, y1 - y0, 0.04), mm["inox_escovado"])


def pes(nome, x0, x1, y0, y1, z, mm, n=2):
    for i in range(n):
        x = x0 + (x1 - x0) * i / max(n - 1, 1)
        for y in (y0, y1):
            b.cilindro(f"{nome}_pe", (x, y, z / 2), 0.04, z, mm["inox_escovado"], verts=12)
            b.cilindro(f"{nome}_sapata", (x, y, 0.02), 0.07, 0.04, mm["borracha"], verts=12)


def hmi(nome, loc, mm, rot_z=0.0):
    """Painel de operação (IHM) num braço articulado."""
    x, y, z = loc
    b.cilindro(f"{nome}_braco", (x, y, z - 0.35), 0.03, 0.7, mm["inox_escovado"], verts=12)
    caixa = painel(f"{nome}_ihm", (x, y, z + 0.12), (0.42, 0.08, 0.32), mm["pintura_grafite"], bevel=0.01)
    tela = b.caixa(f"{nome}_tela", (x, y - 0.045, z + 0.13), (0.34, 0.01, 0.22), mm["tela"])
    for o in (caixa, tela):
        o.rotation_euler[2] = rot_z
    return caixa


def corrimao(nome, pontos, mm, altura=1.05):
    """Guarda-corpo amarelo ao longo de uma polilinha no plano."""
    pts = [Vector(p) for p in pontos]
    for z in (altura, altura * 0.5):
        tubo(f"{nome}_t{z:.1f}", [(p.x, p.y, p.z + z) for p in pts], 0.025, mm["amarelo"])
    for i in range(len(pts) - 1):
        a, c = pts[i], pts[i + 1]
        n = max(1, int((c - a).length / 1.5))
        for k in range(n + 1):
            p = a.lerp(c, k / n)
            b.cilindro(f"{nome}_m", (p.x, p.y, p.z + altura / 2), 0.022, altura, mm["amarelo"], verts=8)
    tubo(f"{nome}_rodape", [(p.x, p.y, p.z + 0.05) for p in pts], 0.012, mm["amarelo"])


def escada(nome, base, topo_z, mm, direcao=(1, 0)):
    """Escada marinheiro inclinada com degraus e corrimão."""
    bx, by, bz = base
    dx, dy = direcao
    n = int(topo_z / 0.22)
    comp = topo_z * 0.75
    for s in (-0.38, 0.38):
        ox, oy = -dy * s, dx * s
        tubo(f"{nome}_long", [(bx + ox, by + oy, bz), (bx + ox + dx * comp, by + oy + dy * comp, bz + topo_z)], 0.03, mm["amarelo"])
        tubo(f"{nome}_corr", [(bx + ox, by + oy, bz + 1.0), (bx + ox + dx * comp, by + oy + dy * comp, bz + topo_z + 1.0)], 0.022, mm["amarelo"])
    for i in range(1, n):
        t = i / n
        d = b.caixa(f"{nome}_deg", (bx + dx * comp * t, by + dy * comp * t, bz + topo_z * t), (0.18 if dx else 0.76, 0.76 if dx else 0.18, 0.03), mm["aco_escuro"])


def pilar_i(nome, loc, altura, mm, m=None):
    """Pilar em perfil I."""
    x, y, z = loc
    mt = m or mm["estrutura"]
    b.caixa(f"{nome}_alma", (x, y, z + altura / 2), (0.03, 0.3, altura), mt)
    for s in (-0.15, 0.15):
        b.caixa(f"{nome}_mesa", (x, y + s, z + altura / 2), (0.3, 0.025, altura), mt)


def viga(nome, p0, p1, mm, h=0.45, m=None):
    a, c = Vector(p0), Vector(p1)
    meio = (a + c) / 2
    d = c - a
    mt = m or mm["estrutura"]
    if abs(d.x) >= abs(d.y):
        b.caixa(f"{nome}", meio, (d.length, 0.18, h), mt)
    else:
        b.caixa(f"{nome}", meio, (0.18, d.length, h), mt)


def trelica_telhado(nome, x, y0, y1, z, mm, flecha=2.2):
    """Tesoura de telhado em arco (banzo inferior reto, superior em arco, diagonais)."""
    n = 12
    sup = [(x, y0 + (y1 - y0) * i / n, z + flecha * math.sin(math.pi * i / n)) for i in range(n + 1)]
    inf = [(x, y0 + (y1 - y0) * i / n, z) for i in range(n + 1)]
    tubo(f"{nome}_sup", sup, 0.07, mm["estrutura"])
    tubo(f"{nome}_inf", inf, 0.06, mm["estrutura"])
    for i in range(n):
        tubo(f"{nome}_d{i}", [inf[i], sup[i + 1] if i % 2 == 0 else sup[i]], 0.035, mm["estrutura"])
        tubo(f"{nome}_v{i}", [inf[i], sup[i]], 0.03, mm["estrutura"])


def caixa_papelao(nome, loc, dim, mm):
    o = b.caixa(nome, loc, dim, mm["papelao"], bevel=0.008)
    x, y, z = loc
    b.caixa(nome + "_fita", (x, y, z + dim[2] / 2 + 0.002), (dim[0] * 1.002, 0.05, 0.004), mm["faixa_branca"])
    return o


def palete(nome, loc, mm, carga=True, camadas=3):
    x, y, z = loc
    for s in (-0.5, 0, 0.5):
        b.caixa(f"{nome}_bloco", (x, y + s, z + 0.07), (1.2, 0.1, 0.1), mm["madeira"])
    for s in (-0.5, -0.25, 0, 0.25, 0.5):
        b.caixa(f"{nome}_tabua", (x + s, y, z + 0.135), (0.14, 1.0, 0.025), mm["madeira"])
    if carga:
        for k in range(camadas):
            for i in (-0.3, 0.3):
                for j in (-0.25, 0.25):
                    caixa_papelao(f"{nome}_cx", (x + i, y + j, z + 0.3 + k * 0.33), (0.58, 0.48, 0.32), mm)
        b.caixa(f"{nome}_filme", (x, y, z + 0.15 + camadas * 0.33 / 2 + 0.08), (1.22, 1.02, camadas * 0.33 + 0.02), mm["filme"])


def porta_palete(nome, u0, v, comprimento, niveis, mm, profundidade=1.1, carga=0.8, semente=1, eixo="x"):
    """Estante porta-paletes (montantes azuis, longarinas laranja) com paletes, correndo ao longo de X ou de Y."""
    import random
    rnd = random.Random(semente)

    def P(u, w, z):
        return (u, v + w, z) if eixo == "x" else (v + w, u, z)

    def D(du, dw, dz):
        return (du, dw, dz) if eixo == "x" else (dw, du, dz)

    vaos = int(comprimento / 2.8)
    alt = niveis * 1.6
    for i in range(vaos + 1):
        u = u0 + i * 2.8
        for s_ in (-profundidade / 2, profundidade / 2):
            b.caixa(f"{nome}_mont", P(u, s_, alt / 2), D(0.08, 0.08, alt), mm["azul_rack"])
        for k in range(niveis * 2):
            tubo(f"{nome}_diag", [P(u, -profundidade / 2, k * alt / (niveis * 2)), P(u, profundidade / 2, (k + 1) * alt / (niveis * 2))], 0.015, mm["azul_rack"])
    for n in range(niveis):
        z = 0.05 + n * 1.6
        if n:
            for s_ in (-profundidade / 2, profundidade / 2):
                b.caixa(f"{nome}_long", P(u0 + vaos * 1.4, s_, z), D(vaos * 2.8, 0.06, 0.12), mm["laranja"])
        for i in range(vaos):
            if rnd.random() < carga:
                x, y, zz = P(u0 + 1.4 + i * 2.8, 0, z + 0.06)
                palete(f"{nome}_p{n}{i}", (x, y, zz), mm, camadas=rnd.choice((1, 2, 2)))


def empilhadeira(nome, loc, mm, rot=0.0):
    """Empilhadeira elétrica com garfos e mastro. Devolve o empty-raiz (para animar)."""
    raiz = bpy.data.objects.new(nome, None)
    raiz.location = loc
    raiz.rotation_euler[2] = rot
    bpy.context.collection.objects.link(raiz)
    partes = [
        painel(nome + "_chassi", (0, 0, 0.45), (1.6, 1.0, 0.6), mm["amarelo"], bevel=0.05),
        painel(nome + "_contrapeso", (-0.75, 0, 0.75), (0.3, 1.0, 0.9), mm["pintura_grafite"], bevel=0.05),
        b.caixa(nome + "_banco", (-0.25, 0, 0.95), (0.45, 0.5, 0.15), mm["borracha"]),
    ]
    for x in (-0.6, 0.6):
        for y in (-0.42, 0.42):
            partes.append(b.cilindro(nome + "_roda", (x, y, 0.22), 0.22, 0.18, mm["pneu"], rot=(math.pi / 2, 0, 0), verts=20))
    for y in (-0.45, 0.45):
        partes.append(b.caixa(nome + "_coluna", (-0.1, y, 1.55), (0.06, 0.06, 1.3), mm["aco_escuro"]))
        partes.append(b.caixa(nome + "_mastro", (0.9, y * 0.8, 1.2), (0.08, 0.08, 2.2), mm["aco_escuro"]))
        partes.append(b.caixa(nome + "_garfo", (1.4, y * 0.6, 0.22), (1.0, 0.1, 0.05), mm["aco_escuro"]))
    partes.append(b.caixa(nome + "_teto", (-0.1, 0, 2.2), (1.0, 1.0, 0.05), mm["aco_escuro"]))
    partes.append(b.cilindro(nome + "_giroflex", (-0.1, 0, 2.28), 0.06, 0.1, mm["laranja"], verts=12))
    palete(nome + "_carga", (1.45, 0, 0.18), mm, camadas=2)
    for o in list(bpy.context.scene.objects):
        if o.name.startswith(nome + "_") and o.parent is None and o is not raiz:
            mw = o.matrix_world.copy()
            o.parent = raiz
            o.matrix_parent_inverse = raiz.matrix_world.inverted()
            o.matrix_world = mw
    return raiz


def agv(nome, loc, mm):
    raiz = bpy.data.objects.new(nome, None)
    raiz.location = loc
    bpy.context.collection.objects.link(raiz)
    painel(nome + "_corpo", (0, 0, 0.2), (1.3, 0.85, 0.3), mm["pintura_azul"], bevel=0.05)
    b.caixa(nome + "_faixa", (0, 0, 0.36), (1.32, 0.87, 0.03), mm["amarelo"])
    b.esfera(nome + "_led", (0.6, 0, 0.36), 0.05, mm["luz_azul"])
    for k in range(2):
        caixa_papelao(nome + f"_cx{k}", (0.15 - k * 0.35, 0, 0.55 + 0), (0.33, 0.5, 0.36), mm)
    for o in list(bpy.context.scene.objects):
        if o.name.startswith(nome + "_") and o.parent is None:
            mw = o.matrix_world.copy()
            o.parent = raiz
            o.matrix_parent_inverse = raiz.matrix_world.inverted()
            o.matrix_world = mw
    return raiz


def caminhao(nome, loc, mm, rot=0.0):
    x, y, z = loc
    c, s = math.cos(rot), math.sin(rot)

    def p(dx, dy, dz):
        return (x + dx * c - dy * s, y + dx * s + dy * c, z + dz)

    def bx(n, d, dim, m, bev=0.0):
        o = b.caixa(n, p(*d), dim, m, bevel=bev)
        o.rotation_euler[2] = rot
        return o

    bx(nome + "_bau", (0, 0, 2.15), (9.5, 2.5, 2.7), mm["caminhao_bau"], 0.04)
    bx(nome + "_chassi", (0.8, 0, 0.75), (12.5, 1.1, 0.3), mm["aco_escuro"])
    bx(nome + "_cabine", (6.1, 0, 1.75), (2.2, 2.4, 2.4), mm["caminhao_cab"], 0.12)
    bx(nome + "_para_brisa", (7.2, 0, 2.2), (0.05, 2.1, 0.9), mm["vidro"])
    bx(nome + "_faixa", (0, -1.26, 1.4), (9.5, 0.02, 0.25), mm["pintura_azul"])
    bx(nome + "_faixa2", (0, 1.26, 1.4), (9.5, 0.02, 0.25), mm["pintura_azul"])
    for dx in (-3.6, -2.4, 4.0, 6.3):
        for dy in (-1.05, 1.05):
            o = b.cilindro(nome + "_roda", p(dx, dy, 0.5), 0.5, 0.35, mm["pneu"], rot=(math.pi / 2, 0, rot), verts=20)


def arvore(nome, loc, mm, h=5.0, semente=0):
    import random
    rnd = random.Random(semente)
    x, y, z = loc
    b.cilindro(nome + "_tronco", (x, y, z + h * 0.3), 0.15, h * 0.6, mm["tronco"], verts=10)
    for k in range(3):
        b.esfera(nome + f"_copa{k}", (x + rnd.uniform(-0.6, 0.6), y + rnd.uniform(-0.6, 0.6), z + h * (0.6 + 0.12 * k)), h * (0.32 - 0.05 * k), mm["folha"], escala=(1, 1, 0.85))


def poste(nome, loc, mm, h=8):
    x, y, z = loc
    b.cilindro(nome, (x, y, z + h / 2), 0.08, h, mm["aco_escuro"], verts=12)
    b.caixa(nome + "_braco", (x + 0.6, y, z + h), (1.2, 0.08, 0.08), mm["aco_escuro"])
    b.caixa(nome + "_lum", (x + 1.1, y, z + h - 0.08), (0.5, 0.25, 0.08), mm["luminaria"])


def ancora(nome, loc):
    e = bpy.data.objects.new(f"TAG::{nome}", None)
    e.location = loc
    bpy.context.collection.objects.link(e)
    return e


def girador(nome, loc, rot=(0, 0, 0)):
    """Empty que o app gira no próprio Z (Blender). Filhos com parentar()."""
    e = bpy.data.objects.new(nome, None)
    e.location = loc
    e.rotation_euler = rot
    bpy.context.collection.objects.link(e)
    return e


def parentar(pai, *objs):
    bpy.context.view_layer.update()
    for o in objs:
        mw = o.matrix_world.copy()
        o.parent = pai
        o.matrix_parent_inverse = pai.matrix_world.inverted()
        o.matrix_world = mw


def objetos_com_prefixo(prefixo):
    return [o for o in bpy.context.scene.objects if o.name.startswith(prefixo)]


# ------------------------------------------------------------------------------------------------ exportação
def _animado(o):
    p = o
    while p is not None:
        if (p.animation_data and (p.animation_data.action or len(p.animation_data.drivers))) or len(p.constraints):
            return True
        if p.name.startswith(("gira", "pistao")):
            return True
        p = p.parent
    return False


def juntar_estaticos():
    """Junta as malhas paradas por material: milhares de objetos viram poucas dezenas de draw calls no navegador."""
    sc = bpy.context.scene
    bpy.ops.object.select_all(action="DESELECT")
    curvas = [o for o in sc.objects if o.type == "CURVE"]
    if curvas:
        for o in curvas:
            o.select_set(True)
        bpy.context.view_layer.objects.active = curvas[0]
        bpy.ops.object.convert(target="MESH")
        bpy.ops.object.select_all(action="DESELECT")
    estaticos = [o for o in sc.objects if o.type == "MESH" and not _animado(o) and not o.name.startswith("TAG::")]
    for o in estaticos:  # a malha é compartilhada pelo cache: juntar mexeria também nas peças animadas
        if o.data.users > 1:
            o.data = o.data.copy()
        o.select_set(True)
    if estaticos:
        bpy.context.view_layer.objects.active = estaticos[0]
        bpy.ops.object.convert(target="MESH")  # aplica bevel e escala
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.select_all(action="DESELECT")
    grupos = {}
    for o in estaticos:
        chave = o.data.materials[0].name if o.data.materials else "_"
        grupos.setdefault(chave, []).append(o)
    for chave, objs in grupos.items():
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
        bpy.context.view_layer.objects.active.name = f"estatico_{chave}"
    print(f"[planta3d] {len(estaticos)} malhas estáticas em {len(grupos)} grupos", flush=True)


def exportar(nome, saida, meta_extra=None, animado=False):
    sc = bpy.context.scene
    sc.frame_set(1)
    bpy.context.view_layer.update()
    ancoras = {o.name[5:]: b._yup(o.matrix_world.translation) for o in sc.objects if o.name.startswith("TAG::")}
    if animado:
        b._assar_animacoes()
    juntar_estaticos()
    for o in list(sc.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)
    os.makedirs(saida, exist_ok=True)
    destino = os.path.join(saida, f"{nome}.glb")
    opts = dict(
        filepath=destino, export_format="GLB", export_animations=animado, export_animation_mode="SCENE",
        export_force_sampling=True, export_optimize_animation_size=True, export_apply=True, export_yup=True,
        export_lights=False, export_cameras=False,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14, export_draco_normal_quantization=10,
    )
    validas = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    bpy.ops.export_scene.gltf(**{k: v for k, v in opts.items() if k in validas})
    meta = {"nome": nome, "ancoras": ancoras, **(meta_extra or {})}
    print(f"[planta3d] {destino} ({os.path.getsize(destino) / 1e6:.2f} MB) · {len(ancoras)} âncoras", flush=True)
    return meta


def argumentos():
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", default="frontend/public/planta3d")
    ap.add_argument("--so", default="", help="gera só estes itens (vírgula)")
    ap.add_argument("--poster", default="", help="renderiza um pôster deste item para conferência")
    return ap.parse_known_args(argv)[0]


def salvar_meta(saida, arquivo, dados):
    with open(os.path.join(saida, arquivo), "w") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
