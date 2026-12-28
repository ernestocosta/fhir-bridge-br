import { useEffect, useRef, useState } from 'react'
import { useMapeamento } from './api'
import { EXEMPLOS, indiceDaAncora } from './exemplos'
import { Explorador } from './Explorador'

export function App() {
  const [atual, setAtual] = useState(() => indiceDaAncora(location.hash))
  const exemplo = EXEMPLOS[atual]!
  const { dados, erro, repetir } = useMapeamento(exemplo.registro)
  // o registro anterior fica na tela até o novo chegar; o foco acompanha o que está à mostra
  const visivel = EXEMPLOS.find((e) => dados && e.registro === `${dados.resourceType}/${dados.id}`)

  const nav = useRef<HTMLDivElement>(null)
  useEffect(() => {
    // no celular a lista rola de lado: traz o exemplo aberto para a vista, sem mexer na página
    const [lista, item] = [nav.current, nav.current?.children[atual] as HTMLElement | undefined]
    if (lista && item) lista.scrollLeft = item.offsetLeft - lista.clientWidth / 2 + item.clientWidth / 2
  }, [atual])

  useEffect(() => {
    const ouvir = () => setAtual(indiceDaAncora(location.hash))
    addEventListener('hashchange', ouvir)
    return () => removeEventListener('hashchange', ouvir)
  }, [])

  return (
    <>
      <header className="largura topo">
        <div className="nome">fhir-bridge-br</div>
        <h1>O mesmo paciente, em duas línguas</h1>
        <p>
          De um lado, como um sistema hospitalar guarda. Do outro, em FHIR, o padrão que outros hospitais conseguem ler.{' '}
          <span className="no-largo">Clique num campo para ver o que muda.</span> Os dados são todos fictícios.
        </p>
      </header>

      <nav aria-label="Exemplos">
        <div className="largura" ref={nav}>
          {EXEMPLOS.map((e, i) => (
            <a key={e.ancora} href={`#${e.ancora}`} aria-current={i === atual ? 'true' : undefined}>
              {e.nome}
            </a>
          ))}
        </div>
      </nav>

      {erro ? (
        <div className="aviso largura" role="alert">
          <p>{erro}</p>
          <button type="button" onClick={repetir}>
            Tentar de novo
          </button>
        </div>
      ) : dados && visivel ? (
        <Explorador key={visivel.registro} dados={dados} foco={visivel.foco} />
      ) : (
        <div className="aviso largura" role="status">
          <p>Lendo o registro…</p>
        </div>
      )}

      <footer>
        <div className="largura">
          <p>
            <strong>364 recursos conferidos, nenhum erro.</strong> Resultado do validador oficial da HL7 em 1º de
            dezembro de 2026.
          </p>
          <p>
            <strong>Perfil brasileiro.</strong> O cadastro do paciente segue o BR Core quando a origem tem os dados
            obrigatórios.
          </p>
          <p>
            <strong>Projeto educacional.</strong> Dados sintéticos, sem vínculo com o Ministério da Saúde.
          </p>
        </div>
      </footer>
    </>
  )
}
