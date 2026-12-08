# Frontend

React 19 + three.js (`@react-three/fiber`), compilado com Vite. O build vai para `app/static/`,
que é o que o app serve.

```bash
cd frontend
npm ci
npm run build
rm -rf ../app/static && cp -R dist ../app/static
```

| Pasta | O que tem |
|---|---|
| `src/components/PlantaAoVivo.tsx`, `Planta3D.tsx` | a planta em 3D, as máquinas animadas, o caminho do dado e os cenários |
| `src/components/Torre.tsx`, `Acoes.tsx` | torre de controle, alarmes e ordens de serviço |
| `src/components/Analises.tsx`, `Paineis.tsx` | perdas em R$, rastreabilidade de lote, energia e água, "e se" |
| `public/planta3d/` | os modelos glTF com Draco gerados em `blender/` |

As fábricas (`SOR` Sorocaba e `MAN` Manaus), os cenários e a cor de cada produto na esteira
estão no código; para outra planta, veja "Como adaptar para a sua planta" no README principal.
