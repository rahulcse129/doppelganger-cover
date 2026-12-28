"""Issue a synthetic diagnostic freeze only from reviewed calibration and committed source."""

import argparse
import json
from pathlib import Path
import subprocess

import yaml

from scripts.build_calibration_colab import RUNTIME_FILES
from scripts.calibration_run import phase6_fingerprint
from scripts.review_calibration import tree_hash
from src.config import ExperimentConfig
from src.phase1 import canonical, digest, utc_now, write_json
from src.policy import CalibratedPolicy


SOURCE_FILES = tuple(dict.fromkeys((*RUNTIME_FILES,"scripts/review_calibration.py","scripts/freeze_evaluation.py",
                                   "configs/eval.yaml","src/config.py","scripts/build_calibration_colab.py")))


def git(*args):
    root = Path.cwd().resolve().as_posix()
    return subprocess.check_output(["git","-c","safe.directory="+root,*args],stderr=subprocess.PIPE)


def freeze(review_path=Path("docs/PHASE6_CALIBRATION_REVIEW.json"), destination=Path("configs")):
    review_path,destination = Path(review_path),Path(destination)
    review = json.loads(review_path.read_text(encoding="utf-8"))
    if review.get("collection_review") != "passed" or review.get("selection",{}).get("status") != "selected":
        raise ValueError("Complete independently reviewed feasible calibration is required")
    if not review.get("practice_verified") or not review.get("zero_call_replay_verified") or review.get("held_out_outputs_read"):
        raise ValueError("Practice/replay and unopened held-out prerequisites are required")
    if review["source_sha256"] != phase6_fingerprint() or tree_hash(Path(review["evidence_root"])/"run") != review["run_tree_sha256"]:
        raise ValueError("Reviewed source or actual evidence changed")
    if digest(Path("configs/phase6.json").read_bytes()) != review["settings_sha256"]:
        raise ValueError("Prespecified selection settings changed")
    try:
        commit = git("rev-parse","HEAD").decode().strip()
    except subprocess.CalledProcessError:
        raise ValueError("A local source commit is required before issuing a freeze") from None
    hashes = {}
    for name in SOURCE_FILES:
        data = Path(name).read_bytes()
        if git("show",commit+":"+name) != data:
            raise ValueError("Source is not identical to the committed bytes: "+name)
        hashes[name] = digest(data)
    selected = review["selection"]["selected"]
    config = yaml.safe_load(Path("configs/eval.yaml").read_text(encoding="utf-8"))
    inference = json.loads(Path("configs/phase3.json").read_text())
    if any(config["model"][key] != inference[key] for key in ("model_id","revision","precision")):
        raise ValueError("Final model differs from the calibrated inference identity")
    config["scheduler"]["max_tests"] = selected["max_tests"]
    config["scheduler"]["estimated_test_seconds"] = 50.0
    config["scheduler"]["max_estimated_seconds"] = selected["max_tests"]*50.0
    config["policy"]["release_threshold"] = selected["threshold"]
    config["policy"]["frozen"] = True
    # The previously deferred public sample is not fabricated or included.
    config["dataset"]["counts"]["external"] = 0
    validated = ExperimentConfig.model_validate(config)
    if validated.blockers():
        raise ValueError("Frozen experiment prerequisites remain: "+str(validated.blockers()))
    calibration_identity = digest(canonical({"manifest":review["manifest_sha256"],"labels":review["labels_sha256"],
                                            "settings":review["settings_sha256"],"run":review["run_tree_sha256"]}))
    policy = CalibratedPolicy(threshold=selected["threshold"],threshold_source="calibration",frozen=True,
                             calibration_manifest_sha256=calibration_identity,
                             inference_identity_sha256=review["inference_identity_sha256"],risk_version="heuristic.v1")
    files = {"final.yaml":yaml.safe_dump(config,sort_keys=False).encode(),
             "final.policy.json":(json.dumps(policy.model_dump(mode="json"),indent=2)+"\n").encode()}
    record = {"phase":6,"gate":"passed_for_metadata_assisted_synthetic_scope","frozen_at":utc_now(),
              "source_commit":commit,"source_sha256":hashes,"calibration_review_sha256":digest(review_path.read_bytes()),
              "calibration_identity_sha256":calibration_identity,"reviewed_run_sha256":review["run_tree_sha256"],
              "dataset_sha256":config["dataset"] and json.loads(Path("configs/morphbench-india-v1.freeze.json").read_text())["dataset_sha256"],
              "files_sha256":{name:digest(data) for name,data in files.items()},
              "scope":"metadata_assisted_synthetic_only","external_pages":0,
              "external_justification":"Previously deferred public samples have no verified compatible permissions; not counted",
              "live_practice_scope":review["practice_scope"],"runtime_localization_verified":False,
              "held_out_outputs_read_by_this_workflow":False,"statistical_guarantee":False,
              "comparison_protocol":json.loads(Path("configs/phase6.json").read_text())["comparison_protocol"],
              "limitations":["Answerability/regions are diagnostic metadata, not inferred runtime evidence",
                             "Calibration selection scores are not held-out performance or reliability guarantees",
                             "Live practice verifies unlocalized safe fallback, not selective runtime acceptance",
                             "Competition eligibility of partial quantization remains unconfirmed"]}
    if any((destination/name).exists() for name in (*files,"final.freeze.json")):
        raise ValueError("A freeze already exists; never overwrite it")
    destination.mkdir(parents=True,exist_ok=True)
    for name,data in files.items():
        (destination/name).write_bytes(data)
    write_json(destination/"final.freeze.json",record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review",type=Path,default=Path("docs/PHASE6_CALIBRATION_REVIEW.json"))
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    if args.verify:
        record = json.loads(Path("configs/final.freeze.json").read_text())
        for name,sha in record["files_sha256"].items():
            if digest((Path("configs")/name).read_bytes()) != sha:
                raise ValueError("Frozen artifact changed: "+name)
        for name,sha in record["source_sha256"].items():
            if digest(Path(name).read_bytes()) != sha or digest(git("show",record["source_commit"]+":"+name)) != sha:
                raise ValueError("Frozen source changed: "+name)
        config = ExperimentConfig.model_validate(yaml.safe_load(Path("configs/final.yaml").read_text()))
        policy = CalibratedPolicy.model_validate_json(Path("configs/final.policy.json").read_text())
        if config.blockers() or policy.threshold != config.policy.release_threshold:
            raise ValueError("Frozen policy/config mismatch")
        print(json.dumps({"status":"passed","source_commit":record["source_commit"],"scope":record["scope"],
                          "threshold":policy.threshold,"max_tests":config.scheduler.max_tests,
                          "max_estimated_seconds":config.scheduler.max_estimated_seconds},indent=2))
    else:
        print(json.dumps(freeze(args.review),indent=2))


if __name__ == "__main__":
    main()
