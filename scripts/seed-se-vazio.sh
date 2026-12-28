#!/usr/bin/env bash
# Usado no build da Vercel: aplica as migrations e carrega os dados sintéticos
# só quando o banco ainda não tem pacientes. Publicações seguintes não mexem nos dados.
#
# Precisa de SEED_DATABASE_URL, com o usuário dono do banco. A API usa DATABASE_URL,
# com um usuário que só lê. Remova SEED_DATABASE_URL da Vercel depois da carga.
set -euo pipefail

if [ "${VERCEL_ENV:-}" != "production" ] || [ -z "${SEED_DATABASE_URL:-}" ]; then
  echo "[seed] fora da produção ou sem SEED_DATABASE_URL: nada a fazer"
  exit 0
fi

export DATABASE_URL="$SEED_DATABASE_URL"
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
