import { motion } from 'framer-motion'
import { Factory, MessageSquareText, Sparkles } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { Kpis } from './api'
import { dataCurta, get } from './api'
import { GenieGaveta, PaginaOrdens, PaginaWhatIf } from './components/Acoes'
import { PaginaPerdas, PaginaRastreabilidade, PaginaUtilidades } from './components/Analises'
import { PlantaAoVivo } from './components/PlantaAoVivo'
import { Torre } from './components/Torre'
import logo from './logo-aurora.png'

const ABAS: [string, string][] = [
  ['planta', 'Planta ao vivo'], ['torre', 'Torre de controle'], ['perdas', 'Perdas em R$'], ['rastreabilidade', 'Rastreabilidade'],
  ['utilidades', 'Energia e água'], ['whatif', 'E se…'], ['ordens', 'Ordens de serviço'],
]

type Config = { genieOneUrl: string; genie_identidade: string; zerobus: string; ordens: string }

export default function App() {
  const [aba, setAba] = useState(() => new URLSearchParams(location.search).get('aba') || 'planta')
  const [extra, setExtra] = useState<string>()
  const [kpis, setKpis] = useState<Kpis>()
  const [cfg, setCfg] = useState<Config>()
  const [genie, setGenie] = useState(false)
  useEffect(() => {
    get<Kpis>('/api/kpis').then(setKpis).catch(() => {})
    get<Config>('/api/config').then(setCfg).catch(() => {})
  }, [])
  const irPara = (a: string, e?: string) => { setExtra(e); setAba(a); window.scrollTo({ top: 0, behavior: 'smooth' }) }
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
          <a className="btn-genie" href={cfg?.genieOneUrl || '/one'} target="_blank" rel="noreferrer"><MessageSquareText size={16} /> Investigar no Genie One</a>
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
      <GenieGaveta aberto={genie} onFechar={() => setGenie(false)} identidade={cfg?.genie_identidade || 'app'} />
    </div>
  )
}
