import type { Passo } from './components/Roteiro'

// O Ato 1 do docs/roteiro.md, na ordem da apresentação. Os alvos são os `data-tour` das telas.
export const PASSOS: Passo[] = [
  {
    aba: 'planta', alvos: ['planta-3d'], tipo: 'leitura', tempo: '1 min 30 s', titulo: 'Planta ao vivo em 3D',
    fala: 'Isso aqui não é um vídeo: cada máquina das linhas de Sorocaba manda vibração, temperatura e estado a cada 2 segundos, direto para uma tabela Delta.',
  },
  {
    aba: 'planta', alvos: ['caminho-dado'], tipo: 'leitura', tempo: '1 min', titulo: 'Zerobus → Bronze → Lakeflow → Gold',
    fala: 'Do CLP à tabela Delta em segundos, sem Kafka e sem VM. O Lakeflow tira as leituras duplicadas e mantém o estado e os alarmes de cada tag na gold.',
  },
  {
    aba: 'torre', alvos: ['heatmap'], tipo: 'leitura', tempo: '1 min 30 s', titulo: 'Torre de controle: OEE e o outlier SOR-PERF-03',
    fala: 'OEE semanal por linha, lido da metric view oficial. O outlier salta aos olhos: a SOR-PERF-03 caiu para 59,4% na semana de 09/11.',
  },
  {
    aba: 'torre', alvos: ['lista-risco'], tipo: 'leitura', tempo: '45 s', titulo: 'Risco de quebra em 7 dias',
    fala: 'O modelo de manutenção preditiva, registrado no Unity Catalog, marca a rosqueadora da SOR-PERF-05 com 99% de risco de quebra. É ela que vamos salvar daqui a pouco.',
  },
  {
    aba: 'perdas', alvos: ['perdas-resumo'], tipo: 'leitura', tempo: '1 min', titulo: 'Perdas em R$',
    fala: 'As seis grandes perdas viram dinheiro e reconciliam com o OEE oficial. A conversa muda de “pontos de OEE” para reais.',
  },
  {
    aba: 'rastreabilidade', extra: 'VLX-2611', alvos: ['rast-lote'], tipo: 'leitura', tempo: '1 min', titulo: 'Rastreabilidade do lote VLX-2611',
    fala: 'Do lote de válvulas do fornecedor até o pedido: o que ficou em quarentena na fábrica e o que já foi expedido. Recall seletivo, não da semana inteira.',
  },
  {
    aba: 'utilidades', alvos: ['util-resumo'], tipo: 'leitura', tempo: '45 s', titulo: 'Energia e água',
    fala: 'kWh e litros por mil unidades boas, contra a meta. O que passou da meta já aparece em reais.',
  },
  {
    aba: 'whatif', alvos: ['whatif'], tipo: 'leitura', tempo: '1 min', titulo: 'E se…?',
    fala: 'Mexa na velocidade e na ação preventiva: quem calcula a probabilidade é o modelo do Unity Catalog (alias champion), carregado dentro do app. É simulação: nada é gravado.',
  },
  {
    aba: 'planta', alvos: ['genie-pergunta', 'genie-gaveta'], tipo: 'leitura', tempo: '1 min', titulo: 'Pergunte ao Genie',
    pergunta: 'Onde estou perdendo mais dinheiro nas últimas 4 semanas?',
    fala: 'O Genie responde dentro do app, em português, com as permissões do Unity Catalog. A pergunta já está digitada.',
    acao: 'Para enviar, clique na seta da gaveta.',
  },
  {
    aba: 'planta', alvos: ['cenarios'], tipo: 'escrita', tempo: '1 min 30 s', titulo: 'Quebra da rosqueadora da SOR-PERF-05',
    fala: 'O modelo já marcava 99% de risco. Veja a vibração subir, o alarme aparecer e a sugestão de ordem de serviço.',
    acao: 'Clique em “Rosqueadora da PERF-05 piorando” e depois em “Gerar OS com IA” na RSQ-PERF05.',
  },
  {
    aba: 'planta', alvos: ['os-proposta', 'painel-linha'], tipo: 'escrita', tempo: '1 min', titulo: 'Aprovar a ordem de serviço',
    fala: 'A IA escreveu a justificativa com o custo evitado. O alarme vira ordem aprovada no Lakebase, com número SAP (simulado), quem aprovou e quando.',
    acao: 'Clique em “Aprovar e gerar a ordem no SAP”.',
  },
  {
    aba: 'planta', alvos: ['genie-one'], tipo: 'leitura', tempo: '15 s', titulo: 'Próximo ato: Genie One',
    fala: 'Daqui seguimos para o Genie One: em português e sem Genie Agent pronto, ele investiga a queda da SOR-PERF-03 em cima das mesmas tabelas.',
  },
  {
    aba: 'planta', alvos: ['cenario-reiniciar'], tipo: 'escrita', tempo: '15 s', titulo: 'Reiniciar a demonstração',
    fala: 'Volta a planta ao estado de hoje e limpa as ordens de serviço desta apresentação.',
    acao: 'Clique em “Reiniciar” quando terminar.',
  },
]
