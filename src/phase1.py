"""CPU-safe Phase 1 configuration, source review and checkpoint utilities."""

from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from typing import Annotated, Literal

from pydantic import Field

from src.schema import Contract, Invoice

MODEL_ID = "bharatgenai/Patram1.5-7B"
SOURCE_PATTERNS = ["*.py", "*.json", "*.jinja"]
WEIGHT_PATTERNS = SOURCE_PATTERNS + ["*.safetensors", "*.txt"]


class SetupError(RuntimeError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


class InferenceConfig(Contract):
    model_id: Literal["bharatgenai/Patram1.5-7B"] = MODEL_ID
    revision: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
    precision: Literal["auto", "bf16", "fp16", "4bit"] = "auto"
    max_new_tokens: Annotated[int, Field(strict=True, ge=64, le=4096)] = 512
    timeout_seconds: Annotated[float, Field(gt=0, le=1800, allow_inf_nan=False)] = 180
    seed: Annotated[int, Field(strict=True, ge=0)] = 20261225
    profile_runs: Annotated[int, Field(strict=True, ge=10, le=100)] = 10
    prompt_path: str = "prompts/invoice.v1.txt"


def load_inference_config(path: Path) -> InferenceConfig:
    return InferenceConfig.model_validate_json(path.read_text(encoding="utf-8"))


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(data: object) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def environment_record() -> dict:
    packages = {}
    for name in ("torch", "torchvision", "transformers", "accelerate", "huggingface_hub",
                 "einops", "Pillow", "bitsandbytes", "pydantic", "PyYAML"):
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = None
    return {"python": platform.python_version(), "platform": platform.platform(),
            "packages": packages}


def preflight(cache_dir: Path) -> dict:
    cache_dir.mkdir(parents=True, exist_ok=True)
    smi = shutil.which("nvidia-smi")
    gpu_info = None
    if smi:
        completed = subprocess.run(
            [smi, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=20,
        )
        if completed.returncode == 0:
            gpu_info = completed.stdout.strip()
    free = shutil.disk_usage(cache_dir).free
    blockers = []
    if not gpu_info:
        blockers.append("NO_GPU: select a Colab NVIDIA GPU runtime")
    if free < 22 * 1024**3:
        blockers.append("INSUFFICIENT_STORAGE: keep at least 22 GiB free for model and setup")
    if not os.environ.get("HF_TOKEN"):
        blockers.append("MODEL_ACCESS_REQUIRED: set HF_TOKEN from Colab Secrets")
    if not ((3, 11) <= sys.version_info[:2] < (3, 14)):
        blockers.append("UNSUPPORTED_PYTHON: use Python 3.11–3.13")
    return {"checked_at": utc_now(), "environment": environment_record(),
            "gpu_info": gpu_info, "free_disk_bytes": free,
            "token_present": bool(os.environ.get("HF_TOKEN")), "blockers": blockers}


def source_inventory(snapshot: Path) -> dict[str, str]:
    return {str(path.relative_to(snapshot)).replace("\\", "/"): digest(path.read_bytes())
            for path in sorted(snapshot.rglob("*"))
            if path.is_file() and path.suffix in {".py", ".json", ".jinja"}}


def prepare_source_review(config: InferenceConfig, run_dir: Path, cache_dir: Path) -> Path:
    """Fetch only source/config files. Nothing from the model repo is executed."""
    from huggingface_hub import snapshot_download

    if not os.environ.get("HF_TOKEN"):
        raise SetupError("MODEL_ACCESS_REQUIRED", "Accept the model terms and set HF_TOKEN in Colab Secrets")
    try:
        snapshot = Path(snapshot_download(
            repo_id=config.model_id, revision=config.revision,
            allow_patterns=SOURCE_PATTERNS, token=os.environ["HF_TOKEN"], cache_dir=cache_dir,
        ))
    except Exception:
        raise SetupError("MODEL_ACCESS_REQUIRED", "Pinned model source download failed; check gated access and connectivity") from None
    inventory = source_inventory(snapshot)
    if not any(name.endswith("modeling_patram15.py") for name in inventory):
        raise SetupError("MODEL_LOAD_FAILED", "Pinned source snapshot lacks the expected Patram module")
    # A cross-repository auto_map would need a separate review and pin.
    for filename in ("config.json", "processor_config.json", "preprocessor_config.json"):
        path = snapshot / filename
        if path.exists():
            auto_map = json.loads(path.read_text(encoding="utf-8")).get("auto_map", {})
            if "--" in json.dumps(auto_map):
                raise SetupError("MODEL_LOAD_FAILED", "Review cross-repository custom code before enabling this recipe")
    write_json(run_dir / "source_manifest.json", {
        "model_id": config.model_id, "revision": config.revision,
        "snapshot": str(snapshot), "files": inventory, "fetched_at": utc_now(),
    })
    return snapshot


def acknowledge_source_review(config: InferenceConfig, run_dir: Path, snapshot: Path) -> None:
    manifest = json.loads((run_dir / "source_manifest.json").read_text(encoding="utf-8"))
    current = source_inventory(snapshot)
    if manifest["revision"] != config.revision or manifest["files"] != current:
        raise SetupError("MODEL_LOAD_FAILED", "Source changed; prepare and review the pinned source again")
    write_json(run_dir / "source_review.json", {
        "revision": config.revision, "files": current, "reviewed_at": utc_now(),
        "acknowledged_by": "Colab notebook operator", "reviewed": True,
    })


def require_source_review(config: InferenceConfig, run_dir: Path, snapshot: Path) -> dict:
    try:
        receipt = json.loads((run_dir / "source_review.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise SetupError("SOURCE_REVIEW_REQUIRED", "Review the pinned custom source in the notebook first") from None
    if (receipt.get("reviewed") is not True or receipt.get("revision") != config.revision
            or receipt.get("files") != source_inventory(snapshot)):
        raise SetupError("SOURCE_REVIEW_REQUIRED", "Source review does not match this snapshot")
    return receipt


def choose_precision(requested: str, memory_gib: float, supports_bf16: bool) -> str:
    chosen = requested
    if chosen == "auto":
        chosen = ("bf16" if supports_bf16 else "fp16") if memory_gib >= 20 else "4bit"
    if chosen == "bf16" and not supports_bf16:
        raise SetupError("UNSUPPORTED_PRECISION", "This GPU does not support BF16; use explicit fp16/4bit or another GPU")
    if chosen in {"bf16", "fp16"} and memory_gib < 20:
        raise SetupError("INSUFFICIENT_VRAM", "Full-precision setup requires a 20 GiB+ GPU; try experimental 4bit")
    if chosen == "4bit" and memory_gib < 12:
        raise SetupError("INSUFFICIENT_VRAM", "The experimental 4bit path needs at least 12 GiB for this proof")
    return chosen


def strict_invoice(raw: str) -> Invoice:
    """No repair, prose extraction or missing-key insertion; raw always retained."""
    def no_duplicates(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    # Floats intentionally remain binary floats and are rejected by Invoice.
    parsed = json.loads(raw, object_pairs_hook=no_duplicates)
    return Invoice.model_validate(parsed)


def make_cache_key(image_sha256: str, prompt_sha256: str, config: InferenceConfig,
                   runtime_sha256: str, slot: str) -> str:
    return digest(canonical({"image": image_sha256, "prompt": prompt_sha256,
                             "config": config.model_dump(), "runtime": runtime_sha256,
                             "slot": slot}))


def save_record(records_dir: Path, record: dict) -> None:
    path = records_dir / f"{record['cache_key']}.json"
    if path.exists():
        raise SetupError("CACHE_COLLISION", "Refusing to overwrite an immutable inference record")
    payload = dict(record)
    write_json(path, {"payload": payload, "payload_sha256": digest(canonical(payload))})


def load_record(records_dir: Path, key: str, expected: dict) -> dict | None:
    path = records_dir / f"{key}.json"
    if not path.exists():
        return None
    try:
        envelope = json.loads(path.read_text(encoding="utf-8"))
        record = envelope["payload"]
        if envelope["payload_sha256"] != digest(canonical(record)):
            raise ValueError("payload digest mismatch")
        if record["cache_key"] != key or any(record.get(k) != v for k, v in expected.items()):
            raise ValueError("cache identity mismatch")
        if record.get("origin") != "live_patram":
            raise ValueError("not an actual inference record")
        if record.get("error") is None:
            parsed = strict_invoice(record["raw_output"])
            if record.get("normalized") != parsed.model_dump(mode="json"):
                raise ValueError("normalized output disagrees with saved raw output")
        elif record.get("normalized") is not None or not isinstance(record.get("raw_output"), str):
            raise ValueError("failed output must preserve raw text without a normalized answer")
    except Exception:
        raise SetupError("INVALID_CACHE", "Cache record is malformed, changed or mismatched") from None
    return record
