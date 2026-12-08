/**
 * Planta ao vivo em 3D. O galpão (fabrica_<N>.glb) e as máquinas (maq_<TIPO>.glb) são modelados no Blender
 * (blender/cenas/*.py) e carregados aqui; o estado de cada linha e equipamento vem do backend a cada 2 s.
 * Nos glb: nós gira_* giram com a linha, pistao_* sobem e descem, materiais pintura_* ficam vermelhos na quebra.
 */
import { Environment, Html, Lightformer, OrbitControls, useAnimations, useGLTF } from '@react-three/drei'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Bloom, EffectComposer, N8AO, SMAA } from '@react-three/postprocessing'
import { Suspense, useEffect, useMemo, useRef, useState } from 'react'
import * as THREE from 'three'
import type { EqVivo, LinhaVivo } from '../api'
import { corSev, pct } from '../api'

type V3 = [number, number, number]
type MetaFabrica = { linhas_z: number[]; pos_maq: number[]; comprimento: number; camera: { posicao: V3; alvo: V3 }; ancoras: Record<string, V3> }
type MetaMaquinas = Record<string, Record<string, V3>>

const DRACO = '/draco/'
const BASE = '/planta3d'
const TIPOS = ['ENC', 'RSQ', 'ROT', 'ENCT', 'ENX', 'EXT', 'EMB', 'PRS', 'CRT', 'FUS', 'MOL']
const COMPRIMENTO = 30
const POS_MAQ = [-11, -5.5, 0, 5.5, 11]
const ESPACO_Z = 7.5
const COR_PRODUTO: Record<string, string> = {
  Perfumaria: '#f5b971', Cabelos: '#7dd3fc', Corpo: '#f0abfc', Maquiagem: '#fb7185', Sabonetes: '#bef264', Óleos: '#fcd34d',
}
const ZONAS: Record<string, string> = {
  zona_manipulacao: 'Manipulação', zona_paletizacao: 'Paletização', zona_logistica: 'Armazém e docas', zona_utilidades: 'Utilidades',
}
const VEL_GIRO: Record<string, number> = {
  carrossel: 2.2, estrela: 4, torre: 3.5, tigela: 1.2, bobina: 1.6, rebobinador: 2.4, escova: 9, fita: 3, eixo: 7,
  filme: 1.4, mordaca: 5, mesa: 1.2, serra: 14, agitador: 2.5,
}
const QUEBRADO = new THREE.Color('#8b1a1a')

for (const t of TIPOS) useGLTF.preload(`${BASE}/maq_${t}.glb`, DRACO)

function corEstado(l: LinhaVivo) {
  if (l.estado === 'parado') return '#f43f5e'
  if (l.estado === 'manutencao' || l.estado === 'microparada') return '#fbbf24'
  return corSev(l.severidade)
}

function useJson<T>(url: string) {
  const [d, setD] = useState<T | null>(null)
  useEffect(() => { fetch(url).then((r) => r.json()).then(setD).catch(() => setD(null)) }, [url])
  return d
}

function prepararMateriais(o: THREE.Object3D, sombras = true) {
  o.traverse((n) => {
    const mesh = n as THREE.Mesh
    if (!mesh.isMesh) return
    const m = mesh.material as THREE.MeshStandardMaterial
    const emissivo = m.emissive && m.emissive.r + m.emissive.g + m.emissive.b > 0.3
    if (m.transparent) { m.depthWrite = false; m.side = THREE.DoubleSide }
    mesh.castShadow = sombras && !m.transparent && !emissivo
    mesh.receiveShadow = sombras && !emissivo
    if (emissivo) m.toneMapped = false
  })
}

/* ------------------------------------------------------------------ galpão */
function Galpao({ n }: { n: number }) {
  const { scene, animations } = useGLTF(`${BASE}/fabrica_${n}.glb`, DRACO)
  const { actions } = useAnimations(animations, scene)
  useEffect(() => { prepararMateriais(scene) }, [scene])
  useEffect(() => { Object.values(actions).forEach((a) => a?.reset().setLoop(THREE.LoopRepeat, Infinity).play()) }, [actions])
  return <primitive object={scene} />
}

/* ------------------------------------------------------------------ máquina */
function Andon({ cor, piscar, p }: { cor: string; piscar: boolean; p: V3 }) {
  const ref = useRef<THREE.MeshStandardMaterial>(null)
  useFrame(({ clock }) => {
    if (ref.current) ref.current.emissiveIntensity = piscar ? (Math.sin(clock.elapsedTime * 8) > 0 ? 5 : 0.3) : 2.5
  })
  return (
    <group position={p}>
      <mesh position={[0, -0.25, 0]}><cylinderGeometry args={[0.03, 0.03, 0.5]} /><meshStandardMaterial color="#334155" /></mesh>
      <mesh><cylinderGeometry args={[0.09, 0.09, 0.2, 16]} /><meshStandardMaterial ref={ref} color={cor} emissive={cor} emissiveIntensity={2.5} toneMapped={false} /></mesh>
    </group>
  )
}

function Halo({ cor, forte }: { cor: string; forte: boolean }) {
  const ref = useRef<THREE.Mesh>(null)
  useFrame(({ clock }) => {
    if (!ref.current) return
    const t = (clock.elapsedTime * (forte ? 1.4 : 0.5)) % 1
    const s = forte ? 1 + t * 0.6 : 1
    ref.current.scale.set(s, s, s)
    ;(ref.current.material as THREE.MeshBasicMaterial).opacity = forte ? 0.9 * (1 - t) : 0.28
  })
  return (
    <mesh ref={ref} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.03, -0.3]}>
      <ringGeometry args={[2.0, 2.3, 56]} />
      <meshBasicMaterial color={cor} transparent opacity={0.3} side={THREE.DoubleSide} toneMapped={false} depthWrite={false} />
    </mesh>
  )
}

function Maquina({ eq, rodando, emManutencao, anc, velocidade }: { eq: EqVivo; rodando: boolean; emManutencao: boolean; anc?: Record<string, V3>; velocidade: number }) {
  const tipo = TIPOS.includes(eq.tipo) ? eq.tipo : 'ENC'
  const { scene } = useGLTF(`${BASE}/maq_${tipo}.glb`, DRACO)
  const corpo = useRef<THREE.Group>(null)
  const { modelo, giros, pistoes, pinturas } = useMemo(() => {
    const c = scene.clone(true)
    const giros: { o: THREE.Object3D; v: number }[] = []
    const pistoes: { o: THREE.Object3D; y: number }[] = []
    const pinturas: { m: THREE.MeshStandardMaterial; cor: THREE.Color }[] = []
    c.traverse((o) => {
      if (o.name.startsWith('gira')) {
        const chave = Object.keys(VEL_GIRO).find((k) => o.name.includes(k))
        giros.push({ o, v: chave ? VEL_GIRO[chave] : 3 })
      }
      if (o.name.startsWith('pistao')) pistoes.push({ o, y: o.position.y })
      const mesh = o as THREE.Mesh
      if (mesh.isMesh) {
        const m = mesh.material as THREE.MeshStandardMaterial
        if (m.name.startsWith('pintura_')) {
          mesh.material = m.clone()
          pinturas.push({ m: mesh.material as THREE.MeshStandardMaterial, cor: m.color.clone() })
        }
      }
    })
    prepararMateriais(c)
    return { modelo: c, giros, pistoes, pinturas }
  }, [scene])
  const ativo = rodando && eq.estado === 1
  const sev = eq.quebrado ? 'critico' : eq.severidade
  useEffect(() => {
    for (const p of pinturas) p.m.color.copy(eq.quebrado ? QUEBRADO : p.cor)
  }, [eq.quebrado, pinturas])
  useFrame(({ clock }, dt) => {
    const k = ativo ? velocidade : 0
    for (const g of giros) g.o.rotation.y += dt * g.v * k * (sev === 'critico' && g.o.name.includes('torre') ? 2.2 : 1)
    for (const p of pistoes) p.o.position.y = p.y - (ativo ? Math.abs(Math.sin(clock.elapsedTime * 3 * velocidade)) * 0.35 : 0)
    if (corpo.current) {
      const amp = ativo ? (sev === 'critico' ? 0.035 : sev === 'alerta' ? 0.012 : 0) : 0
      corpo.current.position.x = amp * Math.sin(clock.elapsedTime * 61)
      corpo.current.position.z = amp * Math.sin(clock.elapsedTime * 47)
    }
  })
  return (
    <group>
      <Halo cor={corSev(sev)} forte={sev !== 'normal'} />
      <group ref={corpo}><primitive object={modelo} /></group>
      {anc?.andon && <Andon cor={emManutencao ? '#fbbf24' : corSev(sev)} piscar={sev === 'critico' || emManutencao} p={anc.andon} />}
    </group>
  )
}

/* ------------------------------------------------------------------ produtos na esteira */
function Produtos({ linha, z }: { linha: LinhaVivo; z: number }) {
  const N = 30
  const frascos = useRef<THREE.InstancedMesh>(null)
  const caixas = useRef<THREE.InstancedMesh>(null)
  const fase = useRef(0)
  const tmp = useMemo(() => new THREE.Object3D(), [])
  const zero = useMemo(() => new THREE.Matrix4().makeScale(0, 0, 0), [])
  const fator = linha.estado === 'rodando' ? linha.velocidade / Math.max(linha.velocidade_nominal, 1) : 0
  useFrame((_, dt) => {
    fase.current = (fase.current + dt * 2.2 * fator) % COMPRIMENTO
    for (let i = 0; i < N; i++) {
      const x = ((fase.current + (i * COMPRIMENTO) / N) % COMPRIMENTO) - COMPRIMENTO / 2
      const caixa = x > POS_MAQ[4] + 1.8
      tmp.position.set(x, caixa ? 1.3 : 1.27, z)
      tmp.scale.setScalar(Math.abs(x) > COMPRIMENTO / 2 - 0.4 ? 0.001 : 1)
      tmp.updateMatrix()
      frascos.current?.setMatrixAt(i, caixa ? zero : tmp.matrix)
      caixas.current?.setMatrixAt(i, caixa ? tmp.matrix : zero)
    }
    if (frascos.current) frascos.current.instanceMatrix.needsUpdate = true
    if (caixas.current) caixas.current.instanceMatrix.needsUpdate = true
  })
  return (
    <>
      <instancedMesh ref={frascos} args={[undefined, undefined, N]} castShadow>
        <cylinderGeometry args={[0.09, 0.11, 0.32, 14]} />
        <meshPhysicalMaterial color={COR_PRODUTO[linha.categoria] || '#f5b971'} roughness={0.12} metalness={0} clearcoat={1} transmission={0.25} thickness={0.2} />
      </instancedMesh>
      <instancedMesh ref={caixas} args={[undefined, undefined, N]} castShadow>
        <boxGeometry args={[0.5, 0.4, 0.42]} />
        <meshStandardMaterial color="#b98b52" roughness={0.85} />
      </instancedMesh>
    </>
  )
}

/* ------------------------------------------------------------------ linha */
function Linha3D({ linha, z, selecionada, onSelect, ancMaq }: { linha: LinhaVivo; z: number; selecionada: boolean; onSelect: () => void; ancMaq: MetaMaquinas | null }) {
  const rodando = linha.estado === 'rodando'
  const cor = corEstado(linha)
  const velocidade = linha.velocidade / Math.max(linha.velocidade_nominal, 1)
  return (
    <group onClick={(e) => { e.stopPropagation(); onSelect() }}
      onPointerOver={() => { document.body.style.cursor = 'pointer' }} onPointerOut={() => { document.body.style.cursor = '' }}>
      <mesh position={[0, 0.012, z]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[COMPRIMENTO + 3, 5.2]} />
        <meshBasicMaterial color={selecionada ? '#38bdf8' : cor} transparent opacity={selecionada ? 0.12 : 0.05} depthWrite={false} />
      </mesh>
      <Produtos linha={linha} z={z} />
      {linha.equipamentos.map((eq, i) => (
        <group key={eq.equipamento_id} position={[POS_MAQ[i], 0, z]}>
          <Suspense fallback={null}>
            <Maquina eq={eq} rodando={rodando} emManutencao={linha.estado === 'manutencao' && eq.severidade !== 'normal'} anc={ancMaq?.[eq.tipo]} velocidade={velocidade} />
          </Suspense>
          {selecionada && (
            <Html position={ancMaq?.[eq.tipo]?.rotulo ?? [0, 3.9, 0]} center distanceFactor={15} zIndexRange={[20, 0]}>
              <div className={`rotulo-3d eq ${eq.quebrado ? 'critico' : eq.severidade}`}>{eq.equipamento_id}<small>{eq.vib.toFixed(1).replace('.', ',')} mm/s</small></div>
            </Html>
          )}
        </group>
      ))}
      <Html position={[-COMPRIMENTO / 2 - 1.2, 2.6, z]} center distanceFactor={26} zIndexRange={[30, 0]}>
        <button className={`rotulo-3d linha ${selecionada ? 'sel' : ''}`} style={{ borderColor: cor }}
          onPointerDown={(e) => e.stopPropagation()} onClick={(e) => { e.stopPropagation(); onSelect() }}>
          <i style={{ background: cor }} />
          <b>{linha.linha_id}</b>
          <span>{linha.estado === 'rodando' ? `OEE ${pct(linha.oee, 0)}` : linha.estado === 'manutencao' ? 'manutenção' : linha.estado === 'parado' ? 'PARADA' : 'microparada'}</span>
        </button>
      </Html>
    </group>
  )
}

/* ------------------------------------------------------------------ câmera e luz */
function Camera({ alvo, inicial }: { alvo: THREE.Vector3 | null; inicial: { posicao: V3; alvo: V3 } }) {
  const { camera, controls } = useThree() as unknown as { camera: THREE.PerspectiveCamera; controls: { target: THREE.Vector3; update: () => void } | null }
  const destinoCam = useRef<THREE.Vector3 | null>(null)
  const destinoAlvo = useRef<THREE.Vector3 | null>(null)
  useEffect(() => {
    if (alvo) {
      destinoAlvo.current = alvo.clone()
      destinoCam.current = new THREE.Vector3(alvo.x + 9, 8.5, alvo.z + 12.5)
    } else {
      destinoAlvo.current = new THREE.Vector3(...inicial.alvo)
      destinoCam.current = new THREE.Vector3(...inicial.posicao)
    }
  }, [alvo, inicial])
  useFrame((_, dt) => {
    if (!destinoCam.current || !destinoAlvo.current || !controls) return
    const k = 1 - Math.pow(0.02, dt)
    camera.position.lerp(destinoCam.current, k)
    controls.target.lerp(destinoAlvo.current, k)
    controls.update()
    if (camera.position.distanceTo(destinoCam.current) < 0.05) { destinoCam.current = null; destinoAlvo.current = null }
  })
  return null
}

function Iluminacao({ largura }: { largura: number }) {
  const e = Math.max(60, largura + 30)
  return (
    <>
      <hemisphereLight args={['#c9d8ff', '#1a2233', 0.7]} />
      <directionalLight position={[40, 70, 35]} intensity={2.4} color="#fff3e0" castShadow shadow-mapSize={[4096, 4096]} shadow-bias={-0.0004}
        shadow-camera-left={-e} shadow-camera-right={e} shadow-camera-top={e} shadow-camera-bottom={-e} shadow-camera-far={220} />
      <directionalLight position={[-50, 30, -40]} intensity={0.5} color="#9ec5ff" />
      <Environment resolution={256} frames={1}>
        <Lightformer form="rect" intensity={2.2} color="#ffffff" position={[0, 30, 0]} rotation={[Math.PI / 2, 0, 0]} scale={[80, 30, 1]} />
        <Lightformer form="rect" intensity={1.2} color="#ffd9b0" position={[60, 15, 30]} rotation={[0, -Math.PI / 3, 0]} scale={[40, 15, 1]} />
        <Lightformer form="rect" intensity={0.8} color="#a8c8ff" position={[-60, 15, -30]} rotation={[0, Math.PI / 3, 0]} scale={[40, 15, 1]} />
      </Environment>
    </>
  )
}

/* ------------------------------------------------------------------ cena */
export function Planta3D({ linhas, fabrica, selecionada, onSelect }: {
  linhas: LinhaVivo[]; fabrica: string; selecionada: string | null; onSelect: (id: string | null) => void
}) {
  const daFabrica = linhas.filter((l) => l.fabrica_id === fabrica)
  const n = daFabrica.length >= 4 ? 6 : 2
  const meta = useJson<MetaFabrica>(`${BASE}/fabrica_${n}.3d.json`)
  const ancMaq = useJson<MetaMaquinas>(`${BASE}/maquinas.3d.json`)
  const zs = daFabrica.map((_, i) => meta?.linhas_z[i] ?? (i - (daFabrica.length - 1) / 2) * ESPACO_Z)
  const idx = daFabrica.findIndex((l) => l.linha_id === selecionada)
  const alvo = useMemo(() => (idx >= 0 ? new THREE.Vector3(0, 0, zs[idx]) : null), [idx, zs.length]) // eslint-disable-line react-hooks/exhaustive-deps
  const inicial = useMemo(() => ({ posicao: (n === 6 ? [-4, 40, 60] : [-8, 34, 38]) as V3, alvo: [0, 0, 0] as V3 }), [n])
  const largura = daFabrica.length * ESPACO_Z + 6
  return (
    <Canvas shadows="soft" camera={{ position: inicial.posicao, fov: 36, near: 0.5, far: 600 }} onPointerMissed={(e) => { if ((e.target as HTMLElement)?.tagName === 'CANVAS') onSelect(null) }} dpr={[1, 2]}
      gl={{ antialias: false, toneMapping: THREE.AgXToneMapping, toneMappingExposure: 1.05, powerPreference: 'high-performance' }}>
      <color attach="background" args={['#0a1222']} />
      <fog attach="fog" args={['#0a1222', 110, 230]} />
      <Iluminacao largura={largura} />
      <Suspense fallback={null}>
        <Galpao n={n} />
      </Suspense>
      {daFabrica.map((l, i) => (
        <Linha3D key={l.linha_id} linha={l} z={zs[i]} selecionada={l.linha_id === selecionada} onSelect={() => onSelect(l.linha_id)} ancMaq={ancMaq} />
      ))}
      {meta && Object.entries(ZONAS).map(([k, nome]) => meta.ancoras[k] && (
        <Html key={k} position={meta.ancoras[k]} center distanceFactor={40} zIndexRange={[10, 0]}>
          <div className="zona-3d">{nome}</div>
        </Html>
      ))}
      <OrbitControls makeDefault enableDamping maxPolarAngle={1.3} minPolarAngle={0.35} minDistance={10} maxDistance={150} autoRotate={!selecionada} autoRotateSpeed={0.25} />
      <Camera alvo={alvo} inicial={inicial} />
      <EffectComposer multisampling={0} enableNormalPass={false}>
        <N8AO aoRadius={2} distanceFalloff={1} intensity={2.2} quality="medium" halfRes />
        <Bloom mipmapBlur luminanceThreshold={1} luminanceSmoothing={0.2} intensity={0.8} radius={0.6} />
        <SMAA />
      </EffectComposer>
    </Canvas>
  )
}
