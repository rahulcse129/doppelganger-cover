"""Immutable whole-schema inference cache. Reads occur only after selection."""

import json
import math
import os
from pathlib import Path
import time
import uuid
from contextlib import contextmanager

from src.normalization import parse_output
from src.phase1 import SetupError, canonical, digest, utc_now, write_json


@contextmanager
def exclusive_run(path):
    """A second worker cannot spend the same budget; crash locks need inspection."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    owner = canonical({"pid": os.getpid(), "nonce": str(uuid.uuid4()), "created_at": utc_now()})
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise SetupError("RUN_LOCKED", "Another worker or interrupted process owns this run; preserve its journal and inspect the lock") from None
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(owner)
        yield
    finally:
        if path.exists() and path.read_bytes() == owner:
            path.unlink()


class SharedInference:
    def __init__(self, records_dir, identity, reader_factory=None, *, mode="live"):
        if mode not in {"live", "replay"}:
            raise ValueError("Unknown inference mode")
        self.records_dir = Path(records_dir)
        self.identity = json.loads(canonical(identity))
        self.identity_sha256 = digest(canonical(identity))
        self.reader_factory, self.reader, self.mode = reader_factory, None, mode
        self.new_calls, self.cache_hits = 0, 0

    def key(self, image_sha256):
        return digest(canonical({"identity": self.identity_sha256, "image": image_sha256}))

    def lookup(self, image_sha256):
        key = self.key(image_sha256)
        path = self.records_dir / (key + ".json")
        if not path.exists():
            return None
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
            record = envelope["payload"]
            if envelope["payload_sha256"] != digest(canonical(record)):
                raise ValueError("changed payload")
            if (record["cache_key"] != key or record["identity_sha256"] != self.identity_sha256
                    or record["image_sha256"] != image_sha256 or record["origin"] != "live_patram"
                    or not record["record_id"] or not math.isfinite(record["latency_ms"])
                    or record["latency_ms"] < 0):
                raise ValueError("invalid identity or cost")
            expected = parse_output(record["raw_output"]) if record["raw_output"] is not None else None
            if record["parsed"] != expected:
                raise ValueError("changed parse")
            error = ("TIMEOUT" if record["timed_out"] else expected["error"]) if expected is not None else record["error"]
            if record["error"] != error or (expected is None and not error):
                raise ValueError("inconsistent error")
        except (KeyError, TypeError, ValueError, OSError):
            raise SetupError("INVALID_CACHE", "Shared inference record is changed or mismatched") from None
        return record

    def infer(self, image_path, image_sha256, prompt):
        path = Path(image_path)
        if digest(path.read_bytes()) != image_sha256 or digest(prompt.encode()) != self.identity["prompt_sha256"]:
            raise SetupError("INPUT_CHANGED", "Selected image or prompt differs from the inference identity")
        cached = self.lookup(image_sha256)
        if cached is not None:
            self.cache_hits += 1
            return cached
        if self.mode == "replay":
            raise SetupError("CACHE_MISS", "Selected genuine response is missing; replay cannot load a model")
        if self.reader is None:
            if self.reader_factory is None:
                raise SetupError("MODEL_LOAD_FAILED", "A reviewed live reader is required")
            self.reader = self.reader_factory()
        started = time.perf_counter()
        self.new_calls += 1
        try:
            response = self.reader.extract(path, prompt)
            raw = response["raw_output"]
            parsed = parse_output(raw)
            error = "TIMEOUT" if response.get("timed_out") else parsed["error"]
            error_type = None
        except Exception as exc:
            response = {"latency_ms": (time.perf_counter()-started)*1000,
                        "timed_out": isinstance(exc, SetupError) and exc.code == "TIMEOUT"}
            raw, parsed = None, None
            error, error_type = (exc.code if isinstance(exc, SetupError) else "MODEL_INFERENCE_FAILED"), type(exc).__name__
        if digest(path.read_bytes()) != image_sha256:
            raise SetupError("INPUT_CHANGED", "Selected image changed during inference; reserved call remains charged")
        latency = max((time.perf_counter()-started)*1000, float(response["latency_ms"]))
        if not math.isfinite(latency) or latency < 0:
            raise SetupError("INVALID_COST", "Invalid measured latency; reserved call remains charged")
        record = {**response, "raw_output": raw, "parsed": parsed, "error": error, "error_type": error_type,
                  "latency_ms": latency, "timed_out": bool(response.get("timed_out")),
                  "record_id": str(uuid.uuid4()), "origin": "live_patram", "created_at": utc_now(),
                  "cache_key": self.key(image_sha256), "identity_sha256": self.identity_sha256,
                  "image_sha256": image_sha256}
        destination = self.records_dir / (record["cache_key"] + ".json")
        if destination.exists():
            raise SetupError("CACHE_COLLISION", "No shared response may be overwritten")
        write_json(destination, {"payload": record, "payload_sha256": digest(canonical(record))})
        return record
