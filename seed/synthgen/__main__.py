"""CLI: python -m synthgen [--seed N] [--pacientes N] [--atendimentos N] [--dry-run]"""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import date

from synthgen.carga import carregar
from synthgen.gerador import Parametros, gerar


def main(argv: list[str] | None = None) -> int:
    padrao = Parametros()
    parser = argparse.ArgumentParser(prog="synthgen", description="Gera dados sintéticos pt-BR no schema ERP.")
    parser.add_argument("--seed", type=int, default=int(os.environ.get("SEED", padrao.seed)))
    parser.add_argument("--pacientes", type=int, default=int(os.environ.get("SEED_PACIENTES", padrao.pacientes)))
    parser.add_argument(
        "--atendimentos", type=int, default=int(os.environ.get("SEED_ATENDIMENTOS", padrao.atendimentos))
    )
    parser.add_argument(
        "--referencia",
        type=date.fromisoformat,
        default=date.fromisoformat(os.environ.get("SEED_REFERENCIA", padrao.referencia.isoformat())),
        help="data 'de hoje' usada pelo gerador (fixa para ser reprodutível)",
    )
    parser.add_argument("--dry-run", action="store_true", help="só gera em memória e mostra as contagens")
    args = parser.parse_args(argv)

    params = Parametros(
        seed=args.seed, pacientes=args.pacientes, atendimentos=args.atendimentos, referencia=args.referencia
    )
    inicio = time.perf_counter()
    dataset = gerar(params)
    print(f"[synthgen] seed={params.seed} referencia={params.referencia} gerado em {time.perf_counter() - inicio:.1f}s")

    if args.dry_run:
        contagens = dataset.contagens()
    else:
        url = os.environ.get("DATABASE_URL")
        if not url:
            print("[synthgen] erro: defina DATABASE_URL", file=sys.stderr)
            return 2
        contagens = carregar(dataset, url)

    largura = max(len(t) for t in contagens)
    for tabela, total in contagens.items():
        print(f"  {tabela.upper():<{largura}}  {total:>7}")
    print(f"[synthgen] concluído em {time.perf_counter() - inicio:.1f}s (dados 100% sintéticos)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
