export type Json = string | number | boolean | null | Json[] | { [chave: string]: Json }

export interface Origem {
  row: number
  column: string
}

export interface Ligacao {
  source: Origem[]
  target: string[]
  why: string
  /** Elemento que deixou de sair porque o valor não passou na validação. */
  refused: string | null
}

export interface LinhaOrigem {
  table: string
  row: Record<string, string | number | null>
}

export interface Mapeamento {
  resourceType: string
  id: string
  source_rows: LinhaOrigem[]
  fhir_resource: { [chave: string]: Json }
  links: Ligacao[]
}
