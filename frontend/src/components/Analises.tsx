import { motion } from 'framer-motion'
import { ArrowRight, Boxes, Droplets, Factory, PackageX, Truck, Zap } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { brl, dataCurta, dec, get, num, pct } from '../api'

const eixo = { fill: '#8193b2', fontSize: 11 }
const tip = { contentStyle: { background: '#0f1830', border: '1px solid #2a3a5e', borderRadius: 12, color: '#e2e8f0' }, labelStyle: { color: '#f28c28' } }
const COR_PERDA: Record<string, string> = {
  'Velocidade reduzida': '#f28c28', 'Setup e limpeza': '#60a5fa', 'Refugo e retrabalho': '#f43f5e', 'Esperas e ajustes': '#a78bfa',
  'Pequenas paradas': '#fbbf24', 'Quebras de equipamento': '#ef4444',
}
const PERDAS = Object.keys(COR_PERDA)

// ---------------------------------------------------------------- perdas em R$
type Perdas = {
  dias: number; total: number
  por_perda: { perda: string; pilar: string; valor: number; horas: number; unidades: number | null }[]
  por_linha: { linha_id: string; perda: string; valor: number }[]
  semanal: { semana: string; perda: string; valor: number }[]
  causas: { motivo: string; linha_id: string; equipamento_id: string; ocorrencias: number; horas: number; valor: number }[]
}

export function PaginaPerdas() {
  const [dias, setDias] = useState(28)
  const [fab, setFab] = useState('todas')
  const [d, setD] = useState<Perdas>()
  useEffect(() => { get<Perdas>(`/api/perdas?dias=${dias}&fabrica=${fab}`).then(setD).catch(() => {}) }, [dias, fab])
  const porLinha = useMemo(() => {
    if (!d) return []
    const m = new Map<string, Record<string, number | string>>()
    for (const r of d.por_linha) {
      const o = m.get(r.linha_id) || { linha_id: r.linha_id, total: 0 }
      o[r.perda] = r.valor
      o.total = (o.total as number) + r.valor
      m.set(r.linha_id, o)
    }
    return [...m.values()].sort((a, b) => (b.total as number) - (a.total as number))
  }, [d])
  const semanal = useMemo(() => {
    if (!d) return []
    const m = new Map<string, Record<string, number | string>>()
    for (const r of d.semanal) {
      const k = r.semana.slice(0, 10)
      const o = m.get(k) || { semana: dataCurta(k) }
      o[r.perda] = r.valor
      m.set(k, o)
    }
    return [...m.entries()].sort().map(([, v]) => v)
  }, [d])
  if (!d) return <div className="card carregando" style={{ height: 400 }}>Calculando as perdas…</div>
  const maior = d.por_perda[0]
  return (
    <div className="pagina">
      <div className="pagina-topo">
        <div>
          <div className="eyebrow">Seis grandes perdas · fato_perdas_oee · reconcilia com o OEE oficial</div>
          <h2>Onde a fábrica perde dinheiro</h2>
        </div>
        <div className="filtros">
          <div className="seg">{[['todas', 'Todas'], ['SOR', 'Sorocaba'], ['MAN', 'Manaus']].map(([v, n]) => <button key={v} className={fab === v ? 'sel' : ''} onClick={() => setFab(v)}>{n}</button>)}</div>
          <div className="seg">{[7, 28, 91].map((v) => <button key={v} className={dias === v ? 'sel' : ''} onClick={() => setDias(v)}>{v === 91 ? '13 semanas' : `${v} dias`}</button>)}</div>
        </div>
      </div>
      <div className="grade-3" data-tour="perdas-resumo">
        <div className="card destaque">
          <span>Perdas no período</span>
          <b>{brl(d.total, true)}</b>
          <p>A maior é <strong>{maior.perda.toLowerCase()}</strong>: {brl(maior.valor, true)} ({pct(maior.valor / d.total, 0)} do total), {dec(maior.horas, 0)} horas de capacidade.</p>
        </div>
        <div className="card span-2">
          <div className="sub">Pareto das perdas, em R$</div>
          <ResponsiveContainer width="100%" height={210}>
            <BarChart data={d.por_perda} layout="vertical" margin={{ left: 40, right: 60 }}>
              <XAxis type="number" hide />
              <YAxis type="category" dataKey="perda" tick={{ ...eixo, fontSize: 12 }} width={150} />
              <Tooltip {...tip} formatter={(v, _n, it) => [`${brl(Number(v))} · ${dec((it.payload as { horas: number }).horas, 0)} h`, (it.payload as { pilar: string }).pilar]} />
              <Bar dataKey="valor" radius={[0, 8, 8, 0]} label={{ position: 'right', fill: '#cbd5e1', fontSize: 12, formatter: (v: unknown) => brl(Number(v), true) }}>
                {d.por_perda.map((p) => <Cell key={p.perda} fill={COR_PERDA[p.perda]} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
      <div className="grade-2 b">
        <div className="card">
          <div className="sub">Perdas por linha, em R$</div>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={porLinha} margin={{ left: 10 }}>
              <CartesianGrid stroke="#1a2541" vertical={false} />
              <XAxis dataKey="linha_id" tick={eixo} />
              <YAxis tick={eixo} tickFormatter={(v) => brl(v, true)} width={80} />
              <Tooltip {...tip} formatter={(v, n) => [brl(Number(v)), n]} />
              {PERDAS.map((p) => <Bar key={p} dataKey={p} stackId="a" fill={COR_PERDA[p]} />)}
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="card">
          <div className="sub">Evolução semanal, em R$</div>
          <ResponsiveContainer width="100%" height={280}>
            <AreaChart data={semanal}>
              <CartesianGrid stroke="#1a2541" vertical={false} />
              <XAxis dataKey="semana" tick={eixo} />
              <YAxis tick={eixo} tickFormatter={(v) => brl(v, true)} width={80} />
              <Tooltip {...tip} formatter={(v, n) => [brl(Number(v)), n]} />
              <Legend wrapperStyle={{ fontSize: 11, color: '#8193b2' }} />
              {PERDAS.map((p) => <Area key={p} dataKey={p} stackId="a" stroke={COR_PERDA[p]} fill={COR_PERDA[p]} fillOpacity={0.55} />)}
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>
      <div className="card">
        <div className="sub">As paradas não planejadas que mais custaram</div>
        <table className="tabela">
          <thead><tr><th>Motivo</th><th>Linha</th><th>Equipamento</th><th>Ocorrências</th><th>Horas</th><th>Custo</th></tr></thead>
          <tbody>{d.causas.map((c) => (
            <tr key={c.motivo + c.linha_id + c.equipamento_id}><td>{c.motivo}</td><td>{c.linha_id}</td><td>{c.equipamento_id}</td><td>{num(c.ocorrencias)}</td><td>{dec(c.horas, 1)}</td><td><b>{brl(c.valor)}</b></td></tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- rastreabilidade
type Comp = { lote_componente: string; fornecedor: string; componente: string; inicio: string; fim: string; linhas: string; quarentena: number | null }
type Rast = {
  lote: string; componente: { fornecedor: string; componente: string; linhas: string }
  resumo: { lotes_produto: number; unidades: number; quarentena: number | null; primeiro: string; ultimo: string; skus: string; taxa_defeito: number }
  expedicao: { expedidas: number; pedidos: number; ufs: number; entregues: number; em_transito: number }
  por_uf: { uf: string; cd: string; unidades: number; em_transito: number | null }[]
  por_canal: { canal: string; unidades: number }[]
  lotes: { lote_produto: string; data_producao: string; turno: string; linha_id: string; sku: string; quantidade: number; taxa_defeito: number; status_qualidade: string; unidades_em_estoque: number; expedidas: number; pedidos: number }[]
  defeitos: { defeito: string; quantidade: number }[]
}
type Remessa = { remessa_id: string; pedido_id: string; data_expedicao: string; centro_distribuicao: string; uf_destino: string; canal: string; quantidade: number; status_entrega: string }

export function PaginaRastreabilidade({ inicial }: { inicial?: string }) {
  const [comps, setComps] = useState<Comp[]>([])
  const [lote, setLote] = useState(inicial || 'VLX-2611')
  const [d, setD] = useState<Rast>()
  const [lp, setLp] = useState<string>()
  const [rem, setRem] = useState<Remessa[]>([])
  useEffect(() => { get<Comp[]>('/api/rastreabilidade/componentes').then(setComps).catch(() => {}) }, [])
  useEffect(() => { if (inicial) setLote(inicial) }, [inicial])
  useEffect(() => { setD(undefined); setLp(undefined); get<Rast>(`/api/rastreabilidade?lote=${lote}`).then(setD).catch(() => {}) }, [lote])
  useEffect(() => { if (lp) get<Remessa[]>(`/api/rastreabilidade/remessas?lote_produto=${lp}`).then(setRem).catch(() => {}) }, [lp])
  return (
    <div className="pagina">
      <div className="pagina-topo">
        <div>
          <div className="eyebrow">Do lote do fornecedor até o pedido · dim_lote_componente → fato_lote_produto → fato_expedicao</div>
          <h2>Rastreabilidade de lotes</h2>
        </div>
      </div>
      <div className="rast-grade">
        <div className="card lista-comp">
          <div className="sub">Lotes de válvula spray</div>
          {comps.map((c) => (
            <button key={c.lote_componente} className={`comp ${c.lote_componente === lote ? 'sel' : ''}`} onClick={() => setLote(c.lote_componente)}>
              <b>{c.lote_componente}</b><span>{c.fornecedor}</span><small>{dataCurta(c.inicio)} a {dataCurta(c.fim)} · {c.linhas}</small>
              {!!c.quarentena && <em>{num(c.quarentena)} em quarentena</em>}
            </button>
          ))}
        </div>
        {!d ? <div className="card carregando">Seguindo o lote…</div> : (
          <div className="rast-corpo">
            <div className="card" data-tour="rast-lote">
              <div className="fluxo-lote">
                <div className="fl-no"><Boxes size={18} /><span>Lote de componente</span><b>{d.lote}</b><small>{d.componente.fornecedor} · {d.componente.componente}</small></div>
                <ArrowRight className="fl-seta" />
                <div className="fl-no"><Factory size={18} /><span>Lotes de produto</span><b>{num(d.resumo.lotes_produto)}</b><small>{num(d.resumo.unidades)} unidades · {d.componente.linhas}</small></div>
                <ArrowRight className="fl-seta" />
                <div className="fl-dupla">
                  <div className="fl-no alerta"><PackageX size={18} /><span>Retidas na fábrica</span><b>{num(d.resumo.quarentena || 0)}</b><small>em quarentena</small></div>
                  <div className="fl-no critico"><Truck size={18} /><span>Já expedidas</span><b>{num(d.expedicao.expedidas)}</b><small>{d.expedicao.pedidos} pedidos · {d.expedicao.ufs} UFs · {num(d.expedicao.entregues)} entregues</small></div>
                </div>
              </div>
              {d.lote === 'VLX-2611' && (
                <div className="aviso">
                  <PackageX size={15} />
                  <span>Taxa de defeito de <b>{pct(d.resumo.taxa_defeito, 1)}</b> nos lotes feitos com esse componente. {num(d.resumo.quarentena || 0)} unidades seguem retidas; as {num(d.expedicao.expedidas)} que saíram estão em <b>{d.expedicao.pedidos} pedidos</b> e dá para fazer um recolhimento seletivo só deles.</span>
                </div>
              )}
            </div>
            <div className="grade-2">
              <div className="card">
                <div className="sub">Unidades expedidas por UF de destino</div>
                <ResponsiveContainer width="100%" height={Math.max(160, d.por_uf.length * 22)}>
                  <BarChart data={d.por_uf} layout="vertical" margin={{ left: 0, right: 50 }}>
                    <XAxis type="number" hide />
                    <YAxis type="category" dataKey="uf" tick={eixo} width={34} />
                    <Tooltip {...tip} formatter={(v, _n, it) => [`${num(Number(v))} un`, (it.payload as { cd: string }).cd]} />
                    <Bar dataKey="unidades" fill="#f28c28" radius={[0, 6, 6, 0]} label={{ position: 'right', fill: '#cbd5e1', fontSize: 11, formatter: (v: unknown) => num(Number(v)) }} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="card">
                <div className="sub">Canal dos pedidos afetados</div>
                {d.por_canal.map((c) => (
                  <div key={c.canal} className="barra-rotulo"><span>{c.canal}</span><div className="barra"><div style={{ width: `${(c.unidades / d.expedicao.expedidas) * 100}%`, background: '#60a5fa' }} /></div><b>{num(c.unidades)}</b></div>
                ))}
                <div className="sub" style={{ marginTop: 16 }}>Defeitos registrados com esse lote</div>
                {d.defeitos.length ? d.defeitos.map((c) => (
                  <div key={c.defeito} className="barra-rotulo"><span>{c.defeito}</span><div className="barra"><div style={{ width: `${(c.quantidade / d.defeitos[0].quantidade) * 100}%`, background: '#f43f5e' }} /></div><b>{num(c.quantidade)}</b></div>
                )) : <div className="custo">Nenhum defeito associado.</div>}
              </div>
            </div>
            <div className="card">
              <div className="sub">Lotes de produto acabado feitos com o {d.lote} · clique para ver as remessas</div>
              <table className="tabela">
                <thead><tr><th>Lote de produto</th><th>Produção</th><th>Linha</th><th>SKU</th><th>Unidades</th><th>Defeito</th><th>Situação</th><th>Expedidas</th><th>Pedidos</th></tr></thead>
                <tbody>{d.lotes.map((l) => (
                  <tr key={l.lote_produto} className={lp === l.lote_produto ? 'sel' : ''} onClick={() => setLp(l.lote_produto)}>
                    <td><b>{l.lote_produto}</b></td><td>{dataCurta(l.data_producao)} · {l.turno}</td><td>{l.linha_id}</td><td>{l.sku}</td><td>{num(l.quantidade)}</td>
                    <td style={{ color: l.taxa_defeito > 0.04 ? '#f43f5e' : undefined }}>{pct(l.taxa_defeito, 1)}</td>
                    <td><span className={`status ${l.status_qualidade === 'Em quarentena' ? 'alerta' : 'ok'}`}>{l.status_qualidade}</span></td>
                    <td>{num(l.expedidas)}</td><td>{l.pedidos}</td>
                  </tr>
                ))}</tbody>
              </table>
              {lp && (
                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="remessas">
                  <div className="sub">Remessas do lote {lp}</div>
                  {rem.length ? rem.map((r) => (
                    <div key={r.remessa_id} className="remessa"><b>{r.pedido_id}</b><span>{dataCurta(r.data_expedicao)}</span><span>{r.centro_distribuicao} → {r.uf_destino}</span><span>{r.canal}</span><span>{num(r.quantidade)} un</span><em>{r.status_entrega}</em></div>
                  )) : <div className="custo">Nada expedido: o lote inteiro está na fábrica.</div>}
                </motion.div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- energia e água
type Util = {
  por_linha: { linha_id: string; categoria: string; fabrica_id: string; energia_kwh: number; agua_l: number; unidades_boas: number; kwh_mil: number; meta_kwh_mil: number; l_mil: number; meta_l_mil: number; excesso_kwh: number; excesso_l: number }[]
  semanal: { semana: string; linha_id: string; kwh_mil: number; l_mil: number }[]
  tarifa_kwh: number; tarifa_m3: number
}

export function PaginaUtilidades() {
  const [d, setD] = useState<Util>()
  const [linha, setLinha] = useState('SOR-PERF-03')
  const [metrica, setMetrica] = useState<'kwh_mil' | 'l_mil'>('kwh_mil')
  useEffect(() => { get<Util>('/api/utilidades').then(setD).catch(() => {}) }, [])
  if (!d) return <div className="card carregando" style={{ height: 400 }}>Lendo os medidores…</div>
  const custoExcesso = d.por_linha.reduce((s, l) => s + l.excesso_kwh * d.tarifa_kwh + (l.excesso_l / 1000) * d.tarifa_m3, 0)
  const sel = d.por_linha.find((l) => l.linha_id === linha)!
  const serie = d.semanal.filter((s) => s.linha_id === linha).map((s) => ({ ...s, semana: dataCurta(s.semana.slice(0, 10)) }))
  const meta = metrica === 'kwh_mil' ? sel.meta_kwh_mil : sel.meta_l_mil
  return (
    <div className="pagina">
      <div className="pagina-topo">
        <div>
          <div className="eyebrow">Energia e água por mil unidades boas · fato_utilidades_turno · últimas 4 semanas</div>
          <h2>Quanto custa produzir, em kWh e em litros</h2>
        </div>
      </div>
      <div className="grade-3" data-tour="util-resumo">
        <div className="card destaque">
          <span>Acima da meta em 4 semanas</span>
          <b>{brl(custoExcesso, true)}</b>
          <p>{num(d.por_linha.reduce((s, l) => s + l.excesso_kwh, 0))} kWh e {num(d.por_linha.reduce((s, l) => s + l.excesso_l, 0) / 1000)} m³ de água acima da meta (tarifas ilustrativas de R$ {dec(d.tarifa_kwh, 2)}/kWh e R$ {dec(d.tarifa_m3, 2)}/m³).</p>
        </div>
        <div className="card span-2">
          <div className="util-grade">
            {d.por_linha.map((l) => {
              const e = l.kwh_mil / l.meta_kwh_mil
              const a = l.l_mil / l.meta_l_mil
              return (
                <button key={l.linha_id} className={`util ${l.linha_id === linha ? 'sel' : ''}`} onClick={() => setLinha(l.linha_id)}>
                  <b>{l.linha_id}</b>
                  <div className="util-l"><Zap size={13} /><span>{dec(l.kwh_mil, 1)} kWh/mil</span><em style={{ color: e > 1.03 ? '#f43f5e' : e > 1 ? '#fbbf24' : '#2dd4bf' }}>{e >= 1 ? '+' : ''}{dec((e - 1) * 100, 0)}%</em></div>
                  <div className="util-l"><Droplets size={13} /><span>{dec(l.l_mil, 0)} L/mil</span><em style={{ color: a > 1.03 ? '#f43f5e' : a > 1 ? '#fbbf24' : '#2dd4bf' }}>{a >= 1 ? '+' : ''}{dec((a - 1) * 100, 0)}%</em></div>
                </button>
              )
            })}
          </div>
        </div>
      </div>
      <div className="card">
        <div className="card-topo">
          <div><div className="sub">{linha} · intensidade semanal contra a meta</div></div>
          <div className="seg"><button className={metrica === 'kwh_mil' ? 'sel' : ''} onClick={() => setMetrica('kwh_mil')}>Energia</button><button className={metrica === 'l_mil' ? 'sel' : ''} onClick={() => setMetrica('l_mil')}>Água</button></div>
        </div>
        <ResponsiveContainer width="100%" height={260}>
          <LineChart data={serie}>
            <CartesianGrid stroke="#1a2541" vertical={false} />
            <XAxis dataKey="semana" tick={eixo} />
            <YAxis tick={eixo} domain={['auto', 'auto']} />
            <Tooltip {...tip} formatter={(v) => [`${dec(Number(v), 1)} ${metrica === 'kwh_mil' ? 'kWh' : 'L'} por mil unidades`, linha]} />
            <ReferenceLine y={meta} stroke="#2dd4bf" strokeDasharray="5 5" label={{ value: 'meta', fill: '#2dd4bf', fontSize: 11, position: 'right' }} />
            <Line dataKey={metrica} stroke={metrica === 'kwh_mil' ? '#f28c28' : '#60a5fa'} strokeWidth={2.5} dot={{ r: 3 }} />
          </LineChart>
        </ResponsiveContainer>
        {linha === 'SOR-PERF-03' && <div className="custo">A semana de 09/11 é a do lote VLX-2611 e da quebra da rosqueadora: paradas, retrabalho e máquina desgastada aparecem também na conta de energia.</div>}
      </div>
    </div>
  )
}
