import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, test } from 'vitest'
import Estrutura from '../src/Estrutura'
import { apontaPara, type Coluna, niveis, type Tabela, usadaPor } from '../src/esquema'

afterEach(cleanup)

const col = (name: string, resto: Partial<Coluna> = {}): Coluna => ({
  name, type: 'integer', required: false, primary_key: false, references: null, fhir: [], ...resto,
})
const tab = (name: string, alvos: string[]): Tabela => ({
  name,
  description: `Tabela ${name}.`,
  rows: 1,
  columns: [
    col(`cd_${name}`, { primary_key: true, required: true, fhir: [`X.${name}`] }),
    ...alvos.map((a) => col(`cd_${a}`, { references: { table: a, column: `cd_${a}` } })),
  ],
})
const tabelas = [
  tab('atendimento', ['paciente', 'setor']),
  tab('item', ['prescricao', 'produto']),
  tab('paciente', []),
  tab('prescricao', ['atendimento']),
  tab('produto', []),
  tab('setor', ['unidade']),
  tab('unidade', []),
]

test('quem é apontado fica à esquerda, e tabela solta encosta em quem a usa', () => {
  const mapa = niveis(tabelas)
  const nivel = (n: string) => mapa.findIndex((c) => c.includes(n))
  for (const t of tabelas) for (const alvo of apontaPara(t)) expect(nivel(alvo)).toBeLessThan(nivel(t.name))
  expect(nivel('produto')).toBe(nivel('item') - 1)
  expect(mapa.flat().sort()).toEqual(tabelas.map((t) => t.name).sort())
  expect(usadaPor(tabelas, 'atendimento')).toEqual(['prescricao'])
})

test('referência circular não trava o mapa', () => {
  expect(niveis([tab('a', ['b']), tab('b', ['a'])]).flat().sort()).toEqual(['a', 'b'])
})

test('abre na tabela mais ligada, mostra as colunas e navega pelas ligações', () => {
  const { container } = render(<Estrutura tabelas={tabelas} />)
  expect(screen.getByRole('heading', { name: 'atendimento' })).toBeTruthy()
  expect(container.querySelectorAll('.mapa-fios path')).toHaveLength(6)
  expect(container.querySelectorAll('.mapa-fios .ativo')).toHaveLength(3)
  const detalhe = screen.getByRole('region', { name: 'Colunas de atendimento' })
  expect(within(detalhe).getByText('X.atendimento')).toBeTruthy()
  fireEvent.click(within(detalhe).getAllByRole('button', { name: 'setor' })[0]!)
  expect(screen.getByRole('heading', { name: 'setor' })).toBeTruthy()
})
