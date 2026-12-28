"""Inspect setup without loading weights or requiring torch."""

import argparse
import json
from pathlib import Path

from src.phase1 import preflight, write_json


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, default=Path(".cache/huggingface"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = preflight(args.cache_dir)
    if args.output:
        write_json(args.output, report)
    print(json.dumps(report, indent=2))
    return 1 if report["blockers"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
