"""External GitHub execution evidence and Layer 1/Layer 2 join gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from ailig.ci_execution_evidence_0_1 import (
    PAIR_SCHEMA,
    evaluate_required_pair_0_1,
    validate_execution_evidence_0_1,
)
from ailig.ci_github_execution_collector_0_1 import (
    collect_github_job_execution_evidence_0_1,
)
from ailig.conformance_shard import (
    EVIDENCE_SCHEMA as SHARD_EVIDENCE_SCHEMA,
    python_conformance_artifact_name_0_1,
)
from ailig.validator import ValidationError


GATE_SCHEMA = "ailig.ci-layered-python-platform-gate/0.1"
AUDITED_STEP = "Run deterministic Python conformance shard"


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _sha256_path(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_semantic_by_index(
    directory: Path,
    *,
    platform: str,
    shard_count: int,
) -> dict[int, tuple[dict[str, Any], Path]]:
    records: dict[int, tuple[dict[str, Any], Path]] = {}
    for path in sorted(directory.rglob("*.json")) if directory.exists() else []:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise RuntimeError(f"invalid semantic evidence file {path}: {error}") from error
        if value.get("schema") != SHARD_EVIDENCE_SCHEMA:
            continue
        if value.get("platform") != platform:
            raise RuntimeError(f"semantic evidence platform mismatch in {path}")
        index = value.get("shard_index")
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < shard_count:
            raise RuntimeError(f"invalid semantic shard index in {path}: {index!r}")
        if index in records:
            raise RuntimeError(f"duplicate semantic evidence for shard {index}")
        records[index] = (value, path)
    return records


def _read_internal_by_index(
    directory: Path,
    *,
    platform: str,
    shard_count: int,
) -> dict[int, dict[str, Any]]:
    records: dict[int, dict[str, Any]] = {}
    prefix = f"{platform}:"
    for path in sorted(directory.rglob("*.json")) if directory.exists() else []:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            value = validate_execution_evidence_0_1(raw)
        except (OSError, json.JSONDecodeError, ValidationError) as error:
            raise RuntimeError(f"invalid internal execution evidence {path}: {error}") from error
        if value["layer"] != "internal" or value["source"] != "ailig-job":
            raise RuntimeError(f"non-internal evidence in internal directory: {path}")
        shard_id = value.get("shard_id")
        if not isinstance(shard_id, str) or not shard_id.startswith(prefix):
            raise RuntimeError(f"internal evidence platform mismatch in {path}")
        suffix = shard_id[len(prefix):]
        if not suffix.isdigit():
            raise RuntimeError(f"invalid internal shard identity in {path}")
        index = int(suffix)
        if not 0 <= index < shard_count:
            raise RuntimeError(f"internal shard index out of range in {path}")
        if index in records:
            raise RuntimeError(f"duplicate internal execution evidence for shard {index}")
        records[index] = value
    return records


def _audited_execution_started(job: dict[str, Any]) -> bool:
    steps = job.get("steps", [])
    if not isinstance(steps, list):
        return False
    return any(
        isinstance(step, dict)
        and step.get("name") == AUDITED_STEP
        and step.get("status") in {"in_progress", "completed"}
        for step in steps
    )


def build_layered_python_platform_gate_0_1(
    run: dict[str, Any],
    jobs: list[dict[str, Any]],
    *,
    platform: str,
    shard_count: int,
    semantic_evidence_dir: Path,
    internal_evidence_dir: Path,
    external_output_dir: Path,
    pair_output_dir: Path,
    output: Path,
) -> int:
    if not isinstance(run, dict):
        raise RuntimeError("workflow run payload must be an object")
    if not isinstance(jobs, list) or any(not isinstance(job, dict) for job in jobs):
        raise RuntimeError("workflow jobs payload must be an array of objects")
    if shard_count <= 0:
        raise RuntimeError("shard_count must be positive")

    semantic = _read_semantic_by_index(
        semantic_evidence_dir,
        platform=platform,
        shard_count=shard_count,
    )
    internal = _read_internal_by_index(
        internal_evidence_dir,
        platform=platform,
        shard_count=shard_count,
    )

    jobs_by_name: dict[str, dict[str, Any]] = {}
    for job in jobs:
        name = job.get("name")
        if not isinstance(name, str):
            continue
        if name in jobs_by_name:
            raise RuntimeError(f"duplicate GitHub job name in API payload: {name}")
        jobs_by_name[name] = job

    pairs: list[dict[str, Any]] = []
    external_hashes: list[str] = []
    failure_layers: list[str] = []

    for index in range(shard_count):
        job_name = f"python conformance ({platform}, shard {index})"
        job = jobs_by_name.get(job_name)
        if job is None:
            job = {
                "id": None,
                "name": job_name,
                "status": "unknown",
                "conclusion": None,
                "started_at": None,
                "completed_at": None,
                "steps": [],
            }

        semantic_sha: str | None = None
        semantic_item = semantic.get(index)
        if semantic_item is not None and _audited_execution_started(job):
            semantic_sha = _sha256_path(semantic_item[1])

        external = collect_github_job_execution_evidence_0_1(
            run,
            job,
            expected_artifact=python_conformance_artifact_name_0_1(
                platform,
                index,
                int(run["run_attempt"]),
            ),
            execution_step_names=[AUDITED_STEP],
            shard_id=f"{platform}:{index}",
            evidence_artifact_sha256=semantic_sha,
        )
        internal_value = internal.get(index)
        pair = evaluate_required_pair_0_1(external, internal_value)

        _write_json(external_output_dir / f"external-{index}.json", external)
        _write_json(pair_output_dir / f"pair-{index}.json", pair)
        external_hashes.append(external["envelope_sha256"])
        pairs.append(pair)
        if pair["failure_layer"] is not None:
            failure_layers.append(pair["failure_layer"])

    passed = all(pair["passed"] for pair in pairs)
    gate = {
        "schema": GATE_SCHEMA,
        "platform": platform,
        "shard_count": shard_count,
        "repository": run.get("repository", {}).get("full_name"),
        "commit_sha": run.get("head_sha"),
        "workflow": run.get("name"),
        "workflow_run_id": run.get("id"),
        "run_attempt": run.get("run_attempt"),
        "external_envelope_sha256": external_hashes,
        "pair_identity_sha256": [pair["identity_sha256"] for pair in pairs],
        "failure_layers": failure_layers,
        "successful": passed,
    }
    _write_json(output, gate)
    return 0 if passed else 1


def _github_json(url: str, token: str) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "ailig-ci-execution-evidence-0.1",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception as error:
        raise RuntimeError(f"GitHub API request failed for {url}: {error}") from error


def collect_live_github_gate_0_1(
    *,
    repository: str,
    run_id: int,
    run_attempt: int,
    platform: str,
    shard_count: int,
    semantic_evidence_dir: Path,
    internal_evidence_dir: Path,
    external_output_dir: Path,
    pair_output_dir: Path,
    output: Path,
    token: str,
    api_url: str,
) -> int:
    quoted_repo = urllib.parse.quote(repository, safe="/")
    run_url = f"{api_url}/repos/{quoted_repo}/actions/runs/{run_id}"
    jobs_url = (
        f"{api_url}/repos/{quoted_repo}/actions/runs/{run_id}"
        f"/attempts/{run_attempt}/jobs?per_page=100"
    )
    run = _github_json(run_url, token)
    jobs_payload = _github_json(jobs_url, token)
    jobs = jobs_payload.get("jobs")
    if not isinstance(jobs, list):
        raise RuntimeError("GitHub jobs API payload has no jobs array")
    if run.get("id") != run_id:
        raise RuntimeError("GitHub run id mismatch")
    if run.get("run_attempt") != run_attempt:
        raise RuntimeError("GitHub run attempt mismatch")
    if run.get("repository", {}).get("full_name") != repository:
        raise RuntimeError("GitHub repository mismatch")
    return build_layered_python_platform_gate_0_1(
        run,
        jobs,
        platform=platform,
        shard_count=shard_count,
        semantic_evidence_dir=semantic_evidence_dir,
        internal_evidence_dir=internal_evidence_dir,
        external_output_dir=external_output_dir,
        pair_output_dir=pair_output_dir,
        output=output,
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AILIG external/internal CI evidence join")
    parser.add_argument("--repository", required=True)
    parser.add_argument("--run-id", type=int, required=True)
    parser.add_argument("--run-attempt", type=int, required=True)
    parser.add_argument("--platform", required=True)
    parser.add_argument("--shard-count", type=int, required=True)
    parser.add_argument("--semantic-evidence-dir", type=Path, required=True)
    parser.add_argument("--internal-evidence-dir", type=Path, required=True)
    parser.add_argument("--external-output-dir", type=Path, required=True)
    parser.add_argument("--pair-output-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is required")
    api_url = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
    try:
        return collect_live_github_gate_0_1(
            repository=args.repository,
            run_id=args.run_id,
            run_attempt=args.run_attempt,
            platform=args.platform,
            shard_count=args.shard_count,
            semantic_evidence_dir=args.semantic_evidence_dir,
            internal_evidence_dir=args.internal_evidence_dir,
            external_output_dir=args.external_output_dir,
            pair_output_dir=args.pair_output_dir,
            output=args.output,
            token=token,
            api_url=api_url,
        )
    except (RuntimeError, ValueError) as error:
        print(str(error))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
