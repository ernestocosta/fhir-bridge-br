import { Fragment, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { apontaPara, niveis, type Tabela, usadaPor } from './esquema'
import './estrutura.css'

const numero = new Intl.NumberFormat('pt-BR')
const plural = (n: number, um: string, varios: string) => `${numero.format(n)} ${n === 1 ? um : varios}`

/** Nome com ponto de quebra depois de cada `_`, para não partir uma palavra ao meio. */
const Nome = ({ children }: { children: string }) =>
  children.split(/(?<=_)/).map((parte, i) => (
    <Fragment key={i}>
      {i > 0 && <wbr />}
      {parte}
    </Fragment>
  ))

interface Fio {
  de: string
  para: string
  d: string
}

function Fios({ tabelas, escolhida }: { tabelas: Tabela[]; escolhida: string }) {
  const svg = useRef<SVGSVGElement>(null)
  const [fios, setFios] = useState<Fio[]>([])
  useLayoutEffect(() => {
    const caixa = svg.current?.parentElement
    if (!caixa) return
    const medir = () => {
      const base = caixa.getBoundingClientRect()
      const lugar = (nome: string) => caixa.querySelector(`[data-tabela="${nome}"]`)!.getBoundingClientRect()
      setFios(
        tabelas.flatMap((t) =>
          apontaPara(t).map((alvo) => {
            const [a, b] = [lugar(alvo), lugar(t.name)]
            const [x, y, x2, y2] = [a.right - base.left, a.top + a.height / 2 - base.top, b.left - base.left, b.top + b.height / 2 - base.top]
            const meio = (x + x2) / 2
            return { de: t.name, para: alvo, d: `M${x} ${y}C${meio} ${y} ${meio} ${y2} ${x2} ${y2}` }
          }),
        ),
      )
    }
    medir()
    if (typeof ResizeObserver === 'undefined') return
    const observador = new ResizeObserver(medir)
    observador.observe(caixa)
    document.fonts?.ready.then(medir)
    return () => observador.disconnect()
  }, [tabelas])

  const ativo = (f: Fio) => f.de === escolhida || f.para === escolhida
  return (
    <svg className="mapa-fios" aria-hidden="true" ref={svg}>
      {[...fios]
        .sort((a, b) => Number(ativo(a)) - Number(ativo(b)))
        .map((f) => (
          <path key={`${f.de}-${f.para}-${ativo(f)}`} d={f.d} pathLength={1} className={ativo(f) ? 'ativo' : undefined} />
        ))}
    </svg>
  )
}

export default function Estrutura({ tabelas }: { tabelas: Tabela[] }) {
  // começa na tabela com mais ligações: é a que explica o resto do mapa
  const ligacoes = (t: Tabela) => apontaPara(t).length + usadaPor(tabelas, t.name).length
  const [nome, setNome] = useState(() => [...tabelas].sort((a, b) => ligacoes(b) - ligacoes(a))[0]?.name ?? '')
  const colunas = useMemo(() => niveis(tabelas), [tabelas])
  const porNome = useMemo(() => new Map(tabelas.map((t) => [t.name, t])), [tabelas])
  const t = porNome.get(nome)
  if (!t) return null
  const alvos = apontaPara(t)
  const usos = usadaPor(tabelas, nome)
  const vizinhas = new Set([...alvos, ...usos])

  const ir = (n: string) => (
    <button key={n} type="button" className="ir" onClick={() => setNome(n)}>
      {n}
    </button>
  )

  return (
    <main className="estrutura">
      <section className="faixa-tabela" aria-live="polite" aria-label="Tabela escolhida">
        <div className="largura">
          <div>
            <h2>
              <Nome>{t.name}</Nome>
            </h2>
            <span>
              {plural(t.rows, 'linha', 'linhas')}, {plural(t.columns.length, 'coluna', 'colunas')}
            </span>
          </div>
          <p>{t.description}</p>
        </div>
      </section>

      <section className="mapa" aria-label="Mapa das tabelas">
        <div className="mapa-area">
          {colunas.map((c, i) => (
            <div className="mapa-coluna" key={i}>
              {c.map((n) => (
                <button
                  key={n}
                  type="button"
                  data-tabela={n}
                  className={vizinhas.has(n) ? 'caixa vizinha' : 'caixa'}
                  aria-pressed={n === nome}
                  onClick={() => setNome(n)}
                >
                  <b>
                    <Nome>{n}</Nome>
                  </b>
                  <span>{plural(porNome.get(n)!.rows, 'linha', 'linhas')}</span>
                </button>
              ))}
            </div>
          ))}
          <Fios tabelas={tabelas} escolhida={nome} />
        </div>
      </section>

      <section className="detalhe largura" aria-label={`Colunas de ${t.name}`}>
        <div className="relacoes">
          <p>
            <strong>Aponta para</strong> {alvos.length ? alvos.map(ir) : 'nenhuma tabela'}
          </p>
          <p>
            <strong>É usada por</strong> {usos.length ? usos.map(ir) : 'nenhuma tabela'}
          </p>
        </div>
        <table>
          <thead>
            <tr>
              <th>Coluna</th>
              <th>Tipo</th>
              <th>Papel</th>
              <th>Vira em FHIR</th>
            </tr>
          </thead>
          <tbody>
            {t.columns.map((c) => (
              <tr key={c.name}>
                <th scope="row">
                  <Nome>{c.name}</Nome>
                </th>
                <td className="tipo">{c.type}</td>
                <td>
                  {c.primary_key ? (
                    <mark>Identifica a linha</mark>
                  ) : c.references ? (
                    <>
                      Aponta para {ir(c.references.table)}
                      {!c.required && ', pode ficar vazia'}
                    </>
                  ) : c.required ? (
                    'Obrigatória'
                  ) : (
                    'Pode ficar vazia'
                  )}
                </td>
                <td className={c.fhir.length ? 'fhir-destino' : 'sem'}>
                  {c.fhir.length ? c.fhir.map((f) => <code key={f}>{f}</code>) : 'sem ligação direta'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </main>
  )
}
