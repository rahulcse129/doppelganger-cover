"""Lazy-loading actual Patram reader for the Phase 1 Colab proof.

The processor/generation API follows the user-uploaded pinned inference example.
Actual GPU execution and partial 4-bit quantization still require a real run.
"""

import os
from pathlib import Path
import time

from src.phase1 import (
    InferenceConfig, SetupError, WEIGHT_PATTERNS, choose_precision,
    require_source_review,
)

FOUR_BIT_EXCLUSIONS = ("model.vision_tower", "model.adapter", "lm_head")


def prepare_inputs(processor, image, prompt, device):
    """Match examples/inference_hf.py without manually casting metadata tensors."""
    messages = [{"role": "user", "content": [
        {"type": "image"}, {"type": "text", "text": prompt},
    ]}]
    text = processor.tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True,
    )
    return processor(text=text, images=[image], return_tensors="pt").to(device)


def decode_response(processor, generated, input_length):
    completion = generated[:, input_length:]
    return processor.post_process_image_text_to_text(completion)[0].strip(), int(completion.shape[-1])


def check_processor_interface(processor):
    tokenizer = getattr(processor, "tokenizer", None)
    if (not callable(getattr(tokenizer, "apply_chat_template", None))
            or not callable(getattr(processor, "post_process_image_text_to_text", None))):
        raise SetupError("MODEL_INTERFACE_MISMATCH", "Processor differs from the reviewed pinned Patram recipe")


def validate_quantized_modules(model):
    """The model casts image patches to the patch-embedding weight's dtype."""
    if not model.vision_tower.patch_embedding.weight.is_floating_point():
        raise SetupError("UNSUPPORTED_QUANTIZATION", "Vision patch weights must remain floating point")
    for name, module in model.named_modules():
        excluded = any(name == root or name.startswith(root + ".") for root in FOUR_BIT_EXCLUSIONS)
        if excluded and getattr(getattr(module, "weight", None), "quant_state", None) is not None:
            raise SetupError("UNSUPPORTED_QUANTIZATION", "A protected vision/adapter/output module was quantized")


class PatramReader:
    def __init__(self, config: InferenceConfig, run_dir: Path, cache_dir: Path):
        self.config = config
        self.run_dir = run_dir
        self.cache_dir = cache_dir
        self.model = None
        self.processor = None
        self.precision = None
        self.load_seconds = None

    def load(self) -> dict:
        import torch
        from huggingface_hub import snapshot_download
        from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig

        if not torch.cuda.is_available():
            raise SetupError("NO_GPU", "Select a Colab NVIDIA GPU runtime")
        if torch.__version__.split("+")[0] != "2.10.0":
            raise SetupError("DEPENDENCY_MISMATCH", "Install requirements-colab.txt and restart the runtime")
        from transformers import __version__ as transformers_version
        if transformers_version != "4.57.6":
            raise SetupError("DEPENDENCY_MISMATCH", "The pinned Transformers version is required")
        torch.manual_seed(self.config.seed)
        torch.cuda.manual_seed_all(self.config.seed)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.benchmark = False
        self.torch = torch
        device = torch.cuda.get_device_properties(0)
        self.precision = choose_precision(self.config.precision, device.total_memory / 1024**3,
                                          torch.cuda.is_bf16_supported())
        # Review a source-only snapshot before downloading or executing model code.
        source = Path(snapshot_download(
            repo_id=self.config.model_id, revision=self.config.revision,
            allow_patterns=["*.py", "*.json", "*.jinja"],
            token=os.environ.get("HF_TOKEN"), cache_dir=self.cache_dir,
        ))
        require_source_review(self.config, self.run_dir, source)
        started = time.perf_counter()
        snapshot = Path(snapshot_download(
            repo_id=self.config.model_id, revision=self.config.revision,
            allow_patterns=WEIGHT_PATTERNS, token=os.environ.get("HF_TOKEN"),
            cache_dir=self.cache_dir,
        ))
        require_source_review(self.config, self.run_dir, snapshot)
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        if self.precision == "fp16":
            dtype = torch.float16
        settings = {"trust_remote_code": True, "local_files_only": True,
                    "torch_dtype": dtype, "device_map": {"": 0}, "use_safetensors": True}
        if self.precision == "4bit":
            settings["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=dtype,
                # Patram's image input cast reads patch_embedding.weight.dtype.
                # Packing that weight into uint8 would also cast image patches
                # into integers. Keep the visual path and output head floating.
                llm_int8_skip_modules=list(FOUR_BIT_EXCLUSIONS),
            )
        self.processor = AutoProcessor.from_pretrained(
            str(snapshot), trust_remote_code=True, local_files_only=True,
        )
        self.model = AutoModelForImageTextToText.from_pretrained(str(snapshot), **settings).eval()
        self.model.requires_grad_(False)
        check_processor_interface(self.processor)
        if self.precision == "4bit":
            validate_quantized_modules(self.model)
        torch.cuda.synchronize()
        self.load_seconds = time.perf_counter() - started
        return {"gpu": device.name, "total_memory_bytes": device.total_memory,
                "precision": self.precision, "compute_dtype": str(dtype),
                "quantization_experimental": self.precision == "4bit",
                "unquantized_modules": list(FOUR_BIT_EXCLUSIONS) if self.precision == "4bit" else [],
                "load_and_download_seconds": self.load_seconds,
                "cuda_version": torch.version.cuda,
                "processor_class": type(self.processor).__name__,
                "model_class": type(self.model).__name__}

    def extract(self, image_path: Path, prompt: str) -> dict:
        from PIL import Image

        if self.model is None:
            raise SetupError("MODEL_LOAD_FAILED", "Call load before extraction")
        torch = self.torch
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats(0)
        started = time.perf_counter()
        with Image.open(image_path) as source:
            if source.format not in {"PNG", "JPEG"} or source.width * source.height > 20_000_000:
                raise SetupError("INVALID_FILE", "Use a PNG/JPEG image of at most 20 million pixels")
            image = source.convert("RGB")
        batch = prepare_inputs(self.processor, image, prompt, self.model.device)
        input_length = batch["input_ids"].shape[-1]
        torch.cuda.synchronize()
        prepared = time.perf_counter()
        remaining = self.config.timeout_seconds - (prepared - started)
        if remaining <= 0:
            raise SetupError("TIMEOUT", "Image preprocessing exceeded the inference budget")
        with torch.inference_mode():
            generated = self.model.generate(
                **batch, do_sample=False, max_new_tokens=self.config.max_new_tokens,
                max_time=remaining, use_cache=True, logits_to_keep=1,
            )
        torch.cuda.synchronize()
        generated_at = time.perf_counter()
        raw, token_count = decode_response(self.processor, generated, input_length)
        elapsed = time.perf_counter() - started
        return {"raw_output": raw, "latency_ms": elapsed * 1000,
                "generation_ms": (generated_at - prepared) * 1000,
                "generated_tokens": token_count,
                "peak_allocated_bytes": torch.cuda.max_memory_allocated(0),
                "peak_reserved_bytes": torch.cuda.max_memory_reserved(0),
                "timed_out": elapsed > self.config.timeout_seconds,
                "token_limit_reached": token_count >= self.config.max_new_tokens}
