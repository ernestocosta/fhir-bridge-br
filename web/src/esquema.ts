import { useCallback, useEffect, useState } from 'react'

export interface Coluna {
  name: string
  type: string
  required: boolean
  primary_key: boolean
  references: { table: string; column: string } | null
  fhir: string[]
}

export interface Tabela {
  name: string
  description: string
  rows: number
  columns: Coluna[]
}

/** Só busca quando a tela abre: quem não entra nela não gera consulta ao banco. */
export function useEsquema(aberta: boolean) {
  const [tabelas, setTabelas] = useState<Tabela[] | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [tentativa, setTentativa] = useState(0)

  useEffect(() => {
    if (!aberta || tabelas) return
    const controle = new AbortController()
    setErro(null)
    fetch('/api/schema', { signal: controle.signal })
      .then(async (r) => {
        if (!r.ok) throw new Error(r.status === 404 ? 'desligada' : 'falha')
        setTabelas(((await r.json()) as { tables: Tabela[] }).tables)
      })
      .catch((e: unknown) => {
        if (controle.signal.aborted) return
        setErro(
          e instanceof Error && e.message === 'desligada'
            ? 'A estrutura do banco está desligada nesta instalação.'
            : 'Não deu para ler a estrutura do banco. Espere um pouco e tente de novo.',
        )
      })
    return () => controle.abort()
  }, [aberta, tabelas, tentativa])

  return { tabelas, erro, repetir: useCallback(() => setTentativa((n) => n + 1), []) }
}

export const apontaPara = (t: Tabela) => [...new Set(t.columns.flatMap((c) => (c.references ? [c.references.table] : [])))]

export const usadaPor = (todas: Tabela[], nome: string) =>
  todas.filter((t) => t.name !== nome && apontaPara(t).includes(nome)).map((t) => t.name)

/**
 * Colunas do mapa, da esquerda para a direita: quem é apontado fica antes de quem aponta.
 * Tabela que não aponta para ninguém encosta em quem a usa, para o fio ficar curto.
 */
export function niveis(todas: Tabela[]): string[][] {
  const porNome = new Map(todas.map((t) => [t.name, t]))
  const nivel = new Map<string, number>()
  const medir = (nome: string, caminho: string[] = []): number => {
    const pronto = nivel.get(nome)
    if (pronto !== undefined) return pronto
    const alvos = apontaPara(porNome.get(nome)!).filter((a) => porNome.has(a) && a !== nome && !caminho.includes(a))
    const n = alvos.length ? 1 + Math.max(...alvos.map((a) => medir(a, [...caminho, nome]))) : 0
    nivel.set(nome, n)
    return n
  }
  todas.forEach((t) => medir(t.name))
  for (const t of todas) {
    const filhos = usadaPor(todas, t.name)
    if (!apontaPara(t).length && filhos.length) nivel.set(t.name, Math.min(...filhos.map((f) => nivel.get(f)!)) - 1)
  }

  const colunas: string[][] = Array.from({ length: Math.max(0, ...nivel.values()) + 1 }, () => [])
  todas.forEach((t) => colunas[nivel.get(t.name)!]!.push(t.name))

  // cada tabela perto da média das vizinhas, para os fios se cruzarem menos
  const altura = () => new Map(colunas.flatMap((c) => c.map((n, i) => [n, (i + 0.5) / c.length] as const)))
  for (let volta = 0; volta < 4; volta++) {
    for (const coluna of volta % 2 ? [...colunas].reverse() : colunas) {
      const y = altura()
      const peso = (n: string) => {
        const vizinhas = [...apontaPara(porNome.get(n)!), ...usadaPor(todas, n)]
        return vizinhas.length ? vizinhas.reduce((s, v) => s + (y.get(v) ?? 0.5), 0) / vizinhas.length : 0.5
      }
      const pesos = new Map(coluna.map((n) => [n, peso(n)]))
      coluna.sort((a, b) => pesos.get(a)! - pesos.get(b)!)
    }
  }
  return colunas.filter((c) => c.length)
}
