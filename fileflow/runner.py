from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .constants import POLICY_VERSION
from .contracts import ContractError
from .coordinator import Coordinator, load_case, write_output
from .model_client import OllamaModelClient
from .repository import OlistRepository
from .tracing import TraceLogger


def discover_cases(input_dir: str | Path, allow_partial: bool = False) -> list[Path]:
    paths = sorted(Path(input_dir).glob("EC_*.json"))
    if allow_partial:
        if not paths:
            raise ContractError(f"No EC_*.json files found in {input_dir}")
        return paths
    expected = [f"EC_{number:03d}.json" for number in range(1, 51)]
    actual = [path.name for path in paths]
    if actual != expected:
        missing = sorted(set(expected) - set(actual))
        unexpected = sorted(set(actual) - set(expected))
        raise ContractError(
            f"Expected exactly EC_001.json..EC_050.json; "
            f"missing={missing}, unexpected={unexpected}"
        )
    return paths


def run_batch(
    data_dir: str | Path,
    input_dir: str | Path,
    output_dir: str | Path,
    trace_path: str | Path,
    metadata_path: str | Path,
    model: OllamaModelClient,
    allow_partial: bool = False,
    clean_output: bool = True,
) -> dict[str, Any]:
    case_paths = discover_cases(input_dir, allow_partial=allow_partial)
    cases = [load_case(path) for path in case_paths]
    if model.mode == "required":
        model.health()
    repository = OlistRepository(data_dir)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    if clean_output:
        for stale in output_path.glob("EC_*.json"):
            stale.unlink()

    trace = TraceLogger(trace_path, reset=True)
    coordinator = Coordinator(repository, model, trace)
    started = datetime.now(timezone.utc)
    trace.emit(
        "batch_started",
        sender="batch_runner",
        recipient="coordinator",
        payload={
            "case_count": len(cases),
            "model": model.metadata(),
            "policy_version": POLICY_VERSION,
        },
    )
    issue_counts: dict[str, int] = {}
    for case, case_path in zip(cases, case_paths):
        try:
            output = coordinator.resolve(case)
            write_output(output_path / case_path.name, output)
            issue = output["assessment"]["primary_issue"]
            issue_counts[issue] = issue_counts.get(issue, 0) + 1
        except Exception as exc:
            trace.emit(
                "case_failed",
                case.case_id,
                "coordinator",
                "batch_runner",
                {"error_type": type(exc).__name__, "error": str(exc)},
            )
            raise
    finished = datetime.now(timezone.utc)
    trace.emit(
        "batch_completed",
        sender="coordinator",
        recipient="batch_runner",
        payload={"case_count": len(cases), "issue_counts": issue_counts},
    )
    metadata = {
        "system": "fileflow-dispute-agents",
        "version": "2.0.0",
        "framework": "custom Pydantic typed multi-agent orchestration",
        "runtime": "Python 3.11+ with Pydantic 2 and local Ollama",
        "model": model.metadata(),
        "policy_version": POLICY_VERSION,
        "cases_processed": len(cases),
        "issue_counts": issue_counts,
        "started_at": started.isoformat(),
        "finished_at": finished.isoformat(),
        "trace_format": "JSONL",
    }
    metadata_destination = Path(metadata_path)
    metadata_destination.parent.mkdir(parents=True, exist_ok=True)
    metadata_destination.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return metadata
