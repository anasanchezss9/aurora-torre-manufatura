import { motion } from 'framer-motion'
import { AlertTriangle, Wrench, History, Sparkles } from 'lucide-react'
import { useMemo } from 'react'
import {
  Area, Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import type { Celula, Equipamento, Linha, LinhaDetalhe, Risco } from '../api'
import { corOee, corRisco, dataCurta, num, pct } from '../api'

const eixo = { fill: '#8193b2', fontSize: 11 }
const tip = { contentStyle: { background: '#0f1830', border: '1px solid #2a3a5e', borderRadius: 12, color: '#e2e8f0' }, labelStyle: { color: '#f28c28' } }

export function Heatmap({ celulas, linhas, linhaSel, onLinha }: { celulas: Celula[]; linhas: Linha[]; linhaSel?: string; onLinha: (id: string) => void }) {
  const semanas = useMemo(() => [...new Set(celulas.map((c) => c.semana.slice(0, 10)))].sort(), [celulas])
  const mapa = useMemo(() => new Map(celulas.map((c) => [`${c.linha_id}|${c.semana.slice(0, 10)}`, c])), [celulas])
  const mediana = useMemo(() => {
    const m = new Map<string, number>()
    for (const l of linhas) {
      const v = celulas.filter((c) => c.linha_id === l.linha_id).map((c) => c.oee).sort((a, b) => a - b)
      m.set(l.linha_id, v[Math.floor(v.length / 2)] ?? 0.8)
    }
    return m
  }, [celulas, linhas])
  return (
    <div className="card" data-tour="heatmap">
      <div className="card-topo">
        <div>
          <div className="eyebrow">OEE semanal por linha · metric view mv_oee_manufatura</div>
          <h3>Onde a fábrica perdeu eficiência</h3>
        </div>
        <div className="legenda">
          <span><i style={{ background: '#f43f5e' }} /> &lt; 62%</span>
          <span><i style={{ background: '#fb923c' }} /> 62–74%</span>
          <span><i style={{ background: '#fbbf24' }} /> 74–80%</span>
          <span><i style={{ background: '#2dd4bf' }} /> ≥ 80%</span>
        </div>
      </div>
      <div className="heatmap" style={{ gridTemplateColumns: `150px repeat(${semanas.length}, 1fr)` }}>
        <div />
        {semanas.map((s) => <div key={s} className="hm-col">{dataCurta(s)}</div>)}
        {linhas.map((l) => (
          <div key={l.linha_id} style={{ display: 'contents' }}>
            <button className={`hm-linha ${linhaSel === l.linha_id ? 'sel' : ''}`} onClick={() => onLinha(l.linha_id)}>
              {l.linha_id}
            </button>
            {semanas.map((s, i) => {
              const c = mapa.get(`${l.linha_id}|${s}`)
              if (!c) return <div key={s} />
              const outlier = c.oee < (mediana.get(l.linha_id) ?? 0.8) - 0.2
              return (
                <motion.div
                  key={s}
                  className={`hm-cel ${outlier ? 'outlier' : ''}`}
                  style={{ background: corOee(c.oee) + (outlier ? '' : 'cc') }}
                  initial={{ opacity: 0, scale: 0.6 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: i * 0.025 }}
                  title={`${l.linha_id} · semana ${dataCurta(s)}\nOEE ${pct(c.oee)} · disp. ${pct(c.disponibilidade)} · perf. ${pct(c.performance)} · qual. ${pct(c.qualidade)}`}
                  onClick={() => onLinha(l.linha_id)}
                >
                  {Math.round(c.oee * 100)}
                </motion.div>
              )
            })}
          </div>
        ))}
      </div>
    </div>
  )
}

export function ListaRisco({ itens, sel, onSel }: { itens: Risco[]; sel?: string; onSel: (r: Risco) => void }) {
  return (
    <div className="card" data-tour="lista-risco">
      <div className="card-topo">
        <div>
          <div className="eyebrow">Manutenção preditiva · modelo MLflow no Unity Catalog</div>
          <h3>Risco de quebra nos próximos 7 dias</h3>
        </div>
      </div>
      <div className="lista-risco">
        {itens.slice(0, 7).map((r, i) => (
          <motion.button
            key={r.equipamento_id}
            className={`item-risco ${sel === r.equipamento_id ? 'sel' : ''}`}
            initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.07 }}
            onClick={() => onSel(r)}
          >
            <div className="ir-topo">
              <span className="ir-id">{r.equipamento_id}</span>
              <span className="ir-nome">{r.equipamento_nome} · {r.linha_id}</span>
              <span className="ir-pct" style={{ color: corRisco(r.prob_falha_7d) }}>{pct(r.prob_falha_7d, 0)}</span>
            </div>
            <div className="barra"><motion.div style={{ background: corRisco(r.prob_falha_7d) }} initial={{ width: 0 }} animate={{ width: `${r.prob_falha_7d * 100}%` }} transition={{ duration: 1, delay: 0.2 + i * 0.07 }} /></div>
          </motion.button>
        ))}
      </div>
    </div>
  )
}

export function DetalheEquipamento({ eq, onReplay }: { eq?: Equipamento; onReplay: () => void }) {
  if (!eq) return <div className="card carregando">Selecione um equipamento</div>
  const { info, serie, falhas, os } = eq
  const normal = info.vibracao_normal_mm_s ?? 2.4
  const dados = serie.map((p) => ({ ...p, faixa: [normal * 0.85, normal * 1.15], risco: p.prob_falha_7d == null ? null : p.prob_falha_7d * 100 }))
  const primeiroAlerta = serie.find((p) => (p.prob_falha_7d ?? 0) >= 0.8)
  const falha = falhas[0]
  const antecedencia = primeiroAlerta && falha ? Math.round((+new Date(falha.dia) - +new Date(primeiroAlerta.dia)) / 86400000) : null
  return (
    <div className="card detalhe">
      <div className="card-topo">
        <div>
          <div className="eyebrow">{info.linha_id} · {info.fabricante}</div>
          <h3>{info.equipamento_id} · {info.equipamento_nome}</h3>
        </div>
        <button className="btn-fantasma" onClick={onReplay}><History size={15} /> Replay: quebra de 13/11 (RSQ-PERF03)</button>
      </div>
      <div className="detalhe-grid">
        <div className="gauge" style={{ ['--p' as string]: `${(info.prob_falha_7d ?? 0) * 360}deg`, ['--c' as string]: corRisco(info.prob_falha_7d) }}>
          <div><strong>{pct(info.prob_falha_7d, 0)}</strong><span>risco de quebra<br />em 7 dias</span></div>
        </div>
        <div className="fatores">
          {falha && antecedencia != null && antecedencia > 0 ? (
            <div className="aviso ok"><Sparkles size={16} /><span>O modelo passou de 80% em {dataCurta(primeiroAlerta!.dia)}: <b>{antecedencia} dias antes</b> da quebra de {dataCurta(falha.dia)} ({falha.causa.split(';')[0].toLowerCase()}).</span></div>
          ) : (
            <div className="aviso"><AlertTriangle size={16} /><span>{info.acao_recomendada}</span></div>
          )}
          <div className="chips">
            {(info.principais_fatores || '').split('; ').map((f) => <span key={f} className="chip">{f}</span>)}
          </div>
          <div className="os">
            <Wrench size={14} /> Última OS: {os[0] ? `${dataCurta(os[0].data_abertura)} · ${os[0].tipo_manutencao} · ${os[0].status}` : '–'}
            {os[0]?.status === 'Adiada' && <span className="tag-adiada">preventiva adiada</span>}
          </div>
        </div>
      </div>
      <ResponsiveContainer width="100%" height={230}>
        <ComposedChart data={dados} margin={{ top: 10, right: 8, left: -14, bottom: 0 }}>
          <CartesianGrid stroke="#1e2b4a" vertical={false} />
          <XAxis dataKey="dia" tickFormatter={dataCurta} tick={eixo} minTickGap={24} />
          <YAxis yAxisId="v" tick={eixo} domain={[0, 'auto']} unit="" />
          <YAxis yAxisId="r" orientation="right" tick={eixo} domain={[0, 100]} unit="%" />
          <Tooltip {...tip} labelFormatter={(l) => dataCurta(String(l))} formatter={(v: unknown, n: unknown) => {
            if (n === 'faixa') return [null, null] as never
            return [typeof v === 'number' ? v.toFixed(n === 'risco' ? 0 : 2).replace('.', ',') + (n === 'risco' ? '%' : ' mm/s') : String(v), n === 'risco' ? 'Risco (modelo)' : 'Vibração']
          }} />
          <Legend wrapperStyle={{ fontSize: 12, color: '#94a3b8' }} formatter={(v) => (v === 'faixa' ? 'Faixa normal' : v === 'risco' ? 'Risco do modelo (%)' : 'Vibração (mm/s)')} />
          <Area yAxisId="v" dataKey="faixa" fill="#2dd4bf" fillOpacity={0.12} stroke="none" isAnimationActive={false} />
          <Line yAxisId="v" dataKey="vibracao" stroke="#f28c28" strokeWidth={2.5} dot={false} animationDuration={700} />
          <Line yAxisId="r" dataKey="risco" stroke="#f43f5e" strokeDasharray="5 4" strokeWidth={2} dot={false} connectNulls animationDuration={700} />
          {falhas.map((f) => <ReferenceLine key={f.dia} yAxisId="v" x={f.dia} stroke="#f43f5e" label={{ value: 'quebra', fill: '#f43f5e', fontSize: 11, position: 'top' }} />)}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  )
}

const CORES_DEFEITO = ['#f43f5e', '#f28c28', '#fbbf24', '#2dd4bf', '#60a5fa', '#a78bfa', '#94a3b8']

export function AnaliseLinha({ linha, det }: { linha?: Linha; det?: LinhaDetalhe }) {
  const defeitos = useMemo(() => {
    if (!det) return { dados: [] as Record<string, number | string>[], tipos: [] as string[] }
    const tipos = [...new Set(det.defeitos.map((d) => d.defeito))]
    const porSemana = new Map<string, Record<string, number | string>>()
    for (const d of det.defeitos) {
      const k = d.semana.slice(0, 10)
      const row = porSemana.get(k) ?? { semana: k }
      row[d.defeito] = d.quantidade
      porSemana.set(k, row)
    }
    return { dados: [...porSemana.values()], tipos }
  }, [det])
  return (
    <div className="card analise">
      <div className="card-topo">
        <div>
          <div className="eyebrow">Causa raiz · {linha?.linha_id}</div>
          <h3>Paradas e defeitos da linha</h3>
        </div>
        {linha && <div className="custo">custo da hora parada: <b>R$ {num(linha.custo_hora_parada_brl)}</b></div>}
      </div>
      <div className="analise-grid">
        <div>
          <div className="sub">Paradas não planejadas · últimos 28 dias (horas)</div>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={det?.paradas ?? []} layout="vertical" margin={{ left: 10, right: 20 }}>
              <XAxis type="number" tick={eixo} />
              <YAxis type="category" dataKey="motivo" width={190} tick={{ ...eixo, fontSize: 11 }} />
              <Tooltip {...tip} cursor={{ fill: '#1e2b4a' }} />
              <Bar dataKey="horas" fill="#f28c28" radius={[0, 8, 8, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div>
          <div className="sub">Defeitos de qualidade por semana (unidades)</div>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={defeitos.dados} margin={{ right: 10, left: -10 }}>
              <CartesianGrid stroke="#1e2b4a" vertical={false} />
              <XAxis dataKey="semana" tickFormatter={dataCurta} tick={eixo} />
              <YAxis tick={eixo} />
              <Tooltip {...tip} labelFormatter={(l) => `semana ${dataCurta(String(l))}`} cursor={{ fill: '#1e2b4a' }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              {defeitos.tipos.map((t, i) => <Bar key={t} dataKey={t} stackId="d" fill={CORES_DEFEITO[i % CORES_DEFEITO.length]} />)}
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  )
}
