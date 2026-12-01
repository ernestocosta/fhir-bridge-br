#!/usr/bin/env bash
# Valida uma amostra da API com o HL7 FHIR Validator oficial e gera
# validator/report.json e validator/REPORT.md.
#
# Uso (com a API de pé e o seed carregado):
#   bash validator/run.sh
#
# Variáveis (todas opcionais):
#   BASE_URL           API a validar               (padrão http://localhost:${API_PORT:-8090})
#   SAMPLE_SIZE        recursos por tipo            (padrão 50; Practitioner/Organization: todos)
#   BRCORE_IG          IG usado para Patient        (padrão br.gov.saude.br-core.fhir#1.7.1)
#   FHIR_TX            servidor de terminologia     (padrão https://tx.fhir.org; "n/a" desliga)
#   VALIDATOR_JAR      jar já baixado               (padrão: baixa a versão fixada para o cache)
#   JAVA_OPTS          opções da JVM                (padrão -Xmx3g)
#
# Sai com código 1 se o validador apontar qualquer issue de severidade error ou fatal.

set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIR="$RAIZ/validator"
CACHE="$DIR/.cache"

VALIDATOR_VERSION="7.0.6"
VALIDATOR_SHA256="2686590539f0b3ba7683149b25d78249f6886c04e2c326e884c5049d8947df89"
VALIDATOR_URL="https://github.com/hapifhir/org.hl7.fhir.core/releases/download/${VALIDATOR_VERSION}/validator_cli.jar"

FHIR_VERSION="4.0.1"
PATIENT_PROFILE="https://br-core.saude.gov.br/fhir/StructureDefinition/br-core-patient"
BASE="${BASE_URL:-http://localhost:${API_PORT:-8090}}"
SAMPLE_SIZE="${SAMPLE_SIZE:-50}"
BRCORE_IG="${BRCORE_IG:-br.gov.saude.br-core.fhir#1.7.1}"
# Pacotes que não estão no registro oficial (packages.fhir.org): id#versão=URL[|URL...] do
# package.tgz. Cada URL é tentada em ordem (endereço versionado primeiro, depois o atual);
# o pacote só é aceito se o package.json tiver exatamente o nome e a versão pedidos.
FHIR_PACKAGES_EXTRA="${FHIR_PACKAGES_EXTRA:-\
br.gov.saude.br-core.fhir#1.7.1=https://hl7.org.br/fhir/core/1.7.1/package.tgz|https://hl7.org.br/fhir/core/v1.7.1/package.tgz|https://hl7.org.br/fhir/core/package.tgz \
br.gov.saude.terminologia.fhir#1.1.0=https://terminologia.saude.gov.br/fhir/v1.1.0/package.tgz|https://terminologia.saude.gov.br/fhir/package.tgz \
br.gov.saude.ips.fhir#1.0.0=https://ips-brasil.web.app/1.0.0/package.tgz|https://ips-brasil.web.app/package.tgz}"
# Dependências declaradas que não foram publicadas: pacote:dependência=versão usada no lugar.
# O BR Core 1.7.1 declara br.gov.saude.terminologia.fhir 1.2.0, mas a última versão publicada
# é a 1.1.0 (ADR 0007). A troca fica registrada no relatório.
FHIR_DEP_OVERRIDES="${FHIR_DEP_OVERRIDES:-br.gov.saude.br-core.fhir#1.7.1:br.gov.saude.terminologia.fhir=1.1.0}"
PACOTES="${FHIR_PACKAGE_CACHE:-$HOME/.fhir/packages}"
FHIR_TX="${FHIR_TX:-https://tx.fhir.org}"
JAVA_OPTS="${JAVA_OPTS:--Xmx3g}"

log() { printf '[validator] %s\n' "$*"; }

for cmd in java python3 curl; do
  command -v "$cmd" >/dev/null || { echo "comando necessário não encontrado: $cmd" >&2; exit 2; }
done
mkdir -p "$CACHE"

# 1) validator_cli.jar fixado e conferido por SHA-256
JAR="${VALIDATOR_JAR:-$CACHE/validator_cli-${VALIDATOR_VERSION}.jar}"
if [[ ! -f "$JAR" ]]; then
  log "baixando validator_cli ${VALIDATOR_VERSION}..."
  curl -fsSL --retry 3 -o "$JAR.part" "$VALIDATOR_URL"
  mv "$JAR.part" "$JAR"
fi
if [[ -z "${VALIDATOR_JAR:-}" ]]; then
  echo "${VALIDATOR_SHA256}  ${JAR}" | sha256sum -c --quiet - || {
    echo "SHA-256 do validator_cli.jar não confere; apague $JAR e rode de novo" >&2
    exit 2
  }
fi

# 2) pacotes fora do registro oficial
instalar_pacote() {
  local id="$1" urls="$2" destino="$PACOTES/$1" tgz url encontrado
  tgz="$CACHE/$(echo "$id" | tr '#' '-').tgz"
  if [[ -f "$destino/package/package.json" ]]; then
    return 0
  fi
  IFS='|' read -ra candidatas <<<"$urls"
  for url in "${candidatas[@]}"; do
    if ! curl -fsSL --retry 2 -o "$tgz" "$url" 2>/dev/null; then
      log "  $id: indisponível em $url"
      continue
    fi
    encontrado="$(tar -xzOf "$tgz" package/package.json | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["name"] + "#" + d["version"])')"
    if [[ "$encontrado" == "$id" ]]; then
      mkdir -p "$destino"
      tar -xzf "$tgz" -C "$destino"
      log "  $id: instalado de $url"
      return 0
    fi
    log "  $id: $url contém $encontrado"
  done
  echo "não encontrei $id em nenhuma URL ($urls)" >&2
  exit 2
}
for item in $FHIR_PACKAGES_EXTRA; do
  instalar_pacote "${item%%=*}" "${item#*=}"
done
for item in $FHIR_DEP_OVERRIDES; do
  pacote="${item%%:*}"
  dependencia="${item#*:}"
  python3 - "$PACOTES/$pacote/package/package.json" "${dependencia%%=*}" "${dependencia#*=}" <<'PY'
import json, sys
caminho, nome, versao = sys.argv[1:]
with open(caminho, encoding="utf-8") as f:
    pacote = json.load(f)
deps = pacote.setdefault("dependencies", {})
if deps.get(nome) != versao:
    print(f"[validator]   {pacote['name']}#{pacote['version']}: dependência {nome} {deps.get(nome)} -> {versao}")
    deps[nome] = versao
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(pacote, f, ensure_ascii=False, indent=2)
PY
done

# 3) amostra via API
for _ in $(seq 1 30); do
  curl -fsS "$BASE/health" >/dev/null 2>&1 && break
  sleep 1
done
curl -fsS "$BASE/health" >/dev/null || { echo "API não respondeu em $BASE/health" >&2; exit 2; }

AMOSTRA="$CACHE/amostra"
SAIDA="$CACHE/saida"
rm -rf "$AMOSTRA" "$SAIDA"
mkdir -p "$AMOSTRA" "$SAIDA"
log "buscando amostra em $BASE (até $SAMPLE_SIZE por tipo)..."
python3 "$DIR/amostra.py" "$BASE" "$AMOSTRA" "$SAMPLE_SIZE"

# 4) validação. Com o BR Core carregado, cada Patient é validado contra o perfil que declara em
# meta.profile: br-core-patient quando o mapper declara, R4 base quando não (ADR 0007).
# Os demais recursos vão contra o R4 base (+ perfis do próprio R4, como vitalsigns).
validar() {
  local saida="$1"
  shift
  # shellcheck disable=SC2086
  java $JAVA_OPTS -jar "$JAR" "$@" -version "$FHIR_VERSION" -tx "$FHIR_TX" -output "$saida" \
    >"$saida.log" 2>&1 || true
  if [[ ! -s "$saida" ]]; then
    echo "o validador não gerou $saida; últimas linhas do log:" >&2
    tail -n 40 "$saida.log" >&2
    exit 2
  fi
}

log "validando Patient contra $BRCORE_IG..."
validar "$SAIDA/patient.json" "$AMOSTRA/Patient" -ig "$BRCORE_IG"

log "validando os demais recursos contra o FHIR R4 base..."
outros=()
for tipo in Encounter Observation Condition MedicationRequest Practitioner Organization; do
  [[ -d "$AMOSTRA/$tipo" ]] && outros+=("$AMOSTRA/$tipo")
done
validar "$SAIDA/outros.json" "${outros[@]}"

# 5) relatório
log "gerando relatório..."
python3 "$DIR/relatorio.py" "$AMOSTRA" "$SAIDA/patient.json" "$SAIDA/outros.json" \
  --json "$DIR/report.json" --md "$DIR/REPORT.md" \
  --meta "validator_version=$VALIDATOR_VERSION" \
  --meta "fhir_version=$FHIR_VERSION" \
  --meta "brcore_ig=$BRCORE_IG" \
  --meta "patient_profile=$PATIENT_PROFILE" \
  --meta "tx=$FHIR_TX" \
  --meta "dep_overrides=$FHIR_DEP_OVERRIDES" \
  --meta "sample_size=$SAMPLE_SIZE" \
  --meta "base_url=$BASE"
