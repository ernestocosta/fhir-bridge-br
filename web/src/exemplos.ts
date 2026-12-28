/** Registros do seed padrão (20261130). api/tests/integration/test_links.py garante que eles existem. */
export interface Exemplo {
  nome: string
  ancora: string
  registro: string
  /** Coluna que começa selecionada. */
  foco: string
}

export const EXEMPLOS: Exemplo[] = [
  { nome: 'Paciente', ancora: 'paciente', registro: 'Patient/100270', foco: 'NM_PACIENTE' },
  { nome: 'Internação', ancora: 'internacao', registro: 'Encounter/4000667', foco: 'DT_ATENDIMENTO' },
  { nome: 'Diagnóstico', ancora: 'diagnostico', registro: 'Condition/7000077', foco: 'CD_CID' },
  { nome: 'Pressão arterial', ancora: 'pressao', registro: 'Observation/sv-8001420', foco: 'VL_SINAL' },
  { nome: 'Prescrição', ancora: 'prescricao', registro: 'MedicationRequest/6502459', foco: 'QT_DOSE' },
  { nome: 'Cadastro com erro', ancora: 'erro', registro: 'Patient/100492', foco: 'NR_CPF' },
]

export function indiceDaAncora(hash: string): number {
  const i = EXEMPLOS.findIndex((e) => `#${e.ancora}` === hash)
  return i < 0 ? 0 : i
}
