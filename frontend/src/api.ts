export type Kpis = {
  hoje: string
  oee_7d: number
  oee_7d_ant: number
  boas_7d: number
  boas_7d_ant: number
  refugo_7d: number
  horas_7d: number
  horas_7d_ant: number
  risco: { alto: number; medio: number; total: number }
}
export type Celula = { linha_id: string; semana: string; oee: number; disponibilidade: number; performance: number; qualidade: number; minutos_parados: number }
export type Linha = {
  linha_id: string; linha_nome: string; categoria: string; capacidade_un_hora: number; custo_hora_parada_brl: number
  fabrica_nome: string; cidade: string; uf: string; oee_7d: number; oee_7d_ant: number; risco_max: number; equipamento_risco: string
}
export type Risco = {
  equipamento_id: string; linha_id: string; equipamento_nome: string; prob_falha_7d: number; nivel_risco: string
  principais_fatores: string; acao_recomendada: string; tipo: string; fabricante: string
}
export type EquipLinha = { equipamento_id: string; equipamento_nome: string; tipo: string; prob_falha_7d: number; nivel_risco: string }
export type Ponto = { dia: string; vibracao: number; temperatura: number; torque_desvio: number; prob_falha_7d: number | null }
export type Equipamento = {
  info: Risco & { vibracao_normal_mm_s: number; dias_desde_manutencao: number; modelo: string; versao_modelo: string }
  serie: Ponto[]
  falhas: { dia: string; causa: string; duracao_min: number }[]
  os: { data_abertura: string; tipo_manutencao: string; status: string; descricao: string }[]
}
export type LinhaDetalhe = {
  paradas: { motivo: string; horas: number; ocorrencias: number }[]
  defeitos: { semana: string; defeito: string; quantidade: number }[]
}

export type EqVivo = {
  equipamento_id: string; equipamento_nome: string; tipo: string; vib: number; vib_normal: number; vib_alerta: number; vib_critico: number
  temp: number; temp_normal: number; estado: number; quebrado: boolean; severidade: Severidade; prob: number
}
export type Severidade = 'normal' | 'alerta' | 'critico'
export type LinhaVivo = {
  linha_id: string; linha_nome: string; fabrica_id: string; categoria: string; estado: 'rodando' | 'parado' | 'microparada' | 'manutencao'
  motivo: string | null; severidade: Severidade; lote: string | null; velocidade: number; velocidade_nominal: number; refugo_pct: number
  potencia_kw: number; agua_l_min: number; custo_hora_parada_brl: number; oee: number; disponibilidade: number; performance: number; qualidade: number
  boas_turno: number; refugo_turno: number; turno: string; parado_ha_s: number; manutencao_restante_s: number; equipamentos: EqVivo[]
}
export type Planta = {
  hora: string; ativo: boolean; carregado: boolean; erro: string | null
  cenario: { nome: string; fase: string | null; evitado_brl: number; vib_rel?: number; segundos_para_quebra?: number }
  linhas: LinhaVivo[]
  eventos: { hora: string; nivel: string; linha: string | null; texto: string }[]
  os_abertas: Record<string, { os_id: string; status: string; numero_sap: string | null }>
  fluxo: {
    coletor: { modo: string; tabela: string; enviados: number; acks: number; erros: number; fila: number; leituras_por_s: number; latencia_envio_ms: number | null; stream_vivo: boolean; ultimo_erro: string | null }
    lakehouse: { bronze_ultimo_min?: number; bronze_ultimo?: string; silver_linhas?: number; gold_ultimo?: string | null; gold_alarmes?: number; agora?: string; erro?: string }
    pipeline: { estado: string | null; ultima_atualizacao: string | null; ultimo_status?: string; erro: string | null }
  }
}
export type OS = {
  os_id: string; numero_sap: string | null; equipamento_id: string; linha_id: string; origem: string; tipo: string; prioridade: string; acao: string
  peca: string | null; responsavel: string | null; prazo: string | null; prob_falha_7d: number | null; custo_estimado_brl: number | null
  custo_evitado_brl: number | null; justificativa: string | null; justificativa_fonte: string | null; status: string; criado_em: string
  criado_por: string | null; aprovado_por: string | null; aprovado_em: string | null; concluido_em: string | null
  eventos: { ts: string; usuario: string | null; evento: string; detalhe: string | null }[]
}
export type Sugestao = {
  equipamento_id: string; equipamento_nome: string; linha_id: string; prob_falha_7d: number; nivel_risco: string; principais_fatores: string
  acao_recomendada: string; origem: string; vib: number | null; severidade: Severidade | null; quebrado: boolean | null
}

export async function get<T>(rota: string): Promise<T> {
  const r = await fetch(rota)
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).erro || r.statusText)
  return r.json()
}

export async function post<T>(rota: string, corpo: unknown = {}): Promise<T> {
  const r = await fetch(rota, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(corpo) })
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).erro || r.statusText)
  return r.json()
}

export const brl = (x: number | null | undefined, compacto = false) => {
  if (x == null) return '–'
  if (compacto && Math.abs(x) >= 1e6) return `R$ ${(x / 1e6).toFixed(1).replace('.', ',')} mi`
  if (compacto && Math.abs(x) >= 1e3) return `R$ ${Math.round(x / 1e3).toLocaleString('pt-BR')} mil`
  return `R$ ${Math.round(x).toLocaleString('pt-BR')}`
}
export const dec = (x: number | null | undefined, casas = 1) => (x == null ? '–' : x.toFixed(casas).replace('.', ','))
export const corSev = (s: string | null | undefined) => (s === 'critico' ? '#f43f5e' : s === 'alerta' ? '#fbbf24' : '#2dd4bf')
export const segundosAtras = (iso?: string | null, agora?: string) => {
  if (!iso) return null
  const ref = agora ? new Date(agora).getTime() : Date.now()
  return Math.max(0, Math.round((ref - new Date(iso).getTime()) / 1000))
}

export const pct = (x: number | null | undefined, casas = 1) =>
  x == null ? '–' : `${(x * 100).toFixed(casas).replace('.', ',')}%`
export const num = (x: number | null | undefined) => (x == null ? '–' : Math.round(x).toLocaleString('pt-BR'))
export const dataCurta = (s: string) => {
  const [, m, d] = s.slice(0, 10).split('-')
  return `${d}/${m}`
}
export const corOee = (x: number) => (x < 0.62 ? '#f43f5e' : x < 0.74 ? '#fb923c' : x < 0.8 ? '#fbbf24' : '#2dd4bf')
export const corRisco = (p: number | null | undefined) => (p == null ? '#64748b' : p >= 0.8 ? '#f43f5e' : p >= 0.4 ? '#fbbf24' : '#2dd4bf')
