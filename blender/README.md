# Planta 3D

Modelagem procedural no Blender (bpy): nada é desenhado à mão. `cenas/maquinas.py` gera um glb por
tipo de máquina (envasadora, rosqueadora, rotuladora, encartuchadeira, encaixotadora, extrusora,
flow-pack, prensa, cortadora, fusora e moldadora) e `cenas/fabrica.py` gera o galpão com N linhas
(manipulação com reatores, utilidades, paletização com robôs, armazém e docas).

```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
$B -b --factory-startup -P blender/cenas/maquinas.py -- --saida frontend/public/planta3d
$B -b --factory-startup -P blender/cenas/fabrica.py -- --saida frontend/public/planta3d --linhas 6
$B -b --factory-startup -P blender/cenas/fabrica.py -- --saida frontend/public/planta3d --linhas 2
```

`--poster 1` (galpão) ou `--poster ENC` (máquina) renderiza uma imagem para conferir; `--so ENC,RSQ` gera só esses tipos. Depois, recompile
o frontend.

Convenções que o app usa para animar as peças:

- empties `TAG::andon` e `TAG::rotulo` em cada máquina e `TAG::zona_*` no galpão viram as âncoras
  do `.3d.json`;
- nós `gira*` giram com a velocidade da linha e `pistao*` sobem e descem;
- materiais `pintura_*` ficam vermelhos quando o equipamento quebra.

Peças iguais compartilham a malha (a geração fica cerca de 100× mais rápida que `bpy.ops`), então
antes de juntar as peças estáticas cada uma ganha a sua cópia; sem isso, juntar mexe também nas
peças animadas.

As primitivas de `lib/base3d.py` partem do digital twin de óleo e gás de Ricardo Conegliam.
