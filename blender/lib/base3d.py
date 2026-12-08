"""Primitivas de modelagem procedural (bpy). Adaptado do digital twin de óleo e gás do Field Toolbox (Ricardo Conegliam).

Cada cena (blender/cenas/*.py) importa este módulo, constrói o ambiente e chama `finalizar()`, que:
  1. exporta as posições de tela dos sensores (empties "TAG::<sensor_tag>") projetadas pela câmera,
     em coordenadas do overlay do app (viewBox 1600×900) → <saida>/<cena>.json;
  2. renderiza o pôster (quadro 1) → <saida>/<cena>.jpg;
  3. renderiza o loop animado (LOOP quadros, sem emenda) e codifica em MP4 H.264 → <saida>/<cena>.mp4.

Uso:  Blender -b -P blender/cenas/extracao.py -- --saida app/frontend/public/twin3d [--so-poster] [--amostras 32]
Todas as animações têm período divisor de LOOP (rotações com voltas inteiras, senos com frequências inteiras,
pacotes de fluxo em dente de serra com modificador Cycles), então o vídeo repete sem salto.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

FPS = 24
LOOP = 96  # 4 s de animação no Blender
LENTIDAO = 2  # o vídeo final toca a animação 2× mais devagar (8 s por loop)
W, H = 1600, 900  # coordenadas do overlay no app
TAU = 2 * math.pi


# ------------------------------------------------------------------------------------------------ argumentos
def argumentos():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", default="app/frontend/public/twin3d")
    ap.add_argument("--so-poster", action="store_true", help="renderiza só o quadro 1 (iteração rápida)")
    ap.add_argument("--amostras", type=int, default=32)
    ap.add_argument("--escala", type=int, default=100, help="% da resolução 1920×1080")
    ap.add_argument("--glb", action="store_true", help="exporta a cena interativa (glTF binário) em vez de renderizar")
    return ap.parse_args(argv)


# ------------------------------------------------------------------------------------------------ cena e render
def nova_cena():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, LOOP
    sc.render.fps = FPS
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    ee = sc.eevee
    for attr, val in (("use_raytracing", True), ("use_shadows", True), ("use_gtao", True), ("use_volumetric_shadows", False)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception:
                pass
    vs = sc.view_settings
    try:
        vs.view_transform = "AgX"
        vs.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    vs.exposure = 0.0
    return sc


def mundo(cor_alto=(0.02, 0.035, 0.07), cor_baixo=(0.05, 0.07, 0.12), forca=1.0):
    """Céu em gradiente (noite/crepúsculo) — iluminação ambiente suave."""
    w = bpy.data.worlds.new("Mundo")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.45
    ramp.color_ramp.elements[0].color = (*cor_baixo, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (*cor_alto, 1)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = forca
    nt.links.new(bg.outputs[0], out.inputs[0])


def luz_sol(rot=(55, 0, 35), energia=2.5, cor=(0.75, 0.82, 1.0), angulo=2.0):
    d = bpy.data.lights.new("Sol", "SUN")
    d.energy = energia
    d.color = cor
    d.angle = math.radians(angulo)
    o = bpy.data.objects.new("Sol", d)
    o.rotation_euler = [math.radians(a) for a in rot]
    bpy.context.collection.objects.link(o)
    return o


def luz_area(loc, energia=500, cor=(1, 0.85, 0.7), tamanho=10, alvo=(0, 0, 0)):
    d = bpy.data.lights.new("Area", "AREA")
    d.energy = energia
    d.color = cor
    d.size = tamanho
    o = bpy.data.objects.new("Area", d)
    o.location = loc
    bpy.context.collection.objects.link(o)
    mirar(o, alvo)
    return o


def luz_ponto(loc, energia=200, cor=(1, 0.6, 0.25), raio=0.5, nome="Ponto"):
    d = bpy.data.lights.new(nome, "POINT")
    d.energy = energia
    d.color = cor
    d.shadow_soft_size = raio
    o = bpy.data.objects.new(nome, d)
    o.location = loc
    bpy.context.collection.objects.link(o)
    return o


def mirar(obj, alvo):
    direcao = Vector(alvo) - obj.location
    obj.rotation_euler = direcao.to_track_quat("-Z", "Y").to_euler()


_CAM = {}


def camera(loc, alvo, lente=40, ortho=None):
    _CAM.update(loc=tuple(loc), alvo=tuple(alvo), lente=lente)
    d = bpy.data.cameras.new("Camera")
    if ortho:
        d.type = "ORTHO"
        d.ortho_scale = ortho
    else:
        d.lens = lente
    d.clip_end = 2000
    o = bpy.data.objects.new("Camera", d)
    o.location = loc
    bpy.context.collection.objects.link(o)
    mirar(o, alvo)
    bpy.context.scene.camera = o
    return o


# ------------------------------------------------------------------------------------------------ materiais
_mats = {}


def mat(nome, cor, metal=0.0, rug=0.5, emissao=None, forca=0.0, alpha=1.0, clearcoat=0.0):
    if nome in _mats:
        return _mats[nome]
    m = bpy.data.materials.new(nome)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*cor, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rug
    if emissao:
        p.inputs["Emission Color"].default_value = (*emissao, 1)
        p.inputs["Emission Strength"].default_value = forca
    if clearcoat and "Coat Weight" in p.inputs:
        p.inputs["Coat Weight"].default_value = clearcoat
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
    _mats[nome] = m
    return m


def paleta():
    """Materiais padrão das cenas."""
    return {
        "aco": mat("aco", (0.62, 0.65, 0.7), metal=0.85, rug=0.32),
        "aco_escuro": mat("aco_escuro", (0.22, 0.24, 0.28), metal=0.8, rug=0.45),
        "branco": mat("branco", (0.82, 0.84, 0.86), metal=0.1, rug=0.45),
        "cinza": mat("cinza", (0.35, 0.37, 0.4), metal=0.3, rug=0.6),
        "amarelo": mat("amarelo", (0.95, 0.68, 0.08), metal=0.2, rug=0.45),
        "laranja": mat("laranja", (0.9, 0.36, 0.08), metal=0.2, rug=0.45),
        "casco": mat("casco", (0.42, 0.06, 0.05), metal=0.3, rug=0.5),
        "convés": mat("convés", (0.18, 0.2, 0.22), metal=0.2, rug=0.75),
        "verde_tubo": mat("verde_tubo", (0.15, 0.45, 0.3), metal=0.4, rug=0.45),
        "azul_tubo": mat("azul_tubo", (0.12, 0.3, 0.6), metal=0.4, rug=0.4),
        "concreto": mat("concreto", (0.26, 0.27, 0.28), rug=0.9),
        "chao": mat("chao", (0.07, 0.08, 0.085), rug=0.95),
        "areia": mat("areia", (0.18, 0.14, 0.09), rug=1.0),
        "rocha": mat("rocha", (0.12, 0.1, 0.08), rug=1.0),
        "vidro": mat("vidro", (0.6, 0.8, 1.0), emissao=(1.0, 0.8, 0.5), forca=1.6),
        "luz_quente": mat("luz_quente", (1, 0.8, 0.5), emissao=(1, 0.78, 0.45), forca=6),
        "chama": mat("chama", (1, 0.42, 0.06), emissao=(1, 0.32, 0.04), forca=9, alpha=0.85),
        "chama_nucleo": mat("chama_nucleo", (1, 0.75, 0.3), emissao=(1, 0.7, 0.25), forca=14),
        "brasa": mat("brasa", (1, 0.35, 0.05), emissao=(1, 0.3, 0.04), forca=8),
        "frio": mat("frio", (0.75, 0.9, 1.0), emissao=(0.5, 0.8, 1.0), forca=1.5, rug=0.2),
    }


def mat_fluxo(cor):
    nome = f"fluxo_{cor}"
    return mat(nome, cor, emissao=cor, forca=2.6)


def mat_agua(cor=(0.01, 0.06, 0.12)):
    """Mar: escuro e reflexivo, com ondulação procedural animada em loop (fase da Wave Texture)."""
    m = bpy.data.materials.new("agua")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*cor, 1)
    p.inputs["Roughness"].default_value = 0.12
    p.inputs["Metallic"].default_value = 0.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.inputs["Scale"].default_value = 0.35
    wave.inputs["Distortion"].default_value = 6
    wave.inputs["Detail"].default_value = 3
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.2
    mix = nt.nodes.new("ShaderNodeMath")
    mix.operation = "ADD"
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], mix.inputs[0])
    nt.links.new(noise.outputs["Fac"], mix.inputs[1])
    nt.links.new(mix.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    if "Phase Offset" in wave.inputs:
        drv = wave.inputs["Phase Offset"].driver_add("default_value").driver
        drv.expression = f"frame*{2 * TAU / LOOP:.6f}"
    return m


# ------------------------------------------------------------------------------------------------ primitivas
def _link(o):
    bpy.context.collection.objects.link(o)
    return o


def _suavizar(o):
    try:
        for p in o.data.polygons:
            p.use_smooth = True
    except Exception:
        pass


def caixa(nome, loc, dim, m, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = nome
    o.scale = dim
    o.data.materials.append(m)
    if bevel:
        bpy.ops.object.transform_apply(scale=True)
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    return o


def cilindro(nome, loc, raio, altura, m, rot=(0, 0, 0), verts=40, suave=True):
    bpy.ops.mesh.primitive_cylinder_add(radius=raio, depth=altura, location=loc, vertices=verts, rotation=rot)
    o = bpy.context.active_object
    o.name = nome
    o.data.materials.append(m)
    if suave:
        _suavizar(o)
    return o


def esfera(nome, loc, raio, m, escala=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=raio, location=loc, segments=40, ring_count=20)
    o = bpy.context.active_object
    o.name = nome
    o.scale = escala
    o.data.materials.append(m)
    _suavizar(o)
    return o


def cone(nome, loc, r1, r2, altura, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(radius1=r1, radius2=r2, depth=altura, location=loc, rotation=rot, vertices=32)
    o = bpy.context.active_object
    o.name = nome
    o.data.materials.append(m)
    _suavizar(o)
    return o


def toro(nome, loc, raio, espessura, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=raio, minor_radius=espessura, location=loc, rotation=rot, major_segments=48, minor_segments=8)
    o = bpy.context.active_object
    o.name = nome
    o.data.materials.append(m)
    _suavizar(o)
    return o


def plano(nome, loc, dim, m):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = nome
    o.scale = (dim[0], dim[1], 1)
    o.data.materials.append(m)
    return o


def vaso_horizontal(nome, loc, comprimento, raio, m, eixo="X"):
    """Vaso de pressão horizontal (casco + tampos semiesféricos)."""
    x, y, z = loc
    rot = (0, math.pi / 2, 0) if eixo == "X" else (math.pi / 2, 0, 0)
    corpo = cilindro(nome, loc, raio, comprimento, m, rot=rot)
    d = Vector((comprimento / 2, 0, 0)) if eixo == "X" else Vector((0, comprimento / 2, 0))
    esc = (0.45, 1, 1) if eixo == "X" else (1, 0.45, 1)
    esfera(nome + "_t1", Vector(loc) + d, raio, m, escala=esc)
    esfera(nome + "_t2", Vector(loc) - d, raio, m, escala=esc)
    for s in (-1, 1):  # selas
        off = Vector((s * comprimento * 0.3, 0, 0)) if eixo == "X" else Vector((0, s * comprimento * 0.3, 0))
        caixa(nome + f"_sela{s}", Vector((x, y, z - raio * 0.95)) + off, (raio * 0.35, raio * 1.4, raio * 0.5) if eixo == "X" else (raio * 1.4, raio * 0.35, raio * 0.5), paleta()["aco_escuro"])
    return corpo


def torre(nome, loc, raio, altura, m, plataformas=4, m_plat=None):
    """Coluna vertical com tampo, plataformas (anéis) e escada."""
    x, y, z = loc
    corpo = cilindro(nome, (x, y, z + altura / 2), raio, altura, m)
    esfera(nome + "_topo", (x, y, z + altura), raio, m, escala=(1, 1, 0.45))
    mp = m_plat or paleta()["amarelo"]
    for i in range(1, plataformas + 1):
        zz = z + altura * i / (plataformas + 1)
        toro(nome + f"_plat{i}", (x, y, zz), raio * 1.25, raio * 0.06, mp)
        cilindro(nome + f"_piso{i}", (x, y, zz - 0.02), raio * 1.25, 0.06, paleta()["aco_escuro"], verts=32)
    cilindro(nome + "_escada", (x + raio * 1.08, y, z + altura / 2), raio * 0.05, altura, mp, verts=8)
    return corpo


def tanque(nome, loc, raio, altura, m, teto="cone"):
    x, y, z = loc
    corpo = cilindro(nome, (x, y, z + altura / 2), raio, altura, m)
    if teto == "cone":
        cone(nome + "_teto", (x, y, z + altura + raio * 0.12), raio * 1.02, 0, raio * 0.25, m)
    else:  # teto flutuante (borda)
        toro(nome + "_borda", (x, y, z + altura), raio, raio * 0.03, paleta()["aco_escuro"])
    toro(nome + "_anel", (x, y, z + altura * 0.5), raio * 1.005, raio * 0.012, paleta()["aco_escuro"])
    return corpo


def esfera_glp(nome, loc, raio, m):
    x, y, z = loc
    s = esfera(nome, (x, y, z + raio * 1.35), raio, m)
    for i in range(8):
        a = TAU * i / 8
        cilindro(nome + f"_perna{i}", (x + math.cos(a) * raio * 0.85, y + math.sin(a) * raio * 0.85, z + raio * 0.65), raio * 0.06, raio * 1.3, paleta()["aco_escuro"], verts=12)
    toro(nome + "_eq", (x, y, z + raio * 1.35), raio * 1.0, raio * 0.025, paleta()["aco_escuro"])
    return s


def duto(nome, pontos, raio, m, suave=False):
    """Tubulação ao longo de uma polilinha (curva com bevel). Retorna o objeto curva (usado pelos fluxos)."""
    cd = bpy.data.curves.new(nome, "CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = raio
    cd.bevel_resolution = 4
    cd.use_fill_caps = True
    if suave:
        sp = cd.splines.new("BEZIER")
        sp.bezier_points.add(len(pontos) - 1)
        for bp, p in zip(sp.bezier_points, pontos):
            bp.co = p
            bp.handle_left_type = bp.handle_right_type = "AUTO"
    else:
        sp = cd.splines.new("POLY")
        sp.points.add(len(pontos) - 1)
        for pt, p in zip(sp.points, pontos):
            pt.co = (*p, 1)
    o = bpy.data.objects.new(nome, cd)
    o.data.materials.append(m)
    return _link(o)


def _ciclo_linear(fcurve):
    for k in fcurve.keyframe_points:
        k.interpolation = "LINEAR"
    fcurve.modifiers.new("CYCLES")


def fluxo(curva, cor, n=8, raio=None, voltas=1, alongado=2.2):
    """Pacotes luminosos percorrendo a curva (dente de serra contínuo, sem emenda no loop)."""
    r = raio or curva.data.bevel_depth * 1.25
    mm = mat_fluxo(cor)
    curva.data.use_path = True
    periodo = LOOP / voltas
    for i in range(n):
        o = esfera(f"{curva.name}_pac{i}", (0, 0, 0), r, mm, escala=(alongado, 1, 1))
        c = o.constraints.new("FOLLOW_PATH")
        c.target = curva
        c.use_curve_follow = True
        c.use_fixed_location = True
        c.forward_axis = "FORWARD_X"
        inicio = 1 - (i / n) * periodo
        c.offset_factor = 0.0
        c.keyframe_insert("offset_factor", frame=inicio)
        c.offset_factor = 1.0
        c.keyframe_insert("offset_factor", frame=inicio + periodo)
        fc = o.animation_data.action.fcurves.find(f'constraints["{c.name}"].offset_factor') if hasattr(o.animation_data.action, "fcurves") else None
        if fc is None:  # Blender 5: actions em camadas
            fc = _fcurve_layered(o, f'constraints["{c.name}"].offset_factor')
        _ciclo_linear(fc)


def _fcurve_layered(o, data_path):
    act = o.animation_data.action
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for cb in strip.channelbags:
                for fc in cb.fcurves:
                    if fc.data_path == data_path:
                        return fc
    raise RuntimeError(f"fcurve {data_path} não encontrada")


def _fcurve(o, data_path, index=-1):
    act = o.animation_data.action
    if hasattr(act, "fcurves"):
        for fc in act.fcurves:
            if fc.data_path == data_path and (index < 0 or fc.array_index == index):
                return fc
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for cb in strip.channelbags:
                for fc in cb.fcurves:
                    if fc.data_path == data_path and (index < 0 or fc.array_index == index):
                        return fc
    raise RuntimeError(f"fcurve {data_path}[{index}] não encontrada")


def girar(o, eixo=2, voltas=2):
    """Rotação contínua com número inteiro de voltas por loop."""
    o.rotation_mode = "XYZ"
    base = o.rotation_euler[eixo]
    o.keyframe_insert("rotation_euler", index=eixo, frame=1)
    o.rotation_euler[eixo] = base + TAU * voltas
    o.keyframe_insert("rotation_euler", index=eixo, frame=1 + LOOP)
    _ciclo_linear(_fcurve(o, "rotation_euler", eixo))


def oscilar(o, prop, index, amplitude, freq=1, fase=0.0):
    """prop[index] = base + amplitude·sin(frame·2π·freq/LOOP + fase) via driver (simple expression)."""
    base = getattr(o, prop)[index]
    d = o.driver_add(prop, index).driver
    d.type = "SCRIPTED"
    d.expression = f"{base:.5f} + {amplitude:.5f}*sin(frame*{TAU * freq / LOOP:.6f} + {fase:.4f})"


def rotor(nome, loc, raio, m, eixo="Z", pas=6, voltas=3):
    """Rotor/ventilador com pás (compressores, bombas, air coolers, turboexpansores).
    Um empty orienta o eixo; o cubo gira no próprio Z local, então funciona para eixo X, Y ou Z."""
    suporte = bpy.data.objects.new(nome + "_eixo", None)
    suporte.location = loc
    suporte.rotation_euler = {"X": (0, math.pi / 2, 0), "Y": (math.pi / 2, 0, 0), "Z": (0, 0, 0)}[eixo]
    _link(suporte)
    cubo = cilindro(nome, (0, 0, 0), raio * 0.22, raio * 0.25, m, verts=24)
    cubo.parent = suporte
    cubo.location = (0, 0, 0)
    for i in range(pas):
        a = TAU * i / pas
        p = caixa(f"{nome}_pa{i}", (0, 0, 0), (raio * 0.9, raio * 0.18, raio * 0.04), m)
        p.parent = cubo
        p.location = (math.cos(a) * raio * 0.5, math.sin(a) * raio * 0.5, 0)
        p.rotation_euler = (0.35, 0, a)
    girar(cubo, eixo=2, voltas=voltas)
    return cubo


def chama(nome, loc, escala=1.0, luz=True):
    """Chama de tocha: gotas emissivas sobrepostas com cintilação + luz pontual."""
    x, y, z = loc
    pal = paleta()
    ext = esfera(nome, (x, y, z + 1.7 * escala), 0.9 * escala, pal["chama"], escala=(1.0, 1.0, 2.3))
    meio = esfera(nome + "_m", (x - 0.3 * escala, y, z + 2.6 * escala), 0.6 * escala, pal["chama"], escala=(1.0, 1.0, 2.0))
    nuc = esfera(nome + "_n", (x, y, z + 1.1 * escala), 0.45 * escala, pal["chama_nucleo"], escala=(1.0, 1.0, 2.0))
    for o, f in ((ext, 7), (meio, 5), (nuc, 11)):
        oscilar(o, "scale", 2, 0.25, freq=f)
        oscilar(o, "scale", 0, 0.1, freq=f + 2, fase=1.2)
    oscilar(meio, "location", 0, 0.25 * escala, freq=3)
    if luz:
        lp = luz_ponto((x, y, z + 2 * escala), energia=2500 * escala, cor=(1, 0.45, 0.12), raio=1.5, nome=nome + "_luz")
        d = lp.data.driver_add("energy").driver
        d.expression = f"{2500 * escala:.1f}*(1+0.2*sin(frame*{TAU * 9 / LOOP:.6f}))"
    return ext


def treliça(nome, p0, p1, largura, m, n=8):
    """Lança treliçada simples (ex.: boom da tocha) entre p0 e p1."""
    a, b = Vector(p0), Vector(p1)
    for k, off in enumerate([(0, 0), (largura, 0), (0, largura), (largura, largura)]):
        duto(f"{nome}_long{k}", [a + Vector((off[0], off[1], 0)), b + Vector((off[0] * 0.4, off[1] * 0.4, 0))], largura * 0.06, m)
    for i in range(n + 1):
        t = i / n
        c = a.lerp(b, t)
        w = largura * (1 - 0.6 * t)
        duto(f"{nome}_trav{i}", [c, c + Vector((w, w, 0))], largura * 0.04, m)


def luzinhas(nome, pontos, cor=(1, 0.75, 0.4), raio=0.08):
    """Pontos de iluminação noturna (emissivos) — dão escala e vida à cena."""
    m = mat(f"luzinha_{cor}", cor, emissao=cor, forca=7)
    for i, p in enumerate(pontos):
        esfera(f"{nome}{i}", p, raio, m)


# ------------------------------------------------------------------------------------------------ sensores
def sensor(tag, loc, marcador=True):
    """Âncora do sensor (empty) — sua posição projetada vira a ponta da linha-guia do cartão no app."""
    e = bpy.data.objects.new(f"TAG::{tag}", None)
    e.empty_display_type = "SPHERE"
    e.empty_display_size = 0.3
    e.location = loc
    _link(e)
    if marcador:  # pequeno instrumento físico (transmissor) no ponto
        m = mat("transmissor", (0.85, 0.85, 0.9), metal=0.6, rug=0.35, emissao=(0.25, 0.85, 0.6), forca=1.5)
        esfera(f"TX::{tag}", loc, 0.12, m)
    return e


def _ancoras():
    sc = bpy.context.scene
    sc.frame_set(1)
    bpy.context.view_layer.update()  # garante matrix_world atualizada da câmera e das âncoras
    cam = sc.camera
    out = {}
    for o in sc.objects:
        if o.name.startswith("TAG::"):
            co = world_to_camera_view(sc, cam, o.matrix_world.translation)
            out[o.name[5:]] = [round(co.x * W, 1), round((1 - co.y) * H, 1)]
    return out


# ------------------------------------------------------------------------------------------------ cena interativa (glb)
def _yup(v):
    """Blender (Z para cima) → glTF/Three.js (Y para cima)."""
    return [round(v[0], 3), round(v[2], 3), round(-v[1], 3)]


def _assar_animacoes():
    """Converte drivers, restrições (Follow Path) e modificadores Cycles em keyframes por quadro (1..LOOP+1),
    porque o glTF só transporta keyframes de transformação."""
    sc = bpy.context.scene
    objs = [
        o for o in sc.objects
        if o.type != "LIGHT" and ((o.animation_data and (o.animation_data.action or len(o.animation_data.drivers))) or len(o.constraints))
    ]
    amostras = {o.name: [] for o in objs}
    for f in range(1, LOOP + 2):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        for o in objs:
            ev = o.evaluated_get(dg)
            if len(o.constraints):
                m = ev.matrix_world.copy()
                if o.parent:
                    m = o.parent.evaluated_get(dg).matrix_world.inverted() @ m
            else:
                m = ev.matrix_basis.copy()
            amostras[o.name].append(m)
    for o in objs:
        if o.animation_data:
            for fc in list(o.animation_data.drivers):
                o.driver_remove(fc.data_path, fc.array_index)
            o.animation_data.action = None
        for c in list(o.constraints):
            o.constraints.remove(c)
        o.rotation_mode = "QUATERNION"
        q_ant = None
        for i, m in enumerate(amostras[o.name]):
            loc, rot, esc = m.decompose()
            if q_ant is not None and q_ant.dot(rot) < 0:  # continuidade do quaternion
                rot.negate()
            q_ant = rot
            o.location, o.rotation_quaternion, o.scale = loc, rot, esc
            for path in ("location", "rotation_quaternion", "scale"):
                o.keyframe_insert(path, frame=i + 1)
    sc.frame_end = LOOP + 1
    print(f"[twin3d] animações assadas: {len(objs)} objetos × {LOOP + 1} quadros", flush=True)


def _curvas_para_malha():
    curvas = [o for o in bpy.context.scene.objects if o.type == "CURVE"]
    if not curvas:
        return
    bpy.ops.object.select_all(action="DESELECT")
    for o in curvas:
        o.select_set(True)
    bpy.context.view_layer.objects.active = curvas[0]
    bpy.ops.object.convert(target="MESH")


def exportar_glb(nome_cena, saida):
    sc = bpy.context.scene
    sc.frame_set(1)
    bpy.context.view_layer.update()
    ancoras = {o.name[5:]: _yup(o.matrix_world.translation) for o in sc.objects if o.name.startswith("TAG::")}
    _assar_animacoes()
    _curvas_para_malha()
    for o in list(sc.objects):  # luzes e câmera são recriadas no app
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)
    destino = os.path.join(saida, f"{nome_cena}.glb")
    opts = dict(
        filepath=destino, export_format="GLB", export_animations=True, export_animation_mode="SCENE",
        export_force_sampling=True, export_optimize_animation_size=True, export_apply=True, export_yup=True,
        export_lights=False, export_cameras=False,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14, export_draco_normal_quantization=10,
    )
    validas = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    bpy.ops.export_scene.gltf(**{k: v for k, v in opts.items() if k in validas})
    meta = {
        "cena": nome_cena,
        "loop_s": LOOP / FPS,  # duração do loop exportado; o app aplica a velocidade escolhida pelo usuário
        "camera": {"posicao": _yup(_CAM.get("loc", (0, -80, 30))), "alvo": _yup(_CAM.get("alvo", (0, 0, 0))), "lente_mm": _CAM.get("lente", 35)},
        "ancoras": ancoras,
    }
    with open(os.path.join(saida, f"{nome_cena}.3d.json"), "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    print(f"[twin3d] glb: {destino} ({os.path.getsize(destino) / 1e6:.1f} MB) · {len(ancoras)} âncoras 3D", flush=True)


# ------------------------------------------------------------------------------------------------ saída
def finalizar(nome_cena):
    args = argumentos()
    saida = os.path.abspath(args.saida)
    os.makedirs(saida, exist_ok=True)
    if args.glb:
        exportar_glb(nome_cena, saida)
        return
    sc = bpy.context.scene
    sc.render.resolution_percentage = args.escala
    if hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = args.amostras

    anc = _ancoras()
    fora = [k for k, (x, y) in anc.items() if not (0 <= x <= W and 0 <= y <= H)]
    if fora:
        print(f"[twin3d] AVISO: âncoras fora do quadro: {fora}", flush=True)
    with open(os.path.join(saida, f"{nome_cena}.json"), "w") as f:
        json.dump({"cena": nome_cena, "viewbox": [W, H], "ancoras": anc}, f, ensure_ascii=False, indent=1)
    print(f"[twin3d] {len(anc)} âncoras exportadas", flush=True)

    # pôster
    sc.frame_set(1)
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 88
    sc.render.filepath = os.path.join(saida, f"{nome_cena}.jpg")
    bpy.ops.render.render(write_still=True)
    print(f"[twin3d] pôster: {sc.render.filepath}", flush=True)
    if args.so_poster:
        return

    # loop animado → PNGs → MP4 (H.264, yuv420p, faststart)
    tmp = tempfile.mkdtemp(prefix=f"twin3d_{nome_cena}_")
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.filepath = os.path.join(tmp, "f_")
    bpy.ops.render.render(animation=True)
    mp4 = os.path.join(saida, f"{nome_cena}.mp4")
    # LENTIDAO× mais lento com interpolação de movimento; a sequência é lida duas vezes para interpolar a emenda do loop
    filtro = "scale=1600:900:flags=lanczos"
    if LENTIDAO > 1:
        filtro += f",setpts={LENTIDAO}*PTS,minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
    cmd = [
        "/opt/homebrew/bin/ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "1", "-framerate", str(FPS),
        "-i", os.path.join(tmp, "f_%04d.png"), "-frames:v", str(LOOP * LENTIDAO),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24", "-preset", "slow", "-movflags", "+faststart",
        "-vf", filtro, mp4,
    ]
    subprocess.run(cmd, check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"[twin3d] vídeo: {mp4} ({os.path.getsize(mp4) / 1e6:.1f} MB)", flush=True)
