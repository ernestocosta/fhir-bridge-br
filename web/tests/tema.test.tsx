import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, test } from 'vitest'
import { BotaoTema } from '../src/Tema'

afterEach(() => {
  cleanup()
  localStorage.clear()
  delete document.documentElement.dataset.tema
})

test('troca o tema e guarda a escolha', () => {
  render(<BotaoTema />)
  fireEvent.click(screen.getByRole('button', { name: 'Modo noturno' }))
  expect(document.documentElement.dataset.tema).toBe('escuro')
  expect(localStorage.getItem('tema')).toBe('escuro')
  fireEvent.click(screen.getByRole('button', { name: 'Modo claro' }))
  expect(document.documentElement.dataset.tema).toBe('claro')
})
