import { expect, test } from 'vitest'
import { indiceDaAncora } from '../src/exemplos'
import { antes, depois, indiceDoFoco, linhasJson, organizar, pertence, semIndices, valorEm } from '../src/mapa'
import { paciente } from './dados'

test('lê o valor pelo caminho e devolve undefined quando não existe', () => {
  expect(valorEm(paciente.fhir_resource, 'name[0].family')).toBe('Castro')
  expect(valorEm(paciente.fhir_resource, 'name[3].family.x')).toBeUndefined()
  expect(semIndices('name[0].given')).toBe('name.given')
})

test('monta o antes e o depois, inclusive do valor recusado', () => {
  expect(antes(paciente, paciente.links[0]!)).toBe('BENJAMIN CASTRO')
  expect(depois(paciente, paciente.links[0]!)).toBe('Benjamin | Castro')
  expect(depois(paciente, paciente.links[2]!)).toBe('não enviado')
})

test('organiza na ordem do banco e separa vazias das sem par', () => {
  const o = organizar(paciente)
  expect(o.ordem).toEqual([1, 0, 2])
  expect(o.vazias).toEqual(['NM_MAE'])
  expect(o.semPar).toEqual(['SN_OBITO'])
  expect(indiceDoFoco(paciente, 'NR_CPF')).toBe(2)
  expect(indiceDoFoco(paciente, 'NAO_EXISTE')).toBe(0)
})

test('as linhas do JSON remontam o recurso', () => {
  const linhas = linhasJson(paciente.fhir_resource)
  const junto = linhas.map((l) => (l.chave === null ? '' : `"${l.chave}":`) + l.valor).join('')
  expect(JSON.parse(junto)).toEqual(paciente.fhir_resource)
  expect(linhas.filter((l) => pertence(l.caminho, 'name[0].given'))).toHaveLength(3)
})

test('âncora desconhecida abre o primeiro exemplo', () => {
  expect(indiceDaAncora('#erro')).toBe(5)
  expect(indiceDaAncora('#xyz')).toBe(0)
})
