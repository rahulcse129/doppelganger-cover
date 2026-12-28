"""Source-reviewed GPU session for Phase 6; lazy loading and separately audited warm-up."""

import json
from pathlib import Path
import uuid

from src.baseline import prepare_reviewed_model, source_fingerprint
from src.phase1 import SetupError, canonical, digest, environment_record, preflight, utc_now, write_json
from src.shared_inference import SharedInference


class ReviewedSession:
    def __init__(self, config, run_dir, cache_dir, review_receipt, prompt, warmup_source, warmup_sha256, mode):
        self.config, self.run_dir, self.cache_dir = config, Path(run_dir), Path(cache_dir)
        self.review_receipt, self.prompt = review_receipt, prompt
        self.warmup_source, self.warmup_sha256, self.mode = warmup_source, warmup_sha256, mode
        self.reader = None
        self.warmup_calls = 0
        path = self.run_dir / "calibration_runtime.json"
        self.runtime = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        if self.runtime and self.runtime["sha256"] != digest(canonical(self.runtime["identity"])):
            raise SetupError("INVALID_CACHE", "Runtime checksum differs")

    def get_reader(self):
        if self.mode != "live":
            raise SetupError("CACHE_MISS", "Replay cannot load a model")
        if self.reader is not None:
            return self.reader
        setup = preflight(self.cache_dir)
        write_json(self.run_dir / "preflight.json", setup)
        if setup["blockers"]:
            raise SetupError("SETUP_BLOCKED", "; ".join(setup["blockers"]))
        prepare_reviewed_model(self.config, self.run_dir, self.cache_dir, self.review_receipt)
        from src.patram import PatramReader
        reader = PatramReader(self.config, self.run_dir, self.cache_dir)
        print(json.dumps({"stage": "loading_reviewed_patram", "revision": self.config.revision}), flush=True)
        loaded = reader.load()
        current = {"environment": environment_record(), "gpu": loaded["gpu"], "precision": loaded["precision"],
                   "compute_dtype": loaded["compute_dtype"], "total_memory_bytes": loaded["total_memory_bytes"],
                   "cuda_version": loaded["cuda_version"]}
        runtime = {"identity": current, "sha256": digest(canonical(current))}
        if self.runtime is not None and self.runtime != runtime:
            raise SetupError("RUNTIME_CHANGED", "Resume requires the original GPU/software/precision environment")
        self.runtime = runtime
        write_json(self.run_dir / "calibration_runtime.json", runtime)
        session = str(uuid.uuid4())
        write_json(self.run_dir / "sessions" / (session + ".json"), {"session_id": session, "created_at": utc_now(), "load": loaded})
        warmup = SharedInference(self.run_dir / "warmup" / session,
                                 {"prompt_sha256": digest(self.prompt.encode()), "runtime": runtime["sha256"],
                                  "config": self.config.model_dump(mode="json"), "slot": "warmup"}, lambda: reader)
        record = warmup.infer(self.warmup_source, self.warmup_sha256, self.prompt)
        self.warmup_calls += warmup.new_calls
        if record["error"] or record.get("token_limit_reached"):
            raise SetupError("WARMUP_FAILED", "Preserved failed/truncated warm-up; inspect before continuing")
        self.reader = reader
        return reader

    def backend(self):
        if self.runtime is None:
            if self.mode == "replay":
                raise SetupError("CACHE_MISS", "No saved calibration runtime exists")
            self.get_reader()
        identity = {"config": self.config.model_dump(mode="json"), "reader_sha256": source_fingerprint(),
                    "prompt_sha256": digest(self.prompt.encode()), "runtime_sha256": self.runtime["sha256"]}
        return SharedInference(self.run_dir / "records", identity, self.get_reader, mode=self.mode)
