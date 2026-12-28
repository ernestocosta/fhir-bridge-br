#!/usr/bin/env bash
# Usado no build da Vercel: aplica as migrations e carrega os dados sintéticos
# só quando o banco ainda não tem pacientes. Publicações seguintes não mexem nos dados.
set -euo pipefail

if [ "${VERCEL_ENV:-}" != "production" ] || [ -z "${DATABASE_URL:-}" ]; then
  echo "[seed] fora da produção ou sem DATABASE_URL: nada a fazer"
  exit 0
fi

raiz="$(cd "$(dirname "$0")/.." && pwd)"
uv venv --quiet --clear /tmp/seed-venv
uv pip install --quiet --python /tmp/seed-venv/bin/python "$raiz/seed"
python=/tmp/seed-venv/bin/python

"$python" -m alembic -c "$raiz/db/alembic.ini" upgrade head

if "$python" - <<'PY'
import os, sys
import psycopg
from synthgen.carga import normalizar_url

with psycopg.connect(normalizar_url(os.environ["DATABASE_URL"])) as conn:
    sys.exit(0 if conn.execute("SELECT EXISTS (SELECT 1 FROM erp.paciente)").fetchone()[0] else 1)
PY
then
  echo "[seed] o banco já tem dados: nada a fazer"
else
  "$python" -m synthgen
fi
