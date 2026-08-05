from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

from .constants import ALLOWED_LOCAL_MODELS, DEFAULT_MODEL
from .contracts import ContractError
from .coordinator import load_case
from .model_client import ModelConfigurationError, OllamaModelClient
from .repository import OlistRepository
from .runner import discover_cases, run_batch
from .agents.verifier import VerifierAgent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fileflow", description="Olist multi-agent dispute resolution pipeline"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    run = subparsers.add_parser("run", help="Resolve all input cases")
    run.add_argument("--data-dir", default="data")
    run.add_argument("--input-dir", default="input")
    run.add_argument("--output-dir", default="output")
    run.add_argument("--trace", default="logging/trace.jsonl")
    run.add_argument("--metadata", default="logging/metadata.json")
    run.add_argument("--model", choices=sorted(ALLOWED_LOCAL_MODELS), default=DEFAULT_MODEL)
    run.add_argument(
        "--llm-mode", choices=["required", "optional", "off"], default="required"
    )
    run.add_argument("--allow-partial", action="store_true")
    run.add_argument("--keep-existing-output", action="store_true")

    check = subparsers.add_parser("check-model", help="Check local Ollama and model")
    check.add_argument("--model", choices=sorted(ALLOWED_LOCAL_MODELS), default=DEFAULT_MODEL)

    validate = subparsers.add_parser("validate", help="Validate existing outputs")
    validate.add_argument("--data-dir", default="data")
    validate.add_argument("--input-dir", default="input")
    validate.add_argument("--output-dir", default="output")
    validate.add_argument("--allow-partial", action="store_true")

    package = subparsers.add_parser("package", help="Create submission ZIP")
    package.add_argument("--output-dir", default="output")
    package.add_argument("--zip", default="submission_output.zip")
    return parser


def command_run(args: argparse.Namespace) -> int:
    model = OllamaModelClient(args.model, args.llm_mode)
    metadata = run_batch(
        args.data_dir,
        args.input_dir,
        args.output_dir,
        args.trace,
        args.metadata,
        model,
        allow_partial=args.allow_partial,
        clean_output=not args.keep_existing_output,
    )
    print(json.dumps(metadata, ensure_ascii=False, indent=2))
    return 0


def command_check_model(args: argparse.Namespace) -> int:
    result = OllamaModelClient(args.model, "required").health()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def command_validate(args: argparse.Namespace) -> int:
    case_paths = discover_cases(args.input_dir, allow_partial=args.allow_partial)
    repository = OlistRepository(args.data_dir)
    model = OllamaModelClient(DEFAULT_MODEL, "off")
    verifier = VerifierAgent(repository, model)
    for case_path in case_paths:
        case = load_case(case_path)
        output_path = Path(args.output_dir) / case_path.name
        if not output_path.exists():
            raise ContractError(f"Missing output: {output_path}")
        output = json.loads(output_path.read_text(encoding="utf-8"))
        verifier.run(case, output)
    print(f"Validated {len(case_paths)} output files successfully.")
    return 0


def command_package(args: argparse.Namespace) -> int:
    output_dir = Path(args.output_dir)
    expected = [f"EC_{number:03d}.json" for number in range(1, 51)]
    actual = sorted(path.name for path in output_dir.glob("*.json"))
    if actual != expected:
        raise ContractError("Output directory must contain exactly EC_001.json..EC_050.json")
    destination = Path(args.zip)
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in expected:
            archive.write(output_dir / name, arcname=name)
    print(f"Created {destination} with 50 JSON files.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "run":
            return command_run(args)
        if args.command == "check-model":
            return command_check_model(args)
        if args.command == "validate":
            return command_validate(args)
        if args.command == "package":
            return command_package(args)
        raise AssertionError("unreachable")
    except (ContractError, ModelConfigurationError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
