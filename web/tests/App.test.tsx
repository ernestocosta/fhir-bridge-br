import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { App } from '../src/App'
import { paciente } from './dados'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  location.hash = ''
})

const responder = (status: number, corpo: unknown = {}) => new Response(JSON.stringify(corpo), { status })

test('avisa quando a API falha e carrega ao tentar de novo', async () => {
  location.hash = '#erro'
  const busca = vi.fn().mockResolvedValueOnce(responder(500)).mockResolvedValue(responder(200, paciente))
  vi.stubGlobal('fetch', busca)
  render(<App />)
  expect((await screen.findByRole('alert')).textContent).toContain('A API não respondeu')
  fireEvent.click(screen.getByRole('button', { name: 'Tentar de novo' }))
  await screen.findByRole('heading', { name: 'No banco do hospital' })
})

test('começa no campo do exemplo, troca ao clicar e mostra o JSON marcado', async () => {
  location.hash = '#erro'
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responder(200, paciente)))
  const { container } = render(<App />)
  const faixa = await screen.findByRole('region', { name: 'O que mudou neste campo' })
  expect(within(faixa).getByText('não enviado')).toBeTruthy()
  // um fio por par, já na primeira montagem: 2 do nome, 1 do prontuário e 1 do CPF recusado
  expect(container.querySelectorAll('.fios path')).toHaveLength(4)
  expect(container.querySelectorAll('.fios .ativo')).toHaveLength(1)

  fireEvent.click(screen.getByRole('button', { name: /^NM_PACIENTE/ }))
  await waitFor(() => expect(within(faixa).getByText('Benjamin | Castro')).toBeTruthy())
  expect(container.querySelectorAll('.linha[aria-pressed="true"]')).toHaveLength(3)

  fireEvent.click(screen.getByRole('button', { name: 'JSON' }))
  expect(container.querySelectorAll('.json .marcada').length).toBeGreaterThan(0)
})

test('rodapé leva ao autor, ao código e à documentação', () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responder(200, paciente)))
  render(<App />)
  const rodape = within(screen.getByRole('contentinfo'))
  expect(rodape.getByText('Feito por Ernesto Costa')).toBeTruthy()
  expect(rodape.getAllByRole('link').map((a) => a.getAttribute('href'))).toEqual([
    'https://linkedin.com/in/ernestobritocosta',
    'https://github.com/ernestocosta/fhir-bridge-br',
    '/docs',
  ])
})
