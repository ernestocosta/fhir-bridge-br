import type { Json, Ligacao, Mapeamento, Origem } from './tipos'

export const NAO_ENVIADO = 'não enviado'

/** Valor no caminho concreto que a API devolve, como `name[0].given`. */
export function valorEm(recurso: Json, caminho: string): Json | undefined {
  let atual: Json | undefined = recurso
  for (const parte of caminho.match(/[^.[\]]+/g) ?? []) {
    if (atual === null || typeof atual !== 'object') return undefined
    atual = (atual as Record<string, Json>)[parte]
  }
  return atual
}

export function texto(valor: Json | undefined): string {
  return Array.isArray(valor) ? valor.map(texto).join(', ') : String(valor)
}

/** `name[0].given` -> `name.given`: o índice só interessa ao computador. */
export const semIndices = (caminho: string) => caminho.replace(/\[\d+\]/g, '')

export const valorOrigem = (m: Mapeamento, o: Origem) => String(m.source_rows[o.row]?.row[o.column])

export const antes = (m: Mapeamento, l: Ligacao) => l.source.map((o) => valorOrigem(m, o)).join(' ')

export function depois(m: Mapeamento, l: Ligacao): string {
  if (l.refused) return NAO_ENVIADO
  const separador = l.target.some((t) => t.endsWith('.given')) ? ' | ' : ' '
  return l.target.map((t) => texto(valorEm(m.fhir_resource, t))).join(separador)
}

export function indiceDoFoco(m: Mapeamento, coluna: string): number {
  return Math.max(0, m.links.findIndex((l) => l.source.some((o) => o.column === coluna)))
}

export interface CampoOrigem {
  coluna: string
  valor: string
  ligacao: number
}

export interface TabelaOrigem {
  nome: string
  campos: CampoOrigem[]
}

export interface Organizado {
  tabelas: TabelaOrigem[]
  /** Índices das ligações na ordem em que aparecem no banco, para os fios quase não se cruzarem. */
  ordem: number[]
  semPar: string[]
  vazias: string[]
}

export function organizar(m: Mapeamento): Organizado {
  const ligadas = new Set(m.links.flatMap((l) => l.source.map((o) => o.column)))
  const ordem: number[] = []
  const semPar = new Set<string>()
  const vazias = new Set<string>()
  const tabelas = m.source_rows.map(({ table, row }, i) => {
    const campos: CampoOrigem[] = []
    for (const [coluna, valor] of Object.entries(row)) {
      const ligacao = m.links.findIndex((l) => l.source.some((o) => o.row === i && o.column === coluna))
      if (ligacao >= 0) {
        campos.push({ coluna, valor: String(valor), ligacao })
        if (!ordem.includes(ligacao)) ordem.push(ligacao)
      } else if (valor === null) vazias.add(coluna)
      else if (!ligadas.has(coluna)) semPar.add(coluna)
    }
    return { nome: table.replace(/^.*\./, ''), campos }
  })
  return { tabelas: tabelas.filter((t) => t.campos.length), ordem, semPar: [...semPar], vazias: [...vazias] }
}

export interface LinhaJson {
  caminho: string
  recuo: number
  chave: string | null
  valor: string
}

/** Recurso em linhas, cada uma com o próprio caminho, para marcar as que a ligação escolhida gerou. */
export function linhasJson(recurso: Json): LinhaJson[] {
  const linhas: LinhaJson[] = []
  const visitar = (v: Json, caminho: string, chave: string | null, recuo: number, virgula: string) => {
    if (v === null || typeof v !== 'object') {
      linhas.push({ caminho, recuo, chave, valor: JSON.stringify(v) + virgula })
      return
    }
    const lista = Array.isArray(v)
    const itens = Object.entries(v)
    linhas.push({ caminho, recuo, chave, valor: lista ? '[' : '{' })
    itens.forEach(([k, filho], i) => {
      const proximo = lista ? `${caminho}[${k}]` : caminho ? `${caminho}.${k}` : k
      visitar(filho, proximo, lista ? null : k, recuo + 1, i < itens.length - 1 ? ',' : '')
    })
    linhas.push({ caminho, recuo, chave: null, valor: (lista ? ']' : '}') + virgula })
  }
  visitar(recurso, '', null, 0, '')
  return linhas
}

export const pertence = (caminho: string, alvo: string) => caminho === alvo || caminho.startsWith(`${alvo}[`)
