import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { useMapeamento } from './api'
import { useEsquema } from './esquema'
import { EXEMPLOS, indiceDaAncora } from './exemplos'
import { Explorador } from './Explorador'
import { BotaoTema } from './Tema'

const Estrutura = lazy(() => import('./Estrutura'))

export function App() {
  const [ancora, setAncora] = useState(location.hash)
  const noBanco = ancora === '#estrutura'
  const banco = useEsquema(noBanco)
  const [atual, setAtual] = useState(() => indiceDaAncora(location.hash))
  const exemplo = EXEMPLOS[atual]!
  const registro = useMapeamento(exemplo.registro)
  const { dados } = registro
  const { erro, repetir } = noBanco ? banco : registro
  // o registro anterior fica na tela até o novo chegar; o foco acompanha o que está à mostra
  const visivel = EXEMPLOS.find((e) => dados && e.registro === `${dados.resourceType}/${dados.id}`)

  const nav = useRef<HTMLDivElement>(null)
  useEffect(() => {
    // no celular a lista rola de lado: traz o exemplo aberto para a vista, sem mexer na página
    const [lista, item] = [nav.current, nav.current?.querySelector<HTMLElement>('[aria-current]')]
    if (lista && item) lista.scrollLeft = item.offsetLeft - lista.clientWidth / 2 + item.clientWidth / 2
  }, [atual, noBanco])

  useEffect(() => {
    const ouvir = () => {
      setAncora(location.hash)
      setAtual(indiceDaAncora(location.hash))
    }
    addEventListener('hashchange', ouvir)
    return () => removeEventListener('hashchange', ouvir)
  }, [])

  return (
    <>
      <header className="largura topo">
        <div className="nome">
          fhir-bridge-br
          <BotaoTema />
        </div>
        <h1>{noBanco ? 'O banco por dentro' : 'O mesmo paciente, em duas línguas'}</h1>
        <p>
          {noBanco ? (
            'As tabelas de onde os dados saem e como uma aponta para a outra. Clique numa tabela para ver as colunas. Os dados são todos fictícios.'
          ) : (
            <>
          De um lado, como um sistema hospitalar guarda. Do outro, em FHIR, o padrão que outros hospitais conseguem ler.{' '}
          <span className="no-largo">Clique num campo para ver o que muda.</span> Os dados são todos fictícios.
            </>
          )}
        </p>
      </header>

      <nav aria-label="Exemplos">
        <div className="largura" ref={nav}>
          {EXEMPLOS.map((e, i) => (
            <a key={e.ancora} href={`#${e.ancora}`} aria-current={i === atual && !noBanco ? 'true' : undefined}>
              {e.nome}
            </a>
          ))}
          <a className="a-parte" href="#estrutura" aria-current={noBanco ? 'true' : undefined}>
            Estrutura do banco
          </a>
        </div>
      </nav>

      {erro ? (
        <div className="aviso largura" role="alert">
          <p>{erro}</p>
          <button type="button" onClick={repetir}>
            Tentar de novo
          </button>
        </div>
      ) : noBanco && banco.tabelas ? (
        <Suspense fallback={<div className="aviso" />}>
          <Estrutura tabelas={banco.tabelas} />
        </Suspense>
      ) : !noBanco && dados && visivel ? (
        <Explorador key={visivel.registro} dados={dados} foco={visivel.foco} />
      ) : (
        <div className="aviso largura" role="status">
          <p>{noBanco ? 'Lendo as tabelas…' : 'Lendo o registro…'}</p>
        </div>
      )}

      <footer>
        <div className="largura">
          <p>
            <strong>364 recursos conferidos, nenhum erro.</strong> Resultado do validador oficial da HL7 em 28 de
            dezembro de 2026.
          </p>
          <p>
            <strong>Perfil brasileiro.</strong> O cadastro do paciente segue o BR Core quando a origem tem os dados
            obrigatórios.
          </p>
          <p>
            <strong>Projeto educacional.</strong> Dados sintéticos, sem vínculo com o Ministério da Saúde.
          </p>
          <div className="autoria">
            <span>Feito por Ernesto Costa</span>
            <a href="https://linkedin.com/in/ernestobritocosta" rel="me">
              LinkedIn
            </a>
            <a href="https://github.com/ernestocosta/fhir-bridge-br">Código no GitHub</a>
            <a href="/docs">Documentação da API</a>
          </div>
        </div>
      </footer>
    </>
  )
}
