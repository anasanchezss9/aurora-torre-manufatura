import { animate, motion } from 'framer-motion'
import { Activity, AlertOctagon, PackageCheck, Timer } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { Celula, EquipLinha, Equipamento, Kpis, Linha, LinhaDetalhe, Risco } from '../api'
import { get, num, pct } from '../api'
import { LinhaAoVivo } from './LinhaAoVivo'
import { AnaliseLinha, DetalheEquipamento, Heatmap, ListaRisco } from './Paineis'

function Contador({ valor, formato }: { valor: number; formato: (n: number) => string }) {
  const ref = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    const c = animate(0, valor, { duration: 1.4, ease: 'easeOut', onUpdate: (v) => { if (ref.current) ref.current.textContent = formato(v) } })
    return () => c.stop()
  }, [valor, formato])
  return <span ref={ref}>{formato(0)}</span>
}

function Kpi({ icone, titulo, valor, formato, delta, bomSeSobe = true, nota, i }: {
  icone: React.ReactNode; titulo: string; valor: number; formato: (n: number) => string; delta?: number; bomSeSobe?: boolean; nota?: string; i: number
}) {
  const bom = delta == null ? true : bomSeSobe ? delta >= 0 : delta <= 0
  return (
    <motion.div className="kpi" initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.08 * i }}>
      <div className="kpi-icone">{icone}</div>
      <div className="kpi-titulo">{titulo}</div>
      <div className="kpi-valor"><Contador valor={valor} formato={formato} /></div>
      {delta != null && <div className={`kpi-delta ${bom ? 'bom' : 'ruim'}`}>{delta >= 0 ? '▲' : '▼'} {formato(Math.abs(delta))} vs 7 dias anteriores</div>}
      {nota && <div className="kpi-delta neutro">{nota}</div>}
    </motion.div>
  )
}

const fPct = (n: number) => pct(n)
const fMil = (n: number) => `${(n / 1e6).toFixed(2).replace('.', ',')} mi`
const fHoras = (n: number) => `${num(n)} h`
const fInt = (n: number) => num(n)

export function Torre({ kpis }: { kpis?: Kpis }) {
  const [celulas, setCelulas] = useState<Celula[]>([])
  const [linhas, setLinhas] = useState<Linha[]>([])
  const [risco, setRisco] = useState<Risco[]>([])
  const [linhaSel, setLinhaSel] = useState('SOR-PERF-05')
  const [eqSel, setEqSel] = useState('RSQ-PERF05')
  const [equipLinha, setEquipLinha] = useState<EquipLinha[]>([])
  const [eq, setEq] = useState<Equipamento>()
  const [det, setDet] = useState<LinhaDetalhe>()
  const [erro, setErro] = useState<string>()

  useEffect(() => {
    Promise.all([get<Celula[]>('/api/heatmap'), get<Linha[]>('/api/linhas'), get<Risco[]>('/api/risco')])
      .then(([h, l, r]) => { setCelulas(h); setLinhas(l); setRisco(r) })
      .catch((e) => setErro(String(e.message || e)))
  }, [])
  useEffect(() => {
    get<EquipLinha[]>(`/api/equipamentos?linha=${linhaSel}`).then(setEquipLinha).catch(() => {})
    get<LinhaDetalhe>(`/api/linha?id=${linhaSel}`).then(setDet).catch(() => {})
  }, [linhaSel])
  useEffect(() => { get<Equipamento>(`/api/equipamento?id=${eqSel}`).then(setEq).catch(() => {}) }, [eqSel])

  const linha = linhas.find((l) => l.linha_id === linhaSel)
  const selecionarLinha = (id: string) => {
    setLinhaSel(id)
    const top = risco.filter((r) => r.linha_id === id)[0]
    if (top) setEqSel(top.equipamento_id)
  }

  return (
    <>
      {erro && <div className="erro">Não consegui ler os dados: {erro}</div>}
      <section className="kpis">
        {kpis && <>
          <Kpi i={0} icone={<Activity />} titulo="OEE · últimos 7 dias" valor={kpis.oee_7d} formato={fPct} delta={kpis.oee_7d - kpis.oee_7d_ant} />
          <Kpi i={1} icone={<PackageCheck />} titulo="Unidades boas · 7 dias" valor={kpis.boas_7d} formato={fMil} delta={kpis.boas_7d - kpis.boas_7d_ant} />
          <Kpi i={2} icone={<Timer />} titulo="Paradas não planejadas · 7 dias" valor={kpis.horas_7d} formato={fHoras} delta={kpis.horas_7d - kpis.horas_7d_ant} bomSeSobe={false} />
          <Kpi i={3} icone={<AlertOctagon />} titulo="Equipamentos em risco de quebra" valor={kpis.risco.alto + kpis.risco.medio} formato={fInt}
            nota={`${kpis.risco.alto} alto · ${kpis.risco.medio} médio · de ${kpis.risco.total} monitorados`} />
        </>}
      </section>

      <section className="linha-tabs">
        {linhas.map((l) => (
          <button key={l.linha_id} className={`tab ${l.linha_id === linhaSel ? 'sel' : ''}`} onClick={() => selecionarLinha(l.linha_id)}>
            <span className="dot" style={{ background: l.risco_max >= 0.8 ? '#f43f5e' : l.risco_max >= 0.4 ? '#fbbf24' : '#2dd4bf' }} />
            {l.linha_id}
            <small>{pct(l.oee_7d, 0)}</small>
          </button>
        ))}
      </section>

      <section className="grade-2">
        <LinhaAoVivo linha={linha} equipamentos={equipLinha} selecionado={eqSel} onSelect={setEqSel} semanas={celulas.filter((c) => c.linha_id === linhaSel)} />
        <ListaRisco itens={risco} sel={eqSel} onSel={(r) => { setLinhaSel(r.linha_id); setEqSel(r.equipamento_id) }} />
      </section>

      <section className="grade-2 b">
        <Heatmap celulas={celulas} linhas={linhas} linhaSel={linhaSel} onLinha={selecionarLinha} />
        <DetalheEquipamento eq={eq} onReplay={() => { setLinhaSel('SOR-PERF-03'); setEqSel('RSQ-PERF03') }} />
      </section>

      <section>
        <AnaliseLinha linha={linha} det={det} />
      </section>
    </>
  )
}
