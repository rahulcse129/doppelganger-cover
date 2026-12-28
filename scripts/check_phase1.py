"""Check genuine Phase 1 artifacts; never infer manual review or a restart."""

import argparse
import json
from pathlib import Path

from src.phase1 import InferenceConfig, SetupError, canonical, digest, load_record, make_cache_key, write_json


def check_gate(run_dir: Path) -> dict:
    blockers = []

    def read(name, default=None):
        path = run_dir / name
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default

    profile = read("gpu_profile.json", {})
    request = read("run_config.json", {})
    runtime = read("runtime.json", {})
    verified_ids = set()
    verified_smoke_ids = set()
    try:
        config = InferenceConfig.model_validate(request["config"])
        runtime_sha = runtime["sha256"]
        if runtime_sha != digest(canonical(runtime["identity"])):
            raise ValueError("runtime changed")
        image_hashes = [value for _, value in sorted(request["images"].items())]
        if len(image_hashes) != 3:
            raise ValueError("wrong smoke count")
        slots = [(f"smoke/{i}", sha) for i, sha in enumerate(image_hashes)] + [
            (f"profile/{i}", image_hashes[i % 3]) for i in range(config.profile_runs)
        ]
        for slot, image_sha in slots:
            key = make_cache_key(image_sha, request["prompt_sha256"], config, runtime_sha, slot)
            expected = {"image_sha256": image_sha, "prompt_sha256": request["prompt_sha256"],
                        "revision": config.revision, "runtime_sha256": runtime_sha, "slot": slot}
            record = load_record(run_dir / "records", key, expected)
            if (not record or record.get("error") is not None
                    or record.get("latency_ms", 0) <= 0):
                raise ValueError("missing successful measured record")
            verified_ids.add(record["record_id"])
            if slot.startswith("smoke/"):
                verified_smoke_ids.add(record["record_id"])
        if len(verified_ids) != len(slots):
            raise ValueError("inference record IDs are not distinct")
    except (KeyError, ValueError, TypeError, SetupError):
        blockers.append("Complete, intact actual inference checkpoints are missing")
    if profile.get("completed_smoke_calls") != 3:
        blockers.append("Three genuine smoke calls are missing")
    if profile.get("completed_profile_calls", 0) < 10:
        blockers.append("Ten warmed profile calls are missing")
    if profile.get("errors") or not profile:
        blockers.append("The inference proof is missing or contains errors")
    comparisons = profile.get("smoke_comparisons", [])
    if len(comparisons) != 3 or any(c["mismatching_fields"] for c in comparisons):
        blockers.append("Smoke correctness/null checks need investigation")
    review = read("manual_review.json", {})
    smoke_ids = {c["record_id"] for c in comparisons}
    if smoke_ids != verified_smoke_ids:
        blockers.append("Reported smoke outputs do not match verified inference records")
    if (review.get("reviewed") is not True or len(smoke_ids) != 3
            or set(review.get("source_record_ids", [])) != smoke_ids):
        blockers.append("Human review of the exact three source/output pairs is missing")
    restart = read("restart_check.json", {})
    if (not restart.get("original_notebook_session_id")
            or not restart.get("restarted_notebook_session_id")
            or restart.get("original_notebook_session_id") == restart.get("restarted_notebook_session_id")):
        blockers.append("Notebook runtime restart evidence is missing")
    replay_files = list((run_dir / "resume").glob("*.json"))
    if not any((data := json.loads(p.read_text())).get("new_calls") == 0
               and data.get("model_loaded") is False
               and len(verified_ids) >= 13
               and set(data.get("source_record_ids", [])) == verified_ids for p in replay_files):
        blockers.append("Zero-call checkpoint replay evidence is missing")
    source = read("source_review.json", {})
    if (source.get("reviewed") is not True or not source.get("files")
            or source.get("revision") != request.get("config", {}).get("revision")):
        blockers.append("Pinned custom source review is missing")
    return {"phase": 1, "g1_status": "passed" if not blockers else "blocked",
            "blockers": blockers, "not_held_out_evaluation": True,
            "precision": profile.get("runtime", {}).get("identity", {}).get("precision"),
            "revision": source.get("revision")}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=Path("results/phase1"))
    args = parser.parse_args()
    report = check_gate(args.run_dir)
    write_json(args.run_dir / "g1_gate.json", report)
    print(json.dumps(report, indent=2))
    return 0 if report["g1_status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
