import { motion } from 'framer-motion'
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Celula, EquipLinha, Linha } from '../api'
import { corOee, corRisco, dataCurta, num, pct } from '../api'

const W = 860
const H = 300
const ESTEIRA_Y = 205

function Maquina({ e, x, ativo, onClick }: { e: EquipLinha; x: number; ativo: boolean; onClick: () => void }) {
  const cor = corRisco(e.prob_falha_7d)
  const alerta = (e.prob_falha_7d ?? 0) >= 0.4
  return (
    <g transform={`translate(${x},0)`} onClick={onClick} style={{ cursor: 'pointer' }}>
      {alerta && (
        <circle cx={0} cy={120} r={62} fill="none" stroke={cor} strokeWidth={2} className="pulso" />
      )}
      <rect x={-52} y={70} width={104} height={110} rx={18} fill={ativo ? '#1e2b4a' : '#131d33'} stroke={ativo ? '#f28c28' : '#2a3a5e'} strokeWidth={ativo ? 2.5 : 1.5} />
      <rect x={-36} y={86} width={72} height={34} rx={8} fill="#0b1220" stroke="#2a3a5e" />
      <motion.rect
        x={-30} y={96} height={14} rx={4} fill={cor}
        initial={{ width: 0 }} animate={{ width: 60 * Math.max(0.06, e.prob_falha_7d ?? 0) }} transition={{ duration: 1.2 }}
      />
      <circle cx={34} cy={140} r={7} fill={cor} className={alerta ? 'piscar' : ''} />
      <text x={-38} y={145} fill="#94a3b8" fontSize={12} fontWeight={600}>{e.equipamento_id.split('-')[0]}</text>
      <text x={0} y={166} fill="#e2e8f0" fontSize={12} textAnchor="middle">{pct(e.prob_falha_7d, 0)} risco</text>
      <rect x={-8} y={180} width={16} height={18} fill="#2a3a5e" />
      <foreignObject x={-70} y={8} width={140} height={56}>
        <div className="rotulo-maquina">{e.equipamento_nome}</div>
      </foreignObject>
      {alerta && (
        <g transform="translate(0,252)">
          <rect x={-66} y={-14} width={132} height={26} rx={13} fill={cor} opacity={0.16} stroke={cor} />
          <text x={0} y={4} fill={cor} fontSize={12} fontWeight={700} textAnchor="middle">quebra em 7 dias: {pct(e.prob_falha_7d, 0)}</text>
        </g>
      )}
    </g>
  )
}

export function LinhaAoVivo({ linha, equipamentos, selecionado, onSelect, semanas }: {
  linha?: Linha; equipamentos: EquipLinha[]; selecionado?: string; onSelect: (id: string) => void; semanas: Celula[]
}) {
  const pior = semanas.reduce<Celula | undefined>((m, c) => (!m || c.oee < m.oee ? c : m), undefined)
  const passo = (W - 120) / Math.max(1, equipamentos.length - 1)
  const lenta = (linha?.oee_7d ?? 0.8) < 0.75
  return (
    <div className="card linha-ao-vivo">
      <div className="card-topo">
        <div>
          <div className="eyebrow">Linha ao vivo · gêmeo digital</div>
          <h3>{linha ? `${linha.linha_nome} · ${linha.fabrica_nome}` : 'Carregando…'}</h3>
        </div>
        <div className="legenda">
          <span><i style={{ background: '#2dd4bf' }} /> normal</span>
          <span><i style={{ background: '#fbbf24' }} /> observar</span>
          <span><i style={{ background: '#f43f5e' }} /> intervir</span>
        </div>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%">
        <defs>
          <linearGradient id="esteira" x1="0" x2="1">
            <stop offset="0" stopColor="#1f2a44" />
            <stop offset="1" stopColor="#24324f" />
          </linearGradient>
          <pattern id="rolos" width="18" height="14" patternUnits="userSpaceOnUse">
            <rect width="18" height="14" fill="url(#esteira)" />
            <line x1="9" y1="0" x2="9" y2="14" stroke="#33466d" strokeWidth="2" />
          </pattern>
        </defs>
        <rect x={10} y={ESTEIRA_Y - 7} width={W - 20} height={14} rx={7} fill="url(#rolos)" className="esteira" />
        <g className={`frascos ${lenta ? 'lenta' : ''}`}>
          {Array.from({ length: 14 }).map((_, i) => (
            <g key={i} className="frasco" style={{ animationDelay: `${-i * 0.9}s` }}>
              <rect x={0} y={ESTEIRA_Y - 30} width={14} height={22} rx={4} fill="#f28c28" opacity={0.9} />
              <rect x={3} y={ESTEIRA_Y - 37} width={8} height={7} rx={2} fill="#fde7cf" />
            </g>
          ))}
        </g>
        {equipamentos.map((e, i) => (
          <Maquina key={e.equipamento_id} e={e} x={60 + i * passo} ativo={e.equipamento_id === selecionado} onClick={() => onSelect(e.equipamento_id)} />
        ))}
      </svg>
      <div className="linha-rodape">
        <div className="mini-stats">
          <div><span>OEE 7 dias</span><b style={{ color: corOee(linha?.oee_7d ?? 0.8) }}>{pct(linha?.oee_7d)}</b></div>
          <div><span>7 dias anteriores</span><b>{pct(linha?.oee_7d_ant)}</b></div>
          <div><span>Capacidade</span><b>{num(linha?.capacidade_un_hora)} un/h</b></div>
          <div><span>Pior semana</span><b>{pior ? `${dataCurta(pior.semana)} · ${pct(pior.oee, 0)}` : '–'}</b></div>
        </div>
        <div className="spark">
          <span>OEE semanal da linha</span>
          <ResponsiveContainer width="100%" height={70}>
            <AreaChart data={semanas} margin={{ top: 6, right: 4, left: 4, bottom: 0 }}>
              <defs>
                <linearGradient id="gspark" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0" stopColor="#f28c28" stopOpacity={0.5} />
                  <stop offset="1" stopColor="#f28c28" stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis dataKey="semana" hide />
              <YAxis domain={[0.4, 1]} hide />
              <Tooltip contentStyle={{ background: '#0f1830', border: '1px solid #2a3a5e', borderRadius: 10 }} labelFormatter={(l) => `semana ${dataCurta(String(l))}`} formatter={(v: unknown) => [pct(Number(v)), 'OEE']} />
              <Area dataKey="oee" stroke="#f28c28" strokeWidth={2} fill="url(#gspark)" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  )
}
