import { useLayoutEffect, useRef, useState } from 'react'
import type { Mapeamento } from './tipos'

interface Fio {
  ligacao: number
  d: string
}

/** Curvas entre cada coluna do banco e o campo FHIR, medidas a partir das linhas já desenhadas. */
export function Fios({ dados, escolhida }: { dados: Mapeamento; escolhida: number }) {
  const svg = useRef<SVGSVGElement>(null)
  const [fios, setFios] = useState<Fio[]>([])

  useLayoutEffect(() => {
    // pelo pai, e não por uma ref dele: na montagem, a ref do pai só é preenchida depois deste efeito
    const caixa = svg.current?.parentElement
    if (!caixa) return
    const medir = () => {
      const base = caixa.getBoundingClientRect()
      const lados = (lado: string, i: number) =>
        [...caixa.querySelectorAll(`[data-lado="${lado}"][data-ligacao="${i}"]`)].map((e) => e.getBoundingClientRect())
      setFios(
        dados.links.flatMap((_, ligacao) =>
          lados('banco', ligacao).flatMap((a) =>
            lados('fhir', ligacao).map((b) => {
              const [x, y] = [a.right - base.left, a.top + a.height / 2 - base.top]
              const [x2, y2] = [b.left - base.left, b.top + b.height / 2 - base.top]
              const meio = (x + x2) / 2
              return { ligacao, d: `M${x} ${y}C${meio} ${y} ${meio} ${y2} ${x2} ${y2}` }
            }),
          ),
        ),
      )
    }
    medir()
    if (typeof ResizeObserver === 'undefined') return
    const observador = new ResizeObserver(medir)
    observador.observe(caixa)
    document.fonts?.ready.then(medir)
    return () => observador.disconnect()
  }, [dados])

  // o fio escolhido por último, para ficar por cima; a chave muda com a escolha e refaz o traço
  const emOrdem = [...fios].sort((a, b) => Number(a.ligacao === escolhida) - Number(b.ligacao === escolhida))
  return (
    <svg className="fios" ref={svg} aria-hidden="true">
      {emOrdem.map((f, i) => {
        const ativo = f.ligacao === escolhida
        return <path key={`${f.ligacao}-${i}-${ativo}`} d={f.d} pathLength={1} className={ativo ? 'ativo' : undefined} />
      })}
    </svg>
  )
}
