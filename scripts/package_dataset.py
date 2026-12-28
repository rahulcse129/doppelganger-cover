"""Package a validated frozen dataset, including a runtime-only handoff archive."""

import argparse
from pathlib import Path
import zipfile

from scripts.validate_dataset import validate_dataset


def package_dataset(root, output_dir):
    root, output_dir = Path(root), Path(output_dir)
    validate_dataset(root)
    output_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for name, runtime_only in (("morphbench-india-v1-full.zip", False), ("morphbench-india-v1-runtime.zip", True)):
        target = output_dir / name
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    relative = path.relative_to(root).as_posix()
                    if runtime_only and not relative.startswith("runtime/"):
                        continue
                    entry = zipfile.ZipInfo(relative, date_time=(2026, 12, 27, 0, 0, 0))
                    entry.compress_type = zipfile.ZIP_DEFLATED
                    archive.writestr(entry, path.read_bytes())
        results.append(target)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/generated/morphbench-india-v1"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/generated/packages"))
    args = parser.parse_args()
    for path in package_dataset(args.dataset, args.output_dir):
        print(path)


if __name__ == "__main__":
    main()
