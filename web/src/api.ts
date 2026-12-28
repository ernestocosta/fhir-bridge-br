import { useCallback, useEffect, useState } from 'react'
import type { Mapeamento } from './tipos'

const guardados = new Map<string, Mapeamento>()

async function buscar(registro: string, signal: AbortSignal): Promise<Mapeamento> {
  const pronto = guardados.get(registro)
  if (pronto) return pronto
  const r = await fetch(`/api/mapping/${registro}`, { signal })
  if (!r.ok) throw new Error(r.status === 404 ? 'nao-encontrado' : r.status === 429 ? 'muitos-pedidos' : 'falha')
  const corpo = (await r.json()) as Mapeamento
  guardados.set(registro, corpo)
  return corpo
}

const MENSAGENS: Record<string, string> = {
  'nao-encontrado': 'Este registro não está no banco. Carregue os dados sintéticos e tente de novo.',
  'muitos-pedidos': 'Muitos pedidos em pouco tempo. Espere um minuto e tente de novo.',
}
const SEM_API = 'A API não respondeu. Confira se ela está no ar e tente de novo.'

/** Enquanto o próximo registro carrega, o anterior continua na tela. */
export function useMapeamento(registro: string) {
  const [dados, setDados] = useState<Mapeamento | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [tentativa, setTentativa] = useState(0)

  useEffect(() => {
    const controle = new AbortController()
    setErro(null)
    buscar(registro, controle.signal)
      .then((m) => !controle.signal.aborted && setDados(m))
      .catch((e: unknown) => {
        if (controle.signal.aborted) return
        setDados(null)
        setErro((e instanceof Error && MENSAGENS[e.message]) || SEM_API)
      })
    return () => controle.abort()
  }, [registro, tentativa])

  return { dados, erro, repetir: useCallback(() => setTentativa((n) => n + 1), []) }
}
