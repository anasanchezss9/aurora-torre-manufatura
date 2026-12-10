import { motion } from 'framer-motion'
import { Factory, MessageSquareText, Route, Sparkles } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { Kpis } from './api'
import { dataCurta, get } from './api'
import { GenieGaveta, PaginaOrdens, PaginaWhatIf } from './components/Acoes'
import { PaginaPerdas, PaginaRastreabilidade, PaginaUtilidades } from './components/Analises'
import { PlantaAoVivo } from './components/PlantaAoVivo'
import { gravarRoteiroNaUrl, lerRoteiroDaUrl, Roteiro } from './components/Roteiro'
import { Torre } from './components/Torre'
import logo from './logo-aurora.png'
import { PASSOS } from './roteiro'

const ABAS: [string, string][] = [
  ['planta', 'Planta ao vivo'], ['torre', 'Torre de controle'], ['perdas', 'Perdas em R$'], ['rastreabilidade', 'Rastreabilidade'],
  ['utilidades', 'Energia e água'], ['whatif', 'E se…'], ['ordens', 'Ordens de serviço'],
]

type Config = { genieOneUrl: string; genie_identidade: string; zerobus: string; ordens: string }

const INICIO = lerRoteiroDaUrl(PASSOS.length)

export default function App() {
  const passoInicial = PASSOS[INICIO.passo - 1]
  const [aba, setAba] = useState(() => (INICIO.ativo ? passoInicial.aba : new URLSearchParams(location.search).get('aba') || 'planta'))
  const [extra, setExtra] = useState<string | undefined>(INICIO.ativo ? passoInicial.extra : undefined)
  const [kpis, setKpis] = useState<Kpis>()
  const [cfg, setCfg] = useState<Config>()
  const [roteiro, setRoteiro] = useState(INICIO.ativo)
  const [passo, setPasso] = useState(INICIO.passo)
  // A gaveta do Genie aberta por um passo fecha quando o roteiro sai desse passo; a que
  // quem apresenta abriu à mão fica como está.
  const genieDoRoteiro = useRef(INICIO.ativo && !!passoInicial.pergunta)
  const [genie, setGenie] = useState(genieDoRoteiro.current)
  useEffect(() => {
    get<Kpis>('/api/kpis').then(setKpis).catch(() => {})
    get<Config>('/api/config').then(setCfg).catch(() => {})
  }, [])
  useEffect(() => gravarRoteiroNaUrl(aba, roteiro, passo), [aba, roteiro, passo])
  const irPara = (a: string, e?: string) => { setExtra(e); setAba(a); window.scrollTo({ top: 0, behavior: 'smooth' }) }
  const irParaPasso = (n: number) => {
    const p = PASSOS[n - 1]
    setPasso(n)
    if (p.aba !== aba || (p.extra && p.extra !== extra)) irPara(p.aba, p.extra)
    if (p.pergunta) { genieDoRoteiro.current = true; setGenie(true) } else if (genieDoRoteiro.current) { genieDoRoteiro.current = false; setGenie(false) }
  }
  const sairDoRoteiro = () => {
    setRoteiro(false)
    if (genieDoRoteiro.current) { genieDoRoteiro.current = false; setGenie(false) }
  }
  return (
    <div className="app">
      <header>
        <div className="marca">
          <img className="logo-n" src={logo} alt="aurora" />
          <div>
            <h1>Torre de Controle da Manufatura</h1>
            <p><Factory size={13} /> Sorocaba (SP) e Manaus (AM) · histórico até {kpis ? dataCurta(kpis.hoje) + '/2026' : '…'} · telemetria ao vivo · dados sintéticos de demonstração</p>
          </div>
        </div>
        <div className="topo-dir">
          <span className="selo">Databricks App</span>
          <span className="selo">Zerobus</span>
          <span className="selo">Lakeflow</span>
          <span className="selo">Lakebase</span>
          <span className="selo">MLflow</span>
          <button className={`btn-roteiro ${roteiro ? 'sel' : ''}`} onClick={() => { if (roteiro) sairDoRoteiro(); else { irParaPasso(1); setRoteiro(true) } }}
            title="Demo guiada: o app conduz a apresentação passo a passo (?roteiro=1)">
            <Route size={15} /> Roteiro
          </button>
          <a className="btn-genie" data-tour="genie-one" href={cfg?.genieOneUrl || '/one'} target="_blank" rel="noreferrer"><MessageSquareText size={16} /> Investigar no Genie One</a>
        </div>
      </header>
      <nav className="abas">
        {ABAS.map(([id, nome]) => (
          <button key={id} className={aba === id ? 'sel' : ''} onClick={() => irPara(id)}>
            {nome}
            {aba === id && <motion.i layoutId="aba" className="aba-marca" />}
          </button>
        ))}
      </nav>
      <main>
        {aba === 'planta' && <PlantaAoVivo irPara={irPara} />}
        {aba === 'torre' && <Torre kpis={kpis} />}
        {aba === 'perdas' && <PaginaPerdas />}
        {aba === 'rastreabilidade' && <PaginaRastreabilidade inicial={extra} />}
        {aba === 'utilidades' && <PaginaUtilidades />}
        {aba === 'whatif' && <PaginaWhatIf />}
        {aba === 'ordens' && <PaginaOrdens />}
      </main>
      <footer>Fonte: Unity Catalog · metric view mv_oee_manufatura · modelo modelo_falha_equipamento@champion · telemetria via Zerobus · ordens no Lakebase</footer>
      {!genie && <button className="fab-genie" onClick={() => setGenie(true)}><Sparkles size={18} /> Pergunte ao Genie</button>}
      <GenieGaveta aberto={genie} onFechar={() => setGenie(false)} identidade={cfg?.genie_identidade || 'app'}
        perguntaPronta={roteiro ? PASSOS[passo - 1].pergunta : undefined} />
      {roteiro && <Roteiro passos={PASSOS} passo={passo} onPasso={irParaPasso} onSair={sairDoRoteiro} />}
    </div>
  )
}
