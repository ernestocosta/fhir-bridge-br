"""Consolida a saída do HL7 FHIR Validator em report.json e REPORT.md.

Uso: python3 validator/relatorio.py <amostra/> <saida-validador.json>... --json report.json --md REPORT.md
       [--meta chave=valor ...]

Cada arquivo de saída é o que o validator_cli grava com -output: um
OperationOutcome (um recurso validado) ou um Bundle de OperationOutcome
(vários), cada um com a extensão operationoutcome-file apontando o arquivo.

Sai com código 1 se houver qualquer issue de severidade error ou fatal.
Só usa a biblioteca padrão.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

EXT_ARQUIVO = "http://hl7.org/fhir/StructureDefinition/operationoutcome-file"
EXT_LINHA = "http://hl7.org/fhir/StructureDefinition/operationoutcome-issue-line"
EXT_ID_MSG = "http://hl7.org/fhir/StructureDefinition/operationoutcome-message-id"
ORDEM = ("Patient", "Encounter", "Observation", "Condition", "MedicationRequest", "Practitioner", "Organization")
SEVERIDADES = ("fatal", "error", "warning", "information")


def _ext(no: dict[str, Any], url: str) -> Any:
    for e in no.get("extension", []):
        if e.get("url") == url:
            return next((v for k, v in e.items() if k.startswith("value")), None)
    return None


def _outcomes(saida: dict[str, Any]) -> list[dict[str, Any]]:
    if saida.get("resourceType") == "Bundle":
        recursos = [e.get("resource", {}) for e in saida.get("entry", [])]
        return [r for r in recursos if r.get("resourceType") == "OperationOutcome"]
    if saida.get("resourceType") == "OperationOutcome":
        return [saida]
    raise ValueError(f"saída inesperada do validador: {saida.get('resourceType')}")


def _mensagem(issue: dict[str, Any]) -> str:
    texto = str(issue.get("details", {}).get("text") or issue.get("diagnostics") or "").strip()
    # ids de recurso variam de um arquivo para outro e espalhariam a mesma mensagem
    return re.sub(r"\b(Patient|Encounter|Practitioner|Organization|Condition)/[\w.-]+", r"\1/{id}", texto)


def consolidar(amostra: Path, saidas: list[Path]) -> dict[str, Any]:
    arquivos = {p.name: p.parent.name for p in sorted(amostra.glob("*/*.json"))}
    issues: list[dict[str, Any]] = []
    vistos: set[str] = set()
    for caminho in saidas:
        for oo in _outcomes(json.loads(caminho.read_text(encoding="utf-8"))):
            nome = Path(str(_ext(oo, EXT_ARQUIVO) or "")).name
            if nome not in arquivos:
                raise ValueError(f"{caminho}: OperationOutcome sem arquivo conhecido ({nome!r})")
            vistos.add(nome)
            for issue in oo.get("issue", []):
                texto = _mensagem(issue)
                if issue.get("severity") == "information" and texto == "All OK":
                    continue
                issues.append(
                    {
                        "resourceType": arquivos[nome],
                        "file": nome,
                        "severity": issue.get("severity"),
                        "code": issue.get("code"),
                        "messageId": _ext(issue, EXT_ID_MSG),
                        "message": texto,
                        "expression": (issue.get("expression") or issue.get("location") or [None])[0],
                        "line": _ext(issue, EXT_LINHA),
                    }
                )
    faltando = sorted(set(arquivos) - vistos)
    if faltando:
        raise ValueError(f"o validador não devolveu resultado para {len(faltando)} arquivo(s): {faltando[:5]}")

    por_tipo: dict[str, dict[str, Any]] = {}
    for tipo in sorted({t for t in arquivos.values()}, key=lambda t: (ORDEM.index(t) if t in ORDEM else 99, t)):
        nomes = [n for n, t in arquivos.items() if t == tipo]
        do_tipo = [i for i in issues if i["resourceType"] == tipo]
        com_erro = {i["file"] for i in do_tipo if i["severity"] in ("fatal", "error")}
        contagem = Counter(i["severity"] for i in do_tipo)
        por_tipo[tipo] = {
            "validated": len(nomes),
            "valid": len(nomes) - len(com_erro),
            "errors": contagem["fatal"] + contagem["error"],
            "warnings": contagem["warning"],
            "information": contagem["information"],
            "top_messages": _top(do_tipo, 5),
        }

    declarados = 0
    for caminho in sorted(amostra.glob("Patient/*.json")):
        perfis = json.loads(caminho.read_text(encoding="utf-8")).get("meta", {}).get("profile", [])
        declarados += any("br-core-patient" in perfil for perfil in perfis)

    totais = {
        k: sum(v[k] for v in por_tipo.values()) for k in ("validated", "valid", "errors", "warnings", "information")
    }
    return {
        "summary": por_tipo,
        "totals": totais,
        "patients_declaring_br_core": declarados,
        "top_messages": _top(issues, 10),
        "issues": issues,
    }


def _top(issues: list[dict[str, Any]], n: int) -> list[dict[str, Any]]:
    grupos: dict[tuple[str, str], dict[str, Any]] = {}
    tipos: dict[tuple[str, str], set[str]] = defaultdict(set)
    for i in issues:
        chave = (i["severity"], i["message"])
        grupos.setdefault(chave, {"severity": i["severity"], "message": i["message"], "count": 0})["count"] += 1
        tipos[chave].add(i["resourceType"])
    ordenados = sorted(
        grupos.items(), key=lambda kv: (-kv[1]["count"], SEVERIDADES.index(kv[0][0] or "information"), kv[0][1])
    )
    return [{**g, "resourceTypes": sorted(tipos[k])} for k, g in ordenados[:n]]


def markdown(relatorio: dict[str, Any]) -> str:
    meta = relatorio["meta"]
    linhas = [
        "# Relatório de validação FHIR",
        "",
        "Gerado por `validator/run.sh`. Não edite à mão.",
        "",
        "| Item | Valor |",
        "|---|---|",
        f"| Data (UTC) | {meta['generated_at']} |",
        f"| Validador | HL7 FHIR Validator {meta.get('validator_version', '?')} |",
        f"| Versão FHIR | {meta.get('fhir_version', '4.0.1')} |",
        f"| IG para Patient | `{meta.get('brcore_ig', '?')}` (perfil `{meta.get('patient_profile', '?')}`) |",
        f"| Patient declarando o perfil BR Core | {relatorio.get('patients_declaring_br_core', '?')} de "
        f"{relatorio['summary'].get('Patient', {}).get('validated', 0)} (os demais validados como R4 base) |",
        f"| Servidor de terminologia | {meta.get('tx', '?')} |",
        f"| Dependências substituídas | `{meta.get('dep_overrides') or 'nenhuma'}` |",
        f"| Amostra | {meta.get('sample_size', '?')} por tipo; Practitioner e Organization completos |",
        "",
        "## Resultado por recurso",
        "",
        "| Recurso | Validados | Válidos | Erros | Avisos | Informativos |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for tipo, r in relatorio["summary"].items():
        linhas.append(
            f"| {tipo} | {r['validated']} | {r['valid']} | {r['errors']} | {r['warnings']} | {r['information']} |"
        )
    t = relatorio["totals"]
    linhas.append(
        f"| **Total** | **{t['validated']}** | **{t['valid']}** | **{t['errors']}** "
        f"| **{t['warnings']}** | **{t['information']}** |"
    )
    linhas += ["", "Válido = nenhuma issue de severidade `error` ou `fatal`.", ""]
    linhas += ["## 10 mensagens mais frequentes", ""]
    if relatorio["top_messages"]:
        linhas += ["| # | Severidade | Ocorrências | Recursos | Mensagem |", "|---:|---|---:|---|---|"]
        for n, m in enumerate(relatorio["top_messages"], 1):
            texto = m["message"].replace("|", "\\|").replace("\n", " ")
            linhas.append(f"| {n} | {m['severity']} | {m['count']} | {', '.join(m['resourceTypes'])} | {texto} |")
    else:
        linhas.append("Nenhuma issue além de `All OK`.")
    linhas += ["", "Avisos aceitos e o motivo de cada um: ADRs em `docs/adr/` (ver `docs/conformidade.md`).", ""]
    return "\n".join(linhas)


def imprimir_grupos(issues: list[dict[str, Any]], severidades: tuple[str, ...]) -> None:
    """Lista cada mensagem distinta (com um exemplo) para diagnóstico no log do CI."""
    grupos: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for i in issues:
        if i["severity"] in severidades:
            grupos[(i["severity"], i["resourceType"], i["message"])].append(i)
    if not grupos:
        return
    print("\nMensagens por severidade e recurso (ocorrências, exemplo):")
    for (sev, tipo, msg), lista in sorted(grupos.items(), key=lambda kv: (SEVERIDADES.index(kv[0][0]), kv[0][1])):
        exemplo = lista[0]
        print(f"- [{sev}] {tipo} x{len(lista)}: {msg}")
        print(f"    ex.: {exemplo['file']} em {exemplo['expression']}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("amostra", type=Path)
    parser.add_argument("saidas", type=Path, nargs="+")
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--md", type=Path, required=True)
    parser.add_argument("--meta", action="append", default=[], help="chave=valor gravado no cabeçalho")
    args = parser.parse_args()

    relatorio = consolidar(args.amostra, args.saidas)
    meta: dict[str, Any] = dict(item.split("=", 1) for item in args.meta)
    meta["generated_at"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    relatorio = {"meta": meta, **relatorio}
    args.json.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.md.write_text(markdown(relatorio), encoding="utf-8")

    print(markdown(relatorio).split("## 10 mensagens")[0].split("## Resultado por recurso")[1].strip())
    erros = relatorio["totals"]["errors"]
    imprimir_grupos(relatorio["issues"], ("fatal", "error", "warning"))
    if erros:
        print(f"\nFALHOU: {erros} issue(s) de severidade error/fatal (detalhes em {args.json})", file=sys.stderr)
        return 1
    print("\nOK: nenhuma issue de severidade error/fatal")
    return 0


if __name__ == "__main__":
    sys.exit(main())
