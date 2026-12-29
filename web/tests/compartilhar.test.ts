import { readFileSync } from 'node:fs'
import { expect, test } from 'vitest'

const pagina = new DOMParser().parseFromString(readFileSync('index.html', 'utf8'), 'text/html')
const meta = (nome: string) => pagina.querySelector(`meta[property="${nome}"], meta[name="${nome}"]`)?.getAttribute('content')
const SITE = 'https://fhir-bridge-br.vercel.app/'

test('o cartão de compartilhamento aponta para o site e para uma imagem que existe', () => {
  expect(pagina.querySelector('link[rel="canonical"]')?.getAttribute('href')).toBe(SITE)
  expect(meta('og:url')).toBe(SITE)
  expect([meta('og:type'), meta('og:locale'), meta('twitter:card')]).toEqual(['website', 'pt_BR', 'summary_large_image'])
  for (const nome of ['og:title', 'og:description', 'og:image:alt']) expect(meta(nome)).toBeTruthy()

  const png = readFileSync(meta('og:image')!.replace(SITE, 'public/'))
  expect(png.subarray(1, 4).toString()).toBe('PNG')
  // largura e altura ficam no cabeçalho do arquivo
  expect([png.readUInt32BE(16), png.readUInt32BE(20)].map(String)).toEqual([meta('og:image:width'), meta('og:image:height')])
})
