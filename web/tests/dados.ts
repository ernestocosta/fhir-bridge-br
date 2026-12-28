import type { Mapeamento } from '../src/tipos'

export const paciente: Mapeamento = {
  resourceType: 'Patient',
  id: '100492',
  source_rows: [
    {
      table: 'ERP.PACIENTE',
      row: { CD_PACIENTE: 100492, NM_PACIENTE: 'BENJAMIN CASTRO', NR_CPF: '00000000000', NM_MAE: null, SN_OBITO: 'N' },
    },
  ],
  fhir_resource: {
    resourceType: 'Patient',
    identifier: [{ value: '100492' }],
    name: [{ family: 'Castro', given: ['Benjamin'] }],
  },
  links: [
    { source: [{ row: 0, column: 'NM_PACIENTE' }], target: ['name[0].given', 'name[0].family'], why: 'Separa.', refused: null },
    { source: [{ row: 0, column: 'CD_PACIENTE' }], target: ['identifier[0].value'], why: 'Prontuário.', refused: null },
    { source: [{ row: 0, column: 'NR_CPF' }], target: [], why: 'Não passou.', refused: 'identifier' },
  ],
}
