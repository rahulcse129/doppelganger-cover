"""Validate CPU contracts without downloading or calling a model."""

import argparse
import json
from pathlib import Path

from src.config import load_config
from src.schema import Invoice, VerificationResult


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/eval.yaml"))
    parser.add_argument("--examples", type=Path, default=Path("examples"))
    parser.add_argument("--export-schemas", type=Path)
    parser.add_argument("--require-frozen", action="store_true")
    args = parser.parse_args()
    config = load_config(args.config)
    examples = sorted(args.examples.glob("invoice.*.json"))
    if not examples:
        parser.error("no invoice contract examples found")
    for path in examples:
        Invoice.model_validate_json(path.read_text(encoding="utf-8"))
    if args.export_schemas:
        args.export_schemas.mkdir(parents=True, exist_ok=True)
        for name, model in (("invoice", Invoice), ("verification_result", VerificationResult)):
            schema = model.model_json_schema(mode="validation")
            (args.export_schemas / f"{name}.schema.json").write_text(
                json.dumps(schema, indent=2) + "\n", encoding="utf-8"
            )
    blockers = config.blockers()
    print(json.dumps({
        "phase": 0,
        "contract_validation": "passed",
        "validated_examples": len(examples),
        "inference_performed": False,
        "evaluation_ready": not blockers,
        "evaluation_blockers": blockers,
    }, indent=2))
    return 1 if args.require_frozen and blockers else 0


if __name__ == "__main__":
    raise SystemExit(main())
