import { AnimatePresence, motion } from 'framer-motion'
import { Activity, AlertOctagon, Ban, Bolt, Cpu, Database, Droplets, Factory, GitBranch, Layers, PlayCircle, RotateCcw, Sparkles, Wrench, Zap } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { EqVivo, LinhaVivo, OS, Planta } from '../api'
import { brl, corSev, dec, get, num, pct, post, segundosAtras } from '../api'
import { Planta3D } from './Planta3D'

const ESTADO: Record<string, string> = { rodando: 'Rodando', parado: 'Parada', microparada: 'Microparada', manutencao: 'Em manutenção' }
const tip = { contentStyle: { background: '#0f1830', border: '1px solid #2a3a5e', borderRadius: 12, color: '#e2e8f0' }, labelStyle: { color: '#f28c28' } }

function Kpi({ icone, titulo, valor, nota, cor }: { icone: React.ReactNode; titulo: string; valor: string; nota?: string; cor?: string }) {
  return (
    <div className="kpi-vivo">
      <div className="kv-icone" style={{ color: cor }}>{icone}</div>
      <div><span>{titulo}</span><b style={{ color: cor }}>{valor}</b>{nota && <small>{nota}</small>}</div>
    </div>
  )
}

function CaminhoDado({ p }: { p: Planta }) {
  const c = p.fluxo.coletor
  const lh = p.fluxo.lakehouse
  const pl = p.fluxo.pipeline
  const atrasoBronze = segundosAtras(lh.bronze_ultimo, lh.agora)
  const atrasoGold = segundosAtras(lh.gold_ultimo, lh.agora)
  const passos = [
    { icone: <Cpu size={16} />, titulo: 'CLPs das linhas', valor: `${p.linhas.length * 4 + p.linhas.reduce((s, l) => s + l.equipamentos.length * 3, 0)} tags`, nota: 'a cada 2 s', ok: p.ativo },
    { icone: <Zap size={16} />, titulo: c.modo === 'zerobus' ? 'Zerobus Ingest' : 'Zerobus (modo local)', valor: `${dec(c.leituras_por_s, 0)} leituras/s`, nota: `${num(c.enviados)} enviadas · ${c.erros} erros`, ok: c.stream_vivo && !c.erros },
    { icone: <Database size={16} />, titulo: 'Bronze (Delta)', valor: `${num(lh.bronze_ultimo_min)} no último min`, nota: atrasoBronze != null ? `última leitura há ${atrasoBronze} s` : 'sem leituras ainda', ok: (atrasoBronze ?? 999) < 30 },
    { icone: <GitBranch size={16} />, titulo: 'Lakeflow (silver → gold)', valor: pl.estado === 'RUNNING' ? 'atualizando' : 'aguardando', nota: pl.ultima_atualizacao ? `última às ${new Date(pl.ultima_atualizacao).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}` : '—', ok: !pl.erro },
    { icone: <Layers size={16} />, titulo: 'Gold · estado das tags', valor: `${num(lh.gold_alarmes)} alarmes`, nota: atrasoGold != null ? `atualizada há ${Math.round(atrasoGold / 60)} min` : 'primeira carga em instantes', ok: atrasoGold != null && atrasoGold < 600 },
  ]
  return (
    <div className="card" data-tour="caminho-dado">
      <div className="card-topo"><div><div className="eyebrow">Caminho do dado · sem Kafka, sem VM</div><h3>Do CLP à tabela Delta em segundos</h3></div></div>
      <div className="caminho">
        {passos.map((s, i) => (
          <div key={s.titulo} className="passo">
            <div className={`passo-icone ${s.ok ? 'ok' : ''}`}>{s.icone}</div>
            <div className="passo-txt"><span>{s.titulo}</span><b>{s.valor}</b><small>{s.nota}</small></div>
            {i < passos.length - 1 && <div className="seta"><motion.i animate={{ x: [0, 18, 0] }} transition={{ repeat: Infinity, duration: 1.4, delay: i * 0.2 }} /></div>}
          </div>
        ))}
      </div>
      <div className="rodape-fonte">Tabela {c.tabela.split('.').slice(1).join('.')} · pipeline sob demanda enquanto alguém está com o app aberto</div>
    </div>
  )
}

function Serie({ eq }: { eq: EqVivo }) {
  const [dados, setDados] = useState<{ t: string; vibracao: number; temperatura: number }[]>([])
  useEffect(() => {
    let vivo = true
    const ler = () => get<typeof dados>(`/api/planta/serie?equipamento=${eq.equipamento_id}`).then((d) => vivo && setDados(d)).catch(() => {})
    ler()
    const t = setInterval(ler, 5000)
    return () => { vivo = false; clearInterval(t) }
  }, [eq.equipamento_id])
  return (
    <div className="serie-vivo">
      <div className="sub">Vibração da {eq.equipamento_id} lida da tabela bronze (médias de 10 s, últimos 5 min)</div>
      <ResponsiveContainer width="100%" height={120}>
        <LineChart data={dados.map((d) => ({ ...d, h: new Date(d.t).toLocaleTimeString('pt-BR', { minute: '2-digit', second: '2-digit' }) }))} margin={{ top: 6, right: 8, left: -18, bottom: 0 }}>
          <XAxis dataKey="h" tick={{ fill: '#8193b2', fontSize: 10 }} minTickGap={30} />
          <YAxis tick={{ fill: '#8193b2', fontSize: 10 }} domain={[0, (max: number) => Math.max(max, eq.vib_critico) * 1.1]} />
          <Tooltip {...tip} formatter={(v) => [`${dec(Number(v), 2)} mm/s`, 'vibração']} />
          <ReferenceLine y={eq.vib_alerta} stroke="#fbbf24" strokeDasharray="4 4" />
          <ReferenceLine y={eq.vib_critico} stroke="#f43f5e" strokeDasharray="4 4" />
          <Line dataKey="vibracao" stroke="#f28c28" strokeWidth={2} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
      {!dados.length && <div className="custo">Aguardando as primeiras leituras chegarem na bronze…</div>}
    </div>
  )
}

function PainelLinha({ l, p, onAtualizar, irOrdens }: { l: LinhaVivo; p: Planta; onAtualizar: () => void; irOrdens: () => void }) {
  const [gerando, setGerando] = useState<string | null>(null)
  const [nova, setNova] = useState<OS | null>(null)
  const [erro, setErro] = useState<string>()
  const pior = [...l.equipamentos].sort((a, b) => b.vib / b.vib_critico - a.vib / a.vib_critico)[0]
  useEffect(() => { setNova(null); setErro(undefined) }, [l.linha_id])
  const gerar = async (eq: string) => {
    setGerando(eq); setErro(undefined)
    try { setNova(await post<OS>('/api/os', { equipamento_id: eq })); onAtualizar() } catch (e) { setErro(String((e as Error).message)) } finally { setGerando(null) }
  }
  const aprovar = async (os: string) => {
    setGerando(os); setErro(undefined)
    try { await post(`/api/os/${os}/aprovar`); setNova(null); onAtualizar() } catch (e) { setErro(String((e as Error).message)) } finally { setGerando(null) }
  }
  const osPior = p.os_abertas[pior.equipamento_id]
  return (
    <div className="card painel-linha" data-tour="painel-linha">
      <div className="card-topo">
        <div>
          <div className="eyebrow">{l.fabrica_id === 'SOR' ? 'Fábrica Sorocaba' : 'Fábrica Manaus'} · {l.categoria}</div>
          <h3>{l.linha_nome} <span className="id-linha">{l.linha_id}</span></h3>
        </div>
        <span className="estado-chip" style={{ background: corSev(l.estado === 'parado' ? 'critico' : l.estado === 'rodando' ? l.severidade : 'alerta') + '22', color: corSev(l.estado === 'parado' ? 'critico' : l.estado === 'rodando' ? l.severidade : 'alerta') }}>
          {ESTADO[l.estado]}
        </span>
      </div>
      {l.motivo && <div className={`aviso ${l.estado === 'manutencao' ? 'manut' : ''}`}><Wrench size={15} /><span>{l.motivo}{l.estado === 'manutencao' && ` · ${l.manutencao_restante_s} s`}{l.estado === 'parado' && ` · cada hora parada custa ${brl(l.custo_hora_parada_brl)}`}</span></div>}
      <div className="mini-vivo">
        <div><span>OEE ao vivo (15 min)</span><b>{pct(l.oee)}</b><small>{pct(l.disponibilidade, 0)} · {pct(l.performance, 0)} · {pct(l.qualidade, 1)}</small></div>
        <div><span>Velocidade</span><b>{dec(l.velocidade, 0)}</b><small>de {dec(l.velocidade_nominal, 0)} un/min</small></div>
        <div><span>Refugo</span><b style={{ color: l.refugo_pct > 4 ? '#f43f5e' : l.refugo_pct > 2 ? '#fbbf24' : undefined }}>{dec(l.refugo_pct, 1)}%</b><small>lote {l.lote || '—'}</small></div>
        <div><span>Boas no turno {l.turno}</span><b>{num(l.boas_turno)}</b><small>{dec(l.potencia_kw, 0)} kW · {dec(l.agua_l_min, 0)} L/min</small></div>
      </div>
      <AnimatePresence>
        {(nova || (osPior && osPior.status === 'Proposta')) && (
          <motion.div className="os-nova" data-tour="os-proposta" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
            <div className="eyebrow">Ordem de serviço proposta · gravada no Lakebase</div>
            {nova && <p>{nova.justificativa}</p>}
            {nova && <div className="custo">Escrita por {nova.justificativa_fonte === 'deterministico' ? 'regra fixa' : nova.justificativa_fonte} · evita {brl(nova.custo_evitado_brl)} · peça: {nova.peca}</div>}
            <div className="os-acoes">
              <button className="btn-aprovar" disabled={!!gerando} onClick={() => aprovar((nova || osPior)!.os_id)}><Wrench size={15} /> {gerando ? 'Aprovando…' : 'Aprovar e gerar a ordem no SAP'}</button>
              <button className="btn-fantasma" onClick={irOrdens}>Ver todas as ordens</button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
      <div className="eqs-vivo">
        {l.equipamentos.map((e) => {
          const os = p.os_abertas[e.equipamento_id]
          return (
            <div key={e.equipamento_id} className={`eq-vivo ${e.quebrado ? 'critico' : e.severidade}`}>
              <div className="ev-topo"><b>{e.equipamento_id}</b><span>{e.equipamento_nome}</span><em>{e.quebrado ? 'QUEBRADA' : `${dec(e.vib, 2)} mm/s`}</em></div>
              <div className="barra"><div style={{ width: `${Math.min(100, (e.vib / e.vib_critico) * 75)}%`, background: corSev(e.quebrado ? 'critico' : e.severidade) }} /></div>
              <div className="ev-rodape">
                <small>normal {dec(e.vib_normal, 1)} · modelo {pct(e.prob, 0)} de quebra em 7 dias</small>
                {os ? <span className="chip-os">{os.status}{os.numero_sap ? ` · SAP ${os.numero_sap}` : ''}</span>
                  : (e.severidade !== 'normal' || e.quebrado || e.prob >= 0.4) && (
                    <button className="btn-mini" disabled={!!gerando} onClick={() => gerar(e.equipamento_id)}>
                      <Sparkles size={13} /> {gerando === e.equipamento_id ? 'Escrevendo…' : 'Gerar OS com IA'}
                    </button>
                  )}
              </div>
            </div>
          )
        })}
      </div>
      {erro && <div className="erro">{erro}</div>}
      <Serie eq={pior} />
    </div>
  )
}

export function PlantaAoVivo({ irPara }: { irPara: (aba: string, extra?: string) => void }) {
  const [p, setP] = useState<Planta>()
  const [fabrica, setFabrica] = useState('SOR')
  const [sel, setSel] = useState<string | null>(null)
  const [erro, setErro] = useState<string>()
  const ler = () => get<Planta>('/api/planta').then((d) => { setP(d); setErro(undefined) }).catch((e) => setErro(String(e.message || e)))
  useEffect(() => {
    ler()
    const t = setInterval(ler, 2000)
    return () => clearInterval(t)
  }, [])
  const cenario = async (nome: string) => { await post('/api/planta/cenario', { nome }); if (nome === 'quebra') { setFabrica('SOR'); setSel('SOR-PERF-05') } if (nome === 'lote') { setFabrica('SOR'); setSel('SOR-PERF-01') } ler() }
  if (!p || !p.carregado) return <div className="card carregando" style={{ height: 600 }}>{erro || p?.erro || 'Conectando o coletor de borda aos CLPs…'}</div>
  const linhaSel = p.linhas.find((l) => l.linha_id === sel)
  const rodando = p.linhas.filter((l) => l.estado === 'rodando').length
  const alarmes = p.linhas.reduce((s, l) => s + l.equipamentos.filter((e) => e.severidade !== 'normal').length + (l.refugo_pct > 4 ? 1 : 0), 0)
  const capTot = p.linhas.reduce((s, l) => s + l.velocidade_nominal, 0)
  const oee = p.linhas.reduce((s, l) => s + l.oee * l.velocidade_nominal, 0) / capTot
  const doFab = p.linhas.filter((l) => l.fabrica_id === fabrica)
  const c = p.cenario
  return (
    <div className="planta-pagina">
      <section className="kpis-vivo">
        <Kpi icone={<Activity size={20} />} titulo="OEE ao vivo · últimos 15 min" valor={pct(oee)} nota="ponderado pela capacidade" />
        <Kpi icone={<Factory size={20} />} titulo="Linhas rodando" valor={`${rodando} de ${p.linhas.length}`} cor={rodando < p.linhas.length ? '#fbbf24' : undefined} />
        <Kpi icone={<AlertOctagon size={20} />} titulo="Alarmes ativos" valor={String(alarmes)} cor={alarmes ? '#f43f5e' : '#2dd4bf'} />
        <Kpi icone={<Bolt size={20} />} titulo={`Potência · ${fabrica === 'SOR' ? 'Sorocaba' : 'Manaus'}`} valor={`${dec(doFab.reduce((s, l) => s + l.potencia_kw, 0), 0)} kW`} />
        <Kpi icone={<Droplets size={20} />} titulo={`Água · ${fabrica === 'SOR' ? 'Sorocaba' : 'Manaus'}`} valor={`${dec(doFab.reduce((s, l) => s + l.agua_l_min, 0), 0)} L/min`} />
      </section>
      <section className="planta-grade">
        <div className="card cena" data-tour="planta-3d">
          <div className="cena-topo">
            <div className="seg">
              {[['SOR', 'Fábrica Sorocaba (SP)'], ['MAN', 'Fábrica Manaus (AM)']].map(([id, nome]) => (
                <button key={id} className={fabrica === id ? 'sel' : ''} onClick={() => { setFabrica(id); setSel(null) }}>{nome}</button>
              ))}
            </div>
            <div className="legenda"><span><i style={{ background: '#2dd4bf' }} />normal</span><span><i style={{ background: '#fbbf24' }} />alerta</span><span><i style={{ background: '#f43f5e' }} />crítico</span><span className="hora-vivo"><b className="ponto-vivo" /> ao vivo · {p.hora}</span></div>
          </div>
          <div className="canvas-3d"><Planta3D linhas={p.linhas} fabrica={fabrica} selecionada={sel} onSelect={setSel} /></div>
          <div className="cena-dica">Clique numa linha para aproximar · arraste para girar · role para dar zoom</div>
        </div>
        <div className="coluna-dir">
          <div className="card cenarios" data-tour="cenarios">
            <div className="eyebrow">Cenários da demonstração</div>
            <div className="cen-botoes">
              <button className={c.nome === 'quebra' ? 'ativo' : ''} onClick={() => cenario('quebra')}><PlayCircle size={15} /> Rosqueadora da PERF-05 piorando</button>
              <button className={c.nome === 'lote' ? 'ativo' : ''} onClick={() => cenario('lote')}><PlayCircle size={15} /> Lote suspeito na PERF-01</button>
              <button className="fantasma" data-tour="cenario-reiniciar" onClick={() => cenario('reiniciar')}><RotateCcw size={15} /> Reiniciar</button>
            </div>
            {c.nome === 'quebra' && c.fase === 'degradando' && <div className="aviso"><AlertOctagon size={15} /><span>Vibração em <b>{dec(c.vib_rel, 2)}×</b> o normal. Quebra em cerca de <b>{c.segundos_para_quebra} s</b> se ninguém agir.</span></div>}
            {c.nome === 'quebra' && c.fase === 'quebrou' && <div className="aviso"><AlertOctagon size={15} /><span>A RSQ-PERF05 quebrou e a SOR-PERF-05 parou. Gere a OS corretiva para voltar a produzir.</span></div>}
            {c.nome === 'quebra' && (c.fase === 'evitada' || c.fase === 'resolvido') && c.evitado_brl > 0 && <div className="aviso ok"><Wrench size={15} /><span>Quebra evitada. <b>{brl(c.evitado_brl)}</b> que não viram perda.</span></div>}
            {c.nome === 'lote' && (c.fase === 'lote_suspeito' || c.fase === 'alarme') && (
              <div className="aviso"><Ban size={15} /><span>O lote VLX-2612 é da Valvex, o mesmo fornecedor do VLX-2611. <button className="link" onClick={() => irPara('rastreabilidade', 'VLX-2611')}>Ver para onde foi o VLX-2611</button></span>
                <button className="btn-mini" onClick={() => post('/api/planta/bloquear-lote').then(ler)}>Bloquear lote</button></div>
            )}
          </div>
          {linhaSel ? <PainelLinha l={linhaSel} p={p} onAtualizar={ler} irOrdens={() => irPara('ordens')} /> : (
            <div className="card lista-linhas">
              <div className="eyebrow">Linhas de {fabrica === 'SOR' ? 'Sorocaba' : 'Manaus'}</div>
              {doFab.map((l) => (
                <button key={l.linha_id} className="ll" onClick={() => setSel(l.linha_id)}>
                  <i style={{ background: corSev(l.estado === 'parado' ? 'critico' : l.severidade) }} />
                  <b>{l.linha_id}</b><span>{ESTADO[l.estado]}</span><em>{pct(l.oee, 0)}</em>
                </button>
              ))}
            </div>
          )}
        </div>
      </section>
      <section className="grade-2 b">
        <CaminhoDado p={p} />
        <div className="card eventos">
          <div className="card-topo"><div><div className="eyebrow">Eventos da planta</div><h3>O que aconteceu agora</h3></div></div>
          <div className="lista-eventos">
            {p.eventos.map((e, i) => (
              <motion.div key={e.hora + e.texto} className={`evento ${e.nivel}`} initial={i === 0 ? { opacity: 0, x: -10 } : false} animate={{ opacity: 1, x: 0 }}>
                <span>{e.hora}</span><p>{e.texto}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>
    </div>
  )
}
