import type { SearchDocument } from './types'

export const demoDocuments: SearchDocument[] = [
  {
    id: 'demo-1', document_type: 'Acórdão', process_number: '100XXXX-42.2023.8.26.0100',
    case_class: 'Apelação Cível', judging_body: '31ª Câmara de Direito Privado',
    decision_date: '2025-04-29', publication_date: '2025-05-05', judge: 'Paulo Ayrosa', score: 8.72,
    summary: 'RESPONSABILIDADE CIVIL – Indenização por danos morais – Falha na prestação do serviço demonstrada – Sentença mantida.',
    llm_summary: 'A controvérsia trata da responsabilidade civil por falha na prestação de serviço. O tribunal reconheceu o dano moral e manteve a indenização, por considerá-la proporcional às circunstâncias do caso.',
    snippet: 'A configuração do dano moral decorre da violação que ultrapassa o mero aborrecimento. Indenização fixada com observância aos princípios da razoabilidade e proporcionalidade.',
    full_text: 'Vistos, relatados e discutidos estes autos de Apelação Cível.\n\nA controvérsia recursal consiste em definir a responsabilidade da parte ré e a adequação do valor arbitrado a título de indenização por danos morais.\n\nA prova documental produzida demonstra a falha na prestação do serviço. O valor fixado atende às circunstâncias do caso, sem implicar enriquecimento sem causa.\n\nNega-se provimento ao recurso.',
    content_markdown: '## VOTO\n\nA controvérsia recursal consiste em definir a responsabilidade da parte ré e a adequação do valor arbitrado a título de indenização por danos morais.\n\nA prova documental produzida demonstra a falha na prestação do serviço.\n\n**Dispositivo:** nega-se provimento ao recurso.',
  },
  {
    id: 'demo-2', document_type: 'Decisão Monocrática', process_number: '221XXXX-18.2024.8.26.0000',
    case_class: 'Agravo de Instrumento', judging_body: '12ª Câmara de Direito Público',
    decision_date: '2025-03-18', publication_date: '2025-03-21', judge: 'Souza Meirelles', score: 7.96,
    summary: 'TUTELA DE URGÊNCIA – Plano de saúde – Negativa de cobertura – Presença dos requisitos legais.',
    llm_summary: 'A decisão examina a negativa de cobertura de tratamento por plano de saúde. Reconhecidos a probabilidade do direito e o risco de dano, foi determinada a cobertura do procedimento prescrito.',
    snippet: 'Presentes a probabilidade do direito e o perigo de dano, defere-se a tutela para determinar a cobertura do tratamento prescrito pelo médico assistente.',
    full_text: 'Trata-se de agravo de instrumento interposto contra decisão que indeferiu a tutela de urgência.\n\nEm análise sumária, a indicação do médico assistente e a urgência clínica evidenciam os requisitos do artigo 300 do Código de Processo Civil.\n\nDefiro o efeito ativo, nos termos da fundamentação.',
    content_markdown: '## DECISÃO\n\nTrata-se de agravo de instrumento contra o indeferimento da tutela de urgência.\n\nA indicação médica e a urgência clínica evidenciam os requisitos do artigo 300 do Código de Processo Civil.\n\n**Dispositivo:** defere-se o efeito ativo.',
  },
  {
    id: 'demo-3', document_type: 'Acórdão', process_number: '101XXXX-09.2022.8.26.0562',
    case_class: 'Recurso Inominado Cível', judging_body: '2ª Turma Cível',
    decision_date: '2024-11-07', publication_date: '2024-11-12', judge: 'Maria do Carmo Honório', score: 6.41,
    summary: 'CONSUMIDOR – Cobrança indevida – Repetição do indébito – Dano moral não configurado.',
    snippet: 'A cobrança foi cancelada administrativamente e não houve inscrição em cadastro restritivo. Ausente repercussão relevante sobre direito da personalidade.',
    full_text: 'Dispensado o relatório.\n\nA cobrança indevida, isoladamente considerada, não configura dano moral quando prontamente solucionada e ausentes consequências excepcionais.\n\nRecurso parcialmente provido apenas para reconhecer a repetição do indébito.',
    content_markdown: '## FUNDAMENTAÇÃO\n\nA cobrança indevida, isoladamente considerada, não configura dano moral quando prontamente solucionada e ausentes consequências excepcionais.\n\n**Dispositivo:** recurso parcialmente provido apenas para reconhecer a repetição do indébito.',
  },
]
