"""Read-only, hash-bound M0 capability inventory; not a semantic promotion gate."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from typing import Any

from ailig.normative_matrix_0_1 import build_normative_matrix
from ailig.profile_compatibility_matrix_0_3 import load_profile_compatibility_matrix_0_3
from ailig.memory_json_0_4 import equal
from ailig.validator import ValidationError, canonical_hash

REPO = Path(__file__).resolve().parents[1]
CATALOG = REPO / "ailig/language_inventory_catalog_0_1.json"
EVIDENCE = REPO / "ailig/evidence/language_inventory_0_1.json"
REFERENCE = REPO / "docs/AILIG_LANGUAGE_REFERENCE.md"
PROFILES = {"pure", "hosted", "systems", "freestanding"}
LAYERS = ("source", "cir", "python", "rust", "tests", "contracts")
FIELDS = {"id", "title", "milestone", "status", "promotion", "source_profiles",
          "semantic_profiles", "native_backend", "limits", "next_action", *LAYERS}
STATUSES = {"executable-subset", "partial", "descriptor-only", "missing", "tooling"}
PROMOTIONS = {"shared-core", "normative-extension", "experimental", "not-implemented", "tooling"}
LEGACY_OPS = {"device.mmio.read", "fs.read", "fs.write", "http.respond", "net.listen", "result.return"}
HISTORICAL = {
    "ailig/spec/AILIG_0_1.md": "Bootstrap 0.1 only; registry 0.3 supersedes the earlier operation registry.",
    "ailig/spec/TYPE_SYSTEM_0_2.md": "Versioned design; integration-pending statements do not describe every later executable layer.",
    "ailig/spec/TYPED_FUNCTION_BODY_0_3.md": "Initial bounded body contract, not the complete current structured opcode surface.",
    "ailig/spec/STRUCTURED_CONTROL_FLOW_0_3.md": "Acyclic core; separate bounded loop plans 0.4 also exist.",
    "ailig/spec/ALGEBRAIC_VALUE_SEMANTICS_0_3.md": "Earlier promotion notes; consult current shared profile freeze for admitted constructors/operations.",
    "ailig/spec/RESULT_SEMANTICS_0_3.md": "Current shared freeze includes Result; exceptions/panic policy for systems remains separate.",
    "ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md": "Unchecked aggregate gates may contain implemented slices; they are not an absence inventory.",
    "docs/history/AILIG_RESEARCH_AND_ROADMAP_BEFORE_2026_11_01.md": "Historical roadmap, not active delivery obligations.",
}


def _read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _file(path: str) -> dict[str, str]:
    if not isinstance(path, str):
        raise ValidationError("inventory", "unsafe evidence path")
    pure = PurePosixPath(path)
    if (not path or "\\" in path or pure.is_absolute() or pure.as_posix() != path
            or ":" in path or any(p in {".", ".."} for p in path.split("/"))):
        raise ValidationError("inventory", "unsafe evidence path")
    full = REPO / pure
    if not full.is_file() or not full.resolve().is_relative_to(REPO.resolve()):
        raise ValidationError(path, "evidence file missing or outside repository")
    data = full.read_bytes()
    data.decode("utf-8")
    # Rust text=auto sources may be CRLF in Windows working trees. This binds
    # portable source content, not an OS file byte attestation.
    return {"path": path, "hash_mode": "utf8-lf", "sha256": hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()}


def validate_catalog(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {"review_baseline", "features"}:
        raise ValidationError("catalog", "invalid catalog members")
    if not isinstance(value["review_baseline"], str) or not re.fullmatch(r"[0-9a-f]{40}", value["review_baseline"]):
        raise ValidationError("catalog", "invalid review baseline")
    if not isinstance(value["features"], list) or not value["features"]:
        raise ValidationError("catalog", "features must be nonempty")
    seen: set[str] = set()
    for f in value["features"]:
        if not isinstance(f, dict) or set(f) != FIELDS:
            raise ValidationError("catalog", "invalid feature members")
        if not isinstance(f["id"], str) or not re.fullmatch(r"[a-z][a-z0-9-]+", f["id"]) or f["id"] in seen:
            raise ValidationError("catalog", "invalid or duplicate feature id")
        seen.add(f["id"])
        if (not all(isinstance(f[k], str) for k in ("status", "promotion", "milestone", "native_backend"))
                or f["status"] not in STATUSES or f["promotion"] not in PROMOTIONS
                or not re.fullmatch(r"M[0-9]", f["milestone"])):
            raise ValidationError(f["id"], "unknown feature state")
        if f["native_backend"] not in {"absent", "not-applicable", "experimental"}:
            raise ValidationError(f["id"], "unknown native backend state")
        for field in ("title", "limits", "next_action"):
            if not isinstance(f[field], str) or not f[field].strip():
                raise ValidationError(f["id"], f"missing {field}")
        for field in ("source_profiles", "semantic_profiles"):
            items = f[field]
            if (not isinstance(items, list) or any(not isinstance(p, str) for p in items)
                    or len(items) != len(set(items)) or not set(items) <= PROFILES):
                raise ValidationError(f["id"], "invalid profiles")
        for layer in LAYERS:
            paths = f[layer]
            if not isinstance(paths, list) or any(not isinstance(p, str) for p in paths) or len(paths) != len(set(paths)):
                raise ValidationError(f["id"], "invalid witness list")
            for path in paths:
                _file(path)
        if not f["contracts"]:
            raise ValidationError(f["id"], "missing scope contract")
        if f["native_backend"] == "experimental" and (
            f["status"] != "partial" or f["promotion"] != "experimental"
            or not f["python"] or not f["tests"]
        ):
            raise ValidationError(f["id"], "experimental native backend requires implementation and fixture evidence")
        if f["status"] == "executable-subset" and not (f["python"] and f["rust"] and f["tests"]):
            raise ValidationError(f["id"], "execution claim lacks independent witnesses")
        if f["promotion"] == "shared-core" and f["id"] != "shared-core":
            raise ValidationError(f["id"], "shared freeze must remain explicitly scoped")
        if f["status"] == "missing" and f["promotion"] != "not-implemented":
            raise ValidationError(f["id"], "missing feature cannot claim promotion")
    return value


def _operation_owner(name: str, admissions: dict[str, list[str]], frozen: set[str]) -> str:
    if name in frozen:
        return "shared-core"
    if name.startswith("atomic.") and name in admissions.get("structured_memory_0_4", []):
        return "systems-hardware"
    if name in admissions.get("structured_memory_0_4", []):
        return "reference-pointer-slice"
    for admission, owner in (("recursive_graph_0_4", "recursive-indexed-graphs"),
                             ("indirect_call_0_4", "indirect-call-tables"),
                             ("systems_integer_0_4", "systems-integer-operations"),
                             ("char_semantics_0_3", "unicode-char"),
                             ("soft_float_structured_0_4", "reproducible-soft-floats"),
                             ("memory_temporal_0_3", "memory-lifecycle"),
                             ("memory_unsafe_0_3", "unsafe-descriptors")):
        if name in admissions[admission]:
            return owner
    if name in LEGACY_OPS:
        return "legacy-effect-protocol"
    raise ValidationError(name, "unreviewed operation: update capability mapping explicitly")


def _type_owner(name: str, frozen: set[str]) -> str:
    if name in frozen:
        return "shared-core"
    if name in {"graph", "graph-ref"}:
        return "recursive-indexed-graphs"
    if name == "char":
        return "unicode-char"
    if name in {"f32", "f64"}:
        return "reproducible-soft-floats"
    if name in {"reference", "pointer", "slice"}:
        return "reference-pointer-slice"
    if name in {"unit", "address"}:
        return "unit-address"
    raise ValidationError(name, "unreviewed type: update capability mapping explicitly")


def build_language_inventory(catalog: dict[str, Any] | None = None) -> dict[str, Any]:
    catalog = validate_catalog(copy.deepcopy(catalog if catalog is not None else _read(CATALOG)))
    matrix = build_normative_matrix()
    freeze = load_profile_compatibility_matrix_0_3()["shared_core"]
    registry = _read(REPO / "ailig/spec/OPERATION_REGISTRY_0_3.json")
    types = _read(REPO / "ailig/spec/LANGUAGE_TYPE_REGISTRY_0_3.json")
    ids = {f["id"] for f in catalog["features"]}
    operations = []
    for name, op in sorted(registry["operations"].items()):
        owner = _operation_owner(name, registry["admission_sets"], set(freeze["operations"]))
        operations.append({"id": name, "feature": owner, "declared_profiles": op["profiles"],
                           "effects": op["effects"], "frozen": name in freeze["operations"],
                           "admissions": sorted(k for k, v in registry["admission_sets"].items() if name in v)})
    type_rows = []
    for kind, key in (("primitive", "primitive_types"), ("constructor", "constructors")):
        for t in types[key]:
            owner = _type_owner(t["id"], set(freeze[key]))
            type_rows.append({"id": t["id"], "kind": kind, "feature": owner,
                              "declared_profiles": t["profiles"], "frozen": t["id"] in freeze[key]})
    required = {row["feature"] for row in operations + type_rows}
    if not required <= ids:
        raise ValidationError("catalog", "missing operation/type owner features")
    sources = sorted({*REPO.glob("ailig/*.py"), *REPO.glob("ailig/tests/test_*.py"),
                      *REPO.glob("ailig/validator-rs/src/**/*.rs"), *REPO.glob("ailig/validator-rs/tests/*.rs")})
    features = []
    for feature in sorted(catalog["features"], key=lambda f: f["id"]):
        f = dict(feature)
        f["evidence"] = {layer: [_file(p) for p in f.pop(layer)] for layer in LAYERS}
        features.append(f)
    unsigned = {
        "format": "ailig.language-inventory/0.1", "review_baseline": catalog["review_baseline"],
        "catalog_sha256": canonical_hash(catalog), "generator": _file("ailig/language_inventory_0_1.py"),
        "normative_matrix_sha256": matrix["matrix_sha256"],
        "features": features, "operations": operations,
        "types": sorted(type_rows, key=lambda r: (r["kind"], r["id"])),
        "source_tree": [_file(p.relative_to(REPO).as_posix()) for p in sources],
        "historical_scope": [{**_file(p), "scope": scope} for p, scope in sorted(HISTORICAL.items())],
        "semantic_gaps": matrix["semantic_gaps"],
        "policy": {"promotes_semantics": False, "test_files_are_run_evidence": False,
                   "registry_admission_proves_execution": False,
                   "native_codegen_available": any(f["native_backend"] == "experimental" for f in features),
                   "file_hash_mode": "UTF-8 content with CRLF normalized to LF; not raw file attestation",
                   "ci_status": "external-exact-head-evidence-required"},
        "read_only": True,
    }
    return {**unsigned, "inventory_sha256": canonical_hash(unsigned)}


def validate_language_inventory(value: Any) -> dict[str, Any]:
    if not equal(build_language_inventory(), value):
        raise ValidationError("inventory", "stale or tampered language inventory")
    return value


def render_reference(inventory: dict[str, Any]) -> str:
    text = ["# AILIG — referência consolidada de capacidades", "",
            "Gerado por `python -m ailig.language_inventory_0_1 --write`. Não editar manualmente.", "",
            "Este índice liga recurso, fonte, CIR, execução, perfis e testes. Arquivos de teste são",
            "testemunhos de cobertura. O resultado de cada execução depende da revisão testada.",
            ("O backend nativo experimental emite ELF64 para Linux x86-64 no subconjunto documentado."
             if inventory["policy"]["native_codegen_available"] else
             "O catálogo não registra um backend nativo disponível."),
            "Nenhuma promoção decorre deste inventário.", "",
            "Perfis indicam escopo declarado/revisado, não suporte integral; estado e limites",
            "qualificam cada recurso. Uma lista de fonte vazia também pode significar API/plano externo.", "",
            "Hashes de arquivos vinculam texto UTF-8 com CRLF normalizado para LF; não são",
            "atestação dos bytes físicos nem assinatura. A matriz normativa mantém sua política própria.", "",
            "Autoridades: [Charter](../ailig/spec/CHARTER.md), [freeze](../ailig/spec/PROFILE_COMPATIBILITY_FREEZE_0_3.md),",
            "[roadmap](../AILIG_RESEARCH_AND_ROADMAP.md), [ADR do alvo](../ailig/adr/0008-initial-systems-target-and-backend-order.md).", "",
            f"Inventário: `{inventory['inventory_sha256']}`. Matriz: `{inventory['normative_matrix_sha256']}`.", "",
            f"Cobertura: {len(inventory['features'])} grupos, {len(inventory['operations'])} operações e {len(inventory['types'])} tipos/construtores declarados.", "",
            "## Índice por recurso", "", "| Recurso | Marco | Estado | Promoção | Fonte | Perfis declarados/escopo |",
            "|---|---|---|---|---|---|"]
    for f in inventory["features"]:
        text.append(f"| [{f['id']}](#{f['id']}) | {f['milestone']} | {f['status']} | {f['promotion']} | {', '.join(f['source_profiles']) or 'ausente/não aplicável'} | {', '.join(f['semantic_profiles']) or 'não implementados'} |")
    for f in inventory["features"]:
        text += ["", f"## {f['id']}", "", f["title"], "", f"Limite: {f['limits']}", "",
                 f"Próximo: {f['next_action']}", "", f"Backend nativo AILIG: `{f['native_backend']}`.", ""]
        for layer, refs in f["evidence"].items():
            links = ", ".join(f"[{r['path']}](../{r['path']})" for r in refs) or "ausente/não aplicável (ver limite)"
            text.append(f"- {layer}: {links}")
    text += ["", "## Escopo de documentos históricos", ""]
    for item in inventory["historical_scope"]:
        text.append(f"- [{item['path']}](../{item['path']}): {item['scope']}")
    text += ["", "## Revalidação", "", "```text", "python -m ailig.normative_matrix_0_1 --check",
             "python -m ailig.language_inventory_0_1 --check", "```", "",
             "JSON completo com hashes, operações e tipos: [inventário](../ailig/evidence/language_inventory_0_1.json).", ""]
    return "\n".join(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    try:
        inventory = build_language_inventory()
        outputs = {EVIDENCE: json.dumps(inventory, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                   REFERENCE: render_reference(inventory)}
        for path, expected in outputs.items():
            if args.write:
                path.write_text(expected, encoding="utf-8", newline="\n")
            elif path.read_bytes() != expected.encode("utf-8"):
                raise ValidationError(str(path), "inventory/reference is stale")
        print(f"{'wrote' if args.write else 'verified'} language inventory {inventory['inventory_sha256']} features={len(inventory['features'])}")
        return 0
    except (OSError, ValueError, TypeError, KeyError, ValidationError) as error:
        print(str(error))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
