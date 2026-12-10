import { AnimatePresence, motion } from 'framer-motion'
import { Bot, Check, ChevronDown, Database, Gauge, Loader2, MessageSquareText, Send, Sparkles, Wrench, X } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Bar, BarChart, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { OS, Sugestao } from '../api'
import { brl, corRisco, dec, get, num, pct, post } from '../api'

const eixo = { fill: '#8193b2', fontSize: 11 }
const tip = { contentStyle: { background: '#0f1830', border: '1px solid #2a3a5e', borderRadius: 12, color: '#e2e8f0' }, labelStyle: { color: '#f28c28' } }
const LINHAS = ['SOR-PERF-05', 'SOR-PERF-03', 'SOR-PERF-01', 'SOR-CAB-02', 'SOR-CORP-04', 'SOR-MAQ-06', 'MAN-OLEO-02', 'MAN-SAB-01']

// ---------------------------------------------------------------- e se
type Cen = {
  prob_quebra_linha: number; horas_paradas: number; unidades_boas: number; oee: number; custo_parada_brl: number; custo_manutencao_brl: number
  custo_refugo_brl: number; custo_total_brl: number; equipamentos: { equipamento_id: string; equipamento_nome: string; prob: number }[]
}
type Res = { atual: Cen; cenario: Cen; delta: Record<string, number>; modelo: { nome: string; versao: string | null; pronto: boolean; erro: string | null } }
type Base = { linha: { linha_nome: string; capacidade_un_hora: number; custo_hora_parada_brl: number }; equipamentos: { equipamento_id: string; equipamento_nome: string; prob_atual: number }[] }

export function PaginaWhatIf() {
  const [linha, setLinha] = useState('SOR-PERF-05')
  const [base, setBase] = useState<Base>()
  const [eq, setEq] = useState('RSQ-PERF05')
  const [vel, setVel] = useState(1)
  const [acao, setAcao] = useState('preventiva_hoje')
  const [r, setR] = useState<Res>()
  const [erro, setErro] = useState<string>()
  useEffect(() => {
    get<Base>(`/api/whatif/base?linha=${linha}`).then((b) => {
      setBase(b)
      const top = [...b.equipamentos].sort((a, c) => (c.prob_atual || 0) - (a.prob_atual || 0))[0]
      setEq(top.equipamento_id)
    }).catch(() => {})
  }, [linha])
  const [tentativa, setTentativa] = useState(0)
  useEffect(() => {
    if (!base || !base.equipamentos.some((e) => e.equipamento_id === eq)) return
    let retentar: ReturnType<typeof setTimeout>
    const t = setTimeout(() => {
      post<Res>('/api/whatif', { linha_id: linha, equipamento_id: eq, velocidade: vel, acao }).then((x) => { setR(x); setErro(undefined) }).catch((e) => {
        const msg = String(e.message)
        setErro(msg)
        if (msg.includes('carregando')) retentar = setTimeout(() => setTentativa((n) => n + 1), 4000)
      })
    }, 250)
    return () => { clearTimeout(t); clearTimeout(retentar) }
  }, [linha, eq, vel, acao, base, tentativa])
  const barras = useMemo(() => r ? r.atual.equipamentos.map((e, i) => ({ id: e.equipamento_id, 'Como está': e.prob * 100, 'Seu cenário': r.cenario.equipamentos[i].prob * 100 })) : [], [r])
  const coluna = (titulo: string, c: Cen, destaque = false) => (
    <div className={`cen-col ${destaque ? 'destaque' : ''}`}>
      <div className="eyebrow">{titulo}</div>
      <div className="gauge" style={{ ['--c' as string]: corRisco(c.prob_quebra_linha), ['--p' as string]: `${c.prob_quebra_linha * 100}%` }}>
        <div><strong>{pct(c.prob_quebra_linha, 0)}</strong><span>chance de a linha<br />quebrar em 7 dias</span></div>
      </div>
      <dl>
        <dt>Unidades boas em 7 dias</dt><dd>{num(c.unidades_boas)}</dd>
        <dt>OEE projetado</dt><dd>{pct(c.oee)}</dd>
        <dt>Horas de linha parada</dt><dd>{dec(c.horas_paradas, 1)} h</dd>
        <dt>Custo esperado</dt><dd><b>{brl(c.custo_total_brl)}</b></dd>
      </dl>
      <div className="custo">parada {brl(c.custo_parada_brl, true)} · manutenção {brl(c.custo_manutencao_brl, true)} · refugo {brl(c.custo_refugo_brl, true)}</div>
    </div>
  )
  return (
    <div className="pagina">
      <div className="pagina-topo">
        <div>
          <div className="eyebrow">Simulador com o modelo de manutenção preditiva do Unity Catalog</div>
          <h2>E se…?</h2>
        </div>
      </div>
      <div className="whatif-grade" data-tour="whatif">
        <div className="card alavancas">
          <label>Linha</label>
          <select value={linha} onChange={(e) => setLinha(e.target.value)}>{LINHAS.map((l) => <option key={l}>{l}</option>)}</select>
          <label>Equipamento da ação</label>
          <select value={eq} onChange={(e) => setEq(e.target.value)}>
            {base?.equipamentos.map((e) => <option key={e.equipamento_id} value={e.equipamento_id}>{e.equipamento_id} · {e.equipamento_nome} ({pct(e.prob_atual, 0)})</option>)}
          </select>
          <label>O que fazer com ele</label>
          <div className="seg vertical">
            {[['manter', 'Manter como está'], ['preventiva_hoje', 'Preventiva hoje, na janela da limpeza'], ['adiar_7d', 'Adiar a preventiva 7 dias']].map(([v, n]) => (
              <button key={v} className={acao === v ? 'sel' : ''} onClick={() => setAcao(v)}>{n}</button>
            ))}
          </div>
          <label>Velocidade da linha: <b>{Math.round(vel * 100)}%</b> da nominal</label>
          <input type="range" min={0.8} max={1.15} step={0.05} value={vel} onChange={(e) => setVel(Number(e.target.value))} />
          <div className="faixa"><span>80%</span><span>100%</span><span>115%</span></div>
          {r && <div className="modelo-info"><Gauge size={14} /> Probabilidades calculadas pelo <b>{r.modelo.nome}</b> (versão {r.modelo.versao}), carregado do Unity Catalog dentro do app.</div>}
        </div>
        <div className="card resultado">
          {erro && <div className="erro">{erro}</div>}
          {r && (
            <>
              <div className="cen-cols">
                {coluna('Como está', r.atual)}
                <div className="cen-delta">
                  <div><span>Unidades</span><b className={r.delta.unidades_boas >= 0 ? 'bom' : 'ruim'}>{r.delta.unidades_boas >= 0 ? '+' : ''}{num(r.delta.unidades_boas)}</b></div>
                  <div><span>Custo esperado</span><b className={r.delta.custo_total_brl <= 0 ? 'bom' : 'ruim'}>{r.delta.custo_total_brl <= 0 ? '−' : '+'}{brl(Math.abs(r.delta.custo_total_brl), true)}</b></div>
                  <div><span>Risco da linha</span><b className={r.delta.prob_quebra_linha <= 0 ? 'bom' : 'ruim'}>{r.delta.prob_quebra_linha > 0 ? '+' : ''}{dec(r.delta.prob_quebra_linha * 100, 0)} p.p.</b></div>
                </div>
                {coluna('Seu cenário', r.cenario, true)}
              </div>
              <div className="sub">Probabilidade de quebra em 7 dias por equipamento (%)</div>
              <ResponsiveContainer width="100%" height={190}>
                <BarChart data={barras}>
                  <XAxis dataKey="id" tick={eixo} />
                  <YAxis tick={eixo} domain={[0, 100]} />
                  <Tooltip {...tip} formatter={(v, n) => [`${dec(Number(v), 1)}%`, n]} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="Como está" fill="#475569" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="Seu cenário" fill="#f28c28" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- ordens de serviço
const COR_STATUS: Record<string, string> = { Proposta: '#fbbf24', 'Em execução': '#60a5fa', Concluída: '#2dd4bf', Rejeitada: '#64748b' }

export function PaginaOrdens() {
  const [d, setD] = useState<{ ordens: OS[]; sugestoes: Sugestao[]; fonte: string; erro: string | null }>()
  const [ocupado, setOcupado] = useState<string | null>(null)
  const [erro, setErro] = useState<string>()
  const ler = () => get<typeof d>('/api/os').then(setD).catch(() => {})
  useEffect(() => { ler(); const t = setInterval(ler, 4000); return () => clearInterval(t) }, [])
  const agir = async (chave: string, fn: () => Promise<unknown>) => {
    setOcupado(chave); setErro(undefined)
    try { await fn(); await ler() } catch (e) { setErro(String((e as Error).message)) } finally { setOcupado(null) }
  }
  if (!d) return <div className="card carregando" style={{ height: 400 }}>Abrindo as ordens…</div>
  return (
    <div className="pagina">
      <div className="pagina-topo">
        <div>
          <div className="eyebrow">Do alerta à ação · gravado no Lakebase (Postgres) · aprovação humana</div>
          <h2>Ordens de serviço</h2>
        </div>
        <span className="selo"><Database size={12} /> {d.fonte === 'lakebase' ? 'Lakebase · projeto manufatura-demo-ops' : `memória (${d.erro || 'Lakebase indisponível'})`}</span>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <div className="ordens-grade">
        <div className="card">
          <div className="sub">Sugestões do modelo e da telemetria ao vivo</div>
          {d.sugestoes.length ? d.sugestoes.map((s) => (
            <div key={s.equipamento_id} className="sugestao">
              <div className="ir-topo"><span className="ir-id">{s.equipamento_id}</span><span className="ir-nome">{s.equipamento_nome} · {s.linha_id}</span><span className="ir-pct" style={{ color: corRisco(s.prob_falha_7d) }}>{pct(s.prob_falha_7d, 0)}</span></div>
              <div className="custo">{s.origem} · {s.principais_fatores}</div>
              <button className="btn-mini" disabled={!!ocupado} onClick={() => agir(s.equipamento_id, () => post('/api/os', { equipamento_id: s.equipamento_id }))}>
                {ocupado === s.equipamento_id ? <><Loader2 size={13} className="gira" /> Escrevendo a justificativa…</> : <><Sparkles size={13} /> Gerar OS com IA</>}
              </button>
            </div>
          )) : <div className="custo">Nenhuma sugestão pendente.</div>}
        </div>
        <div className="lista-os">
          <AnimatePresence>
            {d.ordens.map((o) => (
              <motion.div key={o.os_id} layout initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="card os-card">
                <div className="os-topo">
                  <b>{o.os_id}</b>
                  <span className="status" style={{ background: COR_STATUS[o.status] + '22', color: COR_STATUS[o.status] }}>{o.status}</span>
                  {o.numero_sap && <span className="chip">SAP PM {o.numero_sap}</span>}
                  <span className={`prio ${o.prioridade === 'Urgente' ? 'urgente' : ''}`}>{o.prioridade}</span>
                </div>
                <h3>{o.tipo} · {o.equipamento_id} <small>{o.linha_id}</small></h3>
                <p className="justif">{o.justificativa}</p>
                <div className="os-meta">
                  <span><Bot size={12} /> {o.justificativa_fonte === 'deterministico' ? 'texto de regra fixa' : `escrita por ${o.justificativa_fonte}`}</span>
                  <span><Wrench size={12} /> {o.peca}</span>
                  <span>{o.responsavel}</span>
                  {!!o.custo_evitado_brl && <span className="evita">evita {brl(o.custo_evitado_brl)}</span>}
                </div>
                <div className="linha-tempo">{[...o.eventos].reverse().map((e, i) => (
                  <span key={i}><Check size={11} /> {e.evento} · {new Date(e.ts).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}{e.usuario ? ` · ${e.usuario}` : ''}</span>
                ))}</div>
                {o.status === 'Proposta' && (
                  <div className="os-acoes">
                    <button className="btn-aprovar" disabled={!!ocupado} onClick={() => agir(o.os_id, () => post(`/api/os/${o.os_id}/aprovar`))}><Check size={15} /> {ocupado === o.os_id ? 'Aprovando…' : 'Aprovar e gerar no SAP'}</button>
                    <button className="btn-fantasma" disabled={!!ocupado} onClick={() => agir(o.os_id + 'r', () => post(`/api/os/${o.os_id}/rejeitar`, { motivo: 'Rejeitada pelo supervisor' }))}><X size={14} /> Rejeitar</button>
                  </div>
                )}
              </motion.div>
            ))}
          </AnimatePresence>
          {!d.ordens.length && <div className="card carregando" style={{ height: 160 }}>Nenhuma ordem ainda. Gere a primeira a partir de uma sugestão.</div>}
        </div>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- Genie dentro do app
type Msg = { pergunta: string; status: string; texto?: string | null; sql?: string | null; colunas?: string[]; linhas?: (string | null)[][]; sugestoes?: string[] }
const SUGESTOES = ['Onde estou perdendo mais dinheiro nas últimas 4 semanas?', 'Para onde foram os produtos do lote VLX-2611?', 'Quais equipamentos estão em alarme agora?', 'Qual linha gasta mais energia por mil unidades?']

function md(t: string) {
  return t.split('\n').map((linha, i) => {
    const html = linha.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/^- /, '• ')
    return <p key={i} dangerouslySetInnerHTML={{ __html: html || '&nbsp;' }} />
  })
}

function fmtCel(v: string | null) {
  if (v == null) return '–'
  const n = Number(v)
  if (v !== '' && !isNaN(n)) return Math.abs(n) >= 100 ? Math.round(n).toLocaleString('pt-BR') : n.toLocaleString('pt-BR', { maximumFractionDigits: 3 })
  return v.length > 10 && /^\d{4}-\d\d-\d\d/.test(v) ? v.slice(0, 10) : v
}

export function GenieGaveta({ aberto, onFechar, identidade, perguntaPronta }: { aberto: boolean; onFechar: () => void; identidade: string; perguntaPronta?: string }) {
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [texto, setTexto] = useState('')
  const [conversa, setConversa] = useState<string | null>(null)
  const [sqlAberto, setSqlAberto] = useState<number | null>(null)
  const fim = useRef<HTMLDivElement>(null)
  useEffect(() => { if (perguntaPronta) setTexto(perguntaPronta) }, [perguntaPronta])
  useEffect(() => { fim.current?.scrollIntoView({ behavior: 'smooth' }) }, [msgs])
  const perguntar = async (q: string) => {
    if (!q.trim()) return
    setTexto('')
    const i = msgs.length
    setMsgs((m) => [...m, { pergunta: q, status: 'ENVIANDO' }])
    try {
      const r = await post<{ conversa: string; mensagem: string }>('/api/genie', { pergunta: q, conversa })
      setConversa(r.conversa)
      for (let k = 0; k < 60; k++) {
        await new Promise((ok) => setTimeout(ok, 2000))
        const s = await get<Msg>(`/api/genie/${r.conversa}/${r.mensagem}`)
        setMsgs((m) => m.map((x, j) => (j === i ? { ...x, ...s, pergunta: q } : x)))
        if (['COMPLETED', 'FAILED', 'CANCELLED'].includes(s.status)) break
      }
    } catch (e) {
      setMsgs((m) => m.map((x, j) => (j === i ? { ...x, status: 'FAILED', texto: String((e as Error).message) } : x)))
    }
  }
  return (
    <AnimatePresence>
      {aberto && (
        <motion.aside className="gaveta" data-tour="genie-gaveta" initial={{ x: 520 }} animate={{ x: 0 }} exit={{ x: 520 }} transition={{ type: 'spring', damping: 26, stiffness: 240 }}>
          <div className="gaveta-topo">
            <div><div className="eyebrow">Genie dentro do app</div><h3><MessageSquareText size={18} /> Pergunte sobre a fábrica</h3>
              <small>{identidade === 'usuario' ? 'Responde com as suas permissões no Unity Catalog' : 'Responde com as permissões do app'}</small></div>
            <button className="btn-fantasma" onClick={onFechar}><X size={15} /></button>
          </div>
          <div className="gaveta-corpo">
            {!msgs.length && (
              <div className="sugestoes-genie">
                {SUGESTOES.map((s) => <button key={s} onClick={() => perguntar(s)}>{s}</button>)}
              </div>
            )}
            {msgs.map((m, i) => (
              <div key={i} className="troca">
                <div className="pergunta">{m.pergunta}</div>
                <div className="resposta">
                  {!['COMPLETED', 'FAILED', 'CANCELLED'].includes(m.status) && <div className="pensando"><Loader2 size={14} className="gira" /> {m.status === 'EXECUTING_QUERY' ? 'Rodando o SQL no warehouse…' : 'Pensando…'}</div>}
                  {m.texto && <div className="texto-genie">{md(m.texto)}</div>}
                  {!!m.colunas?.length && (
                    <div className="tabela-genie"><table className="tabela">
                      <thead><tr>{m.colunas.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                      <tbody>{m.linhas?.slice(0, 12).map((r, k) => <tr key={k}>{r.map((v, j) => <td key={j}>{fmtCel(v)}</td>)}</tr>)}</tbody>
                    </table></div>
                  )}
                  {m.sql && (
                    <>
                      <button className="link" onClick={() => setSqlAberto(sqlAberto === i ? null : i)}><ChevronDown size={13} /> {sqlAberto === i ? 'Esconder' : 'Ver'} o SQL que o Genie escreveu</button>
                      {sqlAberto === i && <pre className="sql">{m.sql}</pre>}
                    </>
                  )}
                  {!!m.sugestoes?.length && i === msgs.length - 1 && <div className="sugestoes-genie mini">{m.sugestoes.map((s) => <button key={s} onClick={() => perguntar(s)}>{s}</button>)}</div>}
                </div>
              </div>
            ))}
            <div ref={fim} />
          </div>
          <form className="gaveta-entrada" data-tour="genie-pergunta" onSubmit={(e) => { e.preventDefault(); perguntar(texto) }}>
            <input value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Pergunte em português…" />
            <button type="submit" disabled={!texto.trim()}><Send size={16} /></button>
          </form>
        </motion.aside>
      )}
    </AnimatePresence>
  )
}
