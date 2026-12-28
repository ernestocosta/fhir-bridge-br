import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import { Fios } from './Fios'
import {
  antes,
  depois,
  indiceDoFoco,
  linhasJson,
  NAO_ENVIADO,
  organizar,
  pertence,
  semIndices,
  texto,
  valorEm,
} from './mapa'
import type { Mapeamento } from './tipos'

interface LinhaProps {
  lado: 'banco' | 'fhir'
  nome: string
  valor: string
  ligacao: number
  escolhida: number
  recusado?: boolean
  onEscolher: (i: number) => void
}

function Linha({ lado, nome, valor, ligacao, escolhida, recusado, onEscolher }: LinhaProps) {
  return (
    <button
      type="button"
      className={recusado ? 'linha recusado' : 'linha'}
      data-lado={lado}
      data-ligacao={ligacao}
      aria-pressed={ligacao === escolhida}
      onClick={() => onEscolher(ligacao)}
    >
      <span>
        {nome.split('.').map((parte, i) => (
          <Fragment key={i}>
            {i > 0 && (
              <>
                .<wbr />
              </>
            )}
            {parte}
          </Fragment>
        ))}
      </span>
      <span>{valor}</span>
    </button>
  )
}

function Json({ dados, alvos }: { dados: Mapeamento; alvos: string[] }) {
  const caixa = useRef<HTMLDivElement>(null)
  const linhas = useMemo(() => linhasJson(dados.fhir_resource), [dados])
  useEffect(() => {
    const el = caixa.current
    const marcada = el?.querySelector<HTMLElement>('.marcada')
    if (el && marcada) el.scrollTop = marcada.offsetTop - el.offsetTop - el.clientHeight / 3
  }, [alvos])
  return (
    <div className="json" ref={caixa} tabIndex={0} role="region" aria-label="Recurso FHIR completo em JSON">
      {linhas.map((l, i) => (
        <div key={i} className={alvos.some((a) => pertence(l.caminho, a)) ? 'marcada' : undefined}>
          {'  '.repeat(l.recuo)}
          {l.chave !== null && <i>{`"${l.chave}": `}</i>}
          {l.valor}
        </div>
      ))}
    </div>
  )
}

export function Explorador({ dados, foco }: { dados: Mapeamento; foco: string }) {
  const [escolhida, setEscolhida] = useState(() => indiceDoFoco(dados, foco))
  const [json, setJson] = useState(false)
  const { tabelas, ordem, semPar, vazias } = useMemo(() => organizar(dados), [dados])
  // no celular não há seleção: o campo que dá sentido ao exemplo vem primeiro
  const inicial = indiceDoFoco(dados, foco)
  const ordemCelular = [inicial, ...ordem.filter((i) => i !== inicial)]
  const ligacao = dados.links[escolhida]
  if (!ligacao) return null

  return (
    <>
      <section className="faixa" aria-live="polite" aria-label="O que mudou neste campo">
        <div className="largura">
          <b>{antes(dados, ligacao)}</b>
          <svg viewBox="0 0 40 16" aria-label="vira" role="img">
            <path d="M0 8h37M30 1l7 7-7 7" />
          </svg>
          <b className={ligacao.refused ? 'recusado' : undefined}>{depois(dados, ligacao)}</b>
          <p>{ligacao.why}</p>
        </div>
      </section>

      <main className="duo">
        <div className="banco">
          <div className="cabecalho">
            <h2>No banco do hospital</h2>
          </div>
          {tabelas.map((t, i) => (
            <div key={i} className="tabela">
              <div className="rotulo">Tabela {t.nome}</div>
              {t.campos.map((c) => (
                <Linha
                  key={c.coluna}
                  lado="banco"
                  nome={c.coluna}
                  valor={c.valor}
                  ligacao={c.ligacao}
                  escolhida={escolhida}
                  onEscolher={setEscolhida}
                />
              ))}
            </div>
          ))}
          <p className="resto">
            {semPar.length > 0 && (
              <>
                Sem par neste registro: <code>{semPar.join(', ')}</code>.{' '}
              </>
            )}
            {vazias.length > 0 && (
              <>
                Vazias: <code>{vazias.join(', ')}</code>.
              </>
            )}
          </p>
        </div>

        <div className="vao" />

        <div className="fhir">
          <div className="cabecalho">
            <h2>
              <span className="no-largo">Em FHIR</span>
              <span className="no-celular">Do banco para o FHIR</span>
            </h2>
            <div className="alternar" role="group" aria-label="Como mostrar o FHIR">
              <button type="button" aria-pressed={!json} onClick={() => setJson(false)}>
                Campos
              </button>
              <button type="button" aria-pressed={json} onClick={() => setJson(true)}>
                JSON
              </button>
            </div>
          </div>

          {json ? (
            <Json dados={dados} alvos={ligacao.target} />
          ) : (
            <>
              <div className="tabela no-largo">
                <div className="rotulo">{dados.resourceType}</div>
                {ordem.map((i) => {
                  const l = dados.links[i]
                  if (!l) return null
                  if (l.refused)
                    return (
                      <Linha
                        key={i}
                        lado="fhir"
                        nome={l.refused}
                        valor={NAO_ENVIADO}
                        ligacao={i}
                        escolhida={escolhida}
                        recusado
                        onEscolher={setEscolhida}
                      />
                    )
                  return l.target.map((t) => (
                    <Linha
                      key={t}
                      lado="fhir"
                      nome={semIndices(t)}
                      valor={texto(valorEm(dados.fhir_resource, t))}
                      ligacao={i}
                      escolhida={escolhida}
                      onEscolher={setEscolhida}
                    />
                  ))
                })}
              </div>
              <ul className="pares no-celular">
                {ordemCelular.map((i) => {
                  const l = dados.links[i]
                  if (!l) return null
                  return (
                    <li key={i}>
                      <div className="origem">
                        <small>{l.source.map((o) => o.column).join(' + ')}</small>
                        <b>{antes(dados, l)}</b>
                      </div>
                      <div>
                        <small>{l.refused ?? l.target.map(semIndices).join(', ')}</small>
                        <b className={l.refused ? 'recusado' : undefined}>{depois(dados, l)}</b>
                      </div>
                      <p>{l.why}</p>
                    </li>
                  )
                })}
              </ul>
            </>
          )}
        </div>
        {!json && <Fios dados={dados} escolhida={escolhida} />}
      </main>
    </>
  )
}
