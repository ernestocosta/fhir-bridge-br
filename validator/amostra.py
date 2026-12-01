"""Busca pela API FHIR a amostra de recursos que o validador oficial vai conferir.

Uso: python3 validator/amostra.py <base_url> <diretório de saída> [tamanho]

- Patient, Encounter, Condition, MedicationRequest: `tamanho` recursos (padrão 50)
  espalhados por todo o resultado (offsets uniformes), não só a primeira página.
- Observation: a mesma quantidade, estratificada por categoria (vital-signs,
  laboratory e survey), para exercitar todos os caminhos do mapper.
- Practitioner e Organization: todos.

Cada recurso vira um arquivo <Tipo>/<Tipo>-<id>.json. Só usa a biblioteca padrão.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

POR_AMOSTRA = ("Patient", "Encounter", "Condition", "MedicationRequest")
TODOS = ("Practitioner", "Organization")
# fração de cada categoria na amostra de Observation
CATEGORIAS_OBS = (("vital-signs", 0.4), ("laboratory", 0.4), ("survey", 0.2))


def _get(base: str, caminho: str, params: dict[str, Any]) -> dict[str, Any]:
    url = f"{base}/fhir/{caminho}?{urllib.parse.urlencode(params)}"
    requisicao = urllib.request.Request(url, headers={"Accept": "application/fhir+json"})
    for tentativa in range(5):
        try:
            with urllib.request.urlopen(requisicao, timeout=30) as resposta:
                corpo: dict[str, Any] = json.load(resposta)
            return corpo
        except urllib.error.HTTPError as erro:
            if erro.code != 429 or tentativa == 4:
                raise
            time.sleep(int(erro.headers.get("Retry-After") or 5))  # rate limit da API
    raise AssertionError("inalcançável")


def _recursos(bundle: dict[str, Any]) -> list[dict[str, Any]]:
    return [e["resource"] for e in bundle.get("entry", [])]


def amostra_espalhada(base: str, tipo: str, n: int, filtros: dict[str, str] | None = None) -> list[dict[str, Any]]:
    filtros = filtros or {}
    total = int(_get(base, tipo, {**filtros, "_count": 0})["total"])
    if total <= n:
        return todos(base, tipo, filtros)
    # offsets uniformes; cada página de 100 é buscada uma vez só
    offsets = sorted({i * total // n for i in range(n)})
    paginas: dict[int, list[dict[str, Any]]] = {}
    resultado: list[dict[str, Any]] = []
    for o in offsets:
        inicio = o - o % 100
        if inicio not in paginas:
            paginas[inicio] = _recursos(_get(base, tipo, {**filtros, "_count": 100, "_offset": inicio}))
        resultado.append(paginas[inicio][o - inicio])
    return resultado


def todos(base: str, tipo: str, filtros: dict[str, str] | None = None) -> list[dict[str, Any]]:
    filtros = filtros or {}
    resultado: list[dict[str, Any]] = []
    offset = 0
    while True:
        pagina = _get(base, tipo, {**filtros, "_count": 100, "_offset": offset})
        itens = _recursos(pagina)
        resultado += itens
        offset += 100
        if not itens or offset >= int(pagina["total"]):
            return resultado


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    base = sys.argv[1].rstrip("/")
    saida = Path(sys.argv[2])
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 50

    lotes: dict[str, list[dict[str, Any]]] = {tipo: amostra_espalhada(base, tipo, n) for tipo in POR_AMOSTRA}
    observacoes: list[dict[str, Any]] = []
    restante = n
    for i, (categoria, fracao) in enumerate(CATEGORIAS_OBS):
        quantos = restante if i == len(CATEGORIAS_OBS) - 1 else round(n * fracao)
        observacoes += amostra_espalhada(base, "Observation", quantos, {"category": categoria})
        restante -= quantos
    lotes["Observation"] = observacoes
    for tipo in TODOS:
        lotes[tipo] = todos(base, tipo)

    for tipo, recursos in lotes.items():
        pasta = saida / tipo
        pasta.mkdir(parents=True, exist_ok=True)
        for r in recursos:
            assert r["resourceType"] == tipo, r["resourceType"]
            (pasta / f"{tipo}-{r['id']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  {tipo:<18} {len(recursos):>4} recursos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
