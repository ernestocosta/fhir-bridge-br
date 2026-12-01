#!/usr/bin/env bash
# Smoke test da API FHIR com o compose de pé.
# Uso:  bash scripts/smoke.sh            (padrão: http://localhost:8090)
#       BASE_URL=http://host:porta bash scripts/smoke.sh
# Sai com código 1 se qualquer status HTTP não for o esperado.

set -uo pipefail

BASE="${BASE_URL:-http://localhost:${API_PORT:-8090}}"
CPF_SYSTEM="https://saude.gov.br/fhir/sid/cpf"
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT

falhas=0
total=0

aguardar_api() {
  for _ in $(seq 1 30); do
    if curl -fsS "$BASE/health" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  echo "API não respondeu em $BASE/health depois de 30s" >&2
  exit 1
}

# check <status esperado> <caminho>
check() {
  local esperado="$1" caminho="$2" status trecho resultado
  total=$((total + 1))
  status="$(curl -sS -g -o "$TMP" -w '%{http_code}' "$BASE$caminho" || echo 000)"
  if grep -q '^{"resourceType":"Bundle"' "$TMP"; then
    trecho="Bundle total=$(grep -o '"total":[0-9]*' "$TMP" | head -1 | cut -d: -f2) entradas=$(grep -o '"fullUrl"' "$TMP" | wc -l | tr -d ' ')"
  else
    trecho="$(tr -d '\n' < "$TMP" | cut -c1-110)"
  fi
  if [[ "$status" == "$esperado" ]]; then
    resultado="OK   "
  else
    resultado="FALHA"
    falhas=$((falhas + 1))
  fi
  printf '%s  %s (esperado %s)  %s\n        %s\n' "$resultado" "$status" "$esperado" "$caminho" "$trecho"
}

aguardar_api
echo "Smoke test em $BASE"
echo

# Descobre um paciente internado desde 2025 e um CPF válido do seed
PACIENTE="$(curl -sS "$BASE/fhir/Encounter?class=IMP&date=ge2025-01-01&_count=1" \
  | grep -o '"reference":"Patient/[0-9]*"' | head -1 | sed 's/[^0-9]//g')"
CPF="$(curl -sS "$BASE/fhir/Patient?_count=50" \
  | grep -o "\"system\":\"$CPF_SYSTEM\",\"value\":\"[0-9]\{11\}\"" | head -1 | sed 's/.*"value":"\([0-9]*\)"/\1/')"

if [[ -z "$PACIENTE" || -z "$CPF" ]]; then
  echo "Não encontrei paciente/CPF de exemplo. O seed foi carregado? (docker compose run --rm seed)" >&2
  exit 1
fi
echo "Paciente de exemplo: $PACIENTE   CPF de exemplo: $CPF"
echo

check 200 "/health"
check 200 "/fhir/metadata"
check 200 "/fhir/Patient?_count=5"
check 200 "/fhir/Patient?identifier=${CPF_SYSTEM}%7C${CPF}"
check 200 "/fhir/Patient/${PACIENTE}"
check 200 "/fhir/Patient/${PACIENTE}/\$everything"
check 200 "/fhir/Encounter?patient=${PACIENTE}&date=ge2025-01-01"
check 200 "/fhir/Observation?patient=${PACIENTE}&category=vital-signs"
check 200 "/fhir/Condition?patient=${PACIENTE}"
check 200 "/fhir/MedicationRequest?patient=${PACIENTE}"
check 404 "/fhir/Patient/999999"
check 400 "/fhir/Observation?date=xx"
check 200 "/api/mapping/Patient/${PACIENTE}"

echo
if [[ $falhas -gt 0 ]]; then
  echo "RESULTADO: $falhas de $total verificações falharam"
  exit 1
fi
echo "RESULTADO: $total de $total verificações OK"
