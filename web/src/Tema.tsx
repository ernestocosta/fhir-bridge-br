import { useEffect, useState } from 'react'

type Tema = 'claro' | 'escuro'

const salvo = (): string | null => {
  try {
    return localStorage.getItem('tema')
  } catch {
    return null
  }
}

/** Segue o sistema até a pessoa escolher; a escolha fica guardada neste navegador. */
export function BotaoTema() {
  const [tema, setTema] = useState<Tema>(() => (document.documentElement.dataset.tema === 'escuro' ? 'escuro' : 'claro'))

  useEffect(() => {
    document.documentElement.dataset.tema = tema
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', tema === 'escuro' ? '#14171b' : '#2b2f36')
  }, [tema])

  useEffect(() => {
    if (typeof matchMedia === 'undefined') return
    const sistema = matchMedia('(prefers-color-scheme: dark)')
    const seguir = () => {
      if (!salvo()) setTema(sistema.matches ? 'escuro' : 'claro')
    }
    sistema.addEventListener('change', seguir)
    return () => sistema.removeEventListener('change', seguir)
  }, [])

  const outro: Tema = tema === 'escuro' ? 'claro' : 'escuro'
  const trocar = () => {
    try {
      localStorage.setItem('tema', outro)
    } catch {
      // sem armazenamento, a escolha vale só para esta visita
    }
    setTema(outro)
  }

  return (
    <button type="button" className="tema" onClick={trocar}>
      <svg viewBox="0 0 20 20" aria-hidden="true">
        {outro === 'escuro' ? (
          <path d="M16.5 12.2A7 7 0 0 1 7.8 3.5a7 7 0 1 0 8.7 8.7Z" />
        ) : (
          <path d="M10 6.5a3.5 3.5 0 1 1 0 7 3.5 3.5 0 0 1 0-7ZM10 1.5v2M10 16.5v2M1.5 10h2M16.5 10h2M4 4l1.4 1.4M14.6 14.6 16 16M16 4l-1.4 1.4M5.4 14.6 4 16" />
        )}
      </svg>
      Modo {outro === 'escuro' ? 'noturno' : 'claro'}
    </button>
  )
}
