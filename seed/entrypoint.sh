#!/bin/sh
# Aplica as migrations do schema ERP e carrega os dados sintéticos.
# Argumentos extras são repassados ao gerador (ex.: --pacientes 100).
set -eu

echo "[seed] aplicando migrations..."
alembic -c /app/db/alembic.ini upgrade head

echo "[seed] gerando e carregando dados sintéticos..."
exec python -m synthgen "$@"
