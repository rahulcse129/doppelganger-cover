"""CPU doubles test the adapter contract; no model predictions are produced."""

from types import SimpleNamespace

import pytest

from src.patram import (
    check_processor_interface, decode_response, prepare_inputs, validate_quantized_modules,
)
from src.phase1 import SetupError


def test_image_input_follows_tokenizer_template_and_preserves_batch_dtypes():
    calls = []

    class Batch(dict):
        def to(self, device):
            calls.append(("to", device))
            return self

    class Tokenizer:
        def apply_chat_template(self, messages, **kwargs):
            calls.append(("template", messages, kwargs))
            return "<|image|>formatted"

    class Processor:
        tokenizer = Tokenizer()

        def __call__(self, **kwargs):
            calls.append(("processor", kwargs))
            return Batch()

    image = object()
    assert isinstance(prepare_inputs(Processor(), image, "extract invoice", "cuda:0"), Batch)
    assert calls[0][0] == "template"
    assert calls[0][1][0]["content"] == [
        {"type": "image"}, {"type": "text", "text": "extract invoice"},
    ]
    assert calls[1] == ("processor", {"text": "<|image|>formatted", "images": [image], "return_tensors": "pt"})
    assert calls[2] == ("to", "cuda:0")


def test_decoding_uses_processor_postprocessing_for_completion_only():
    calls = []

    class Tokens:
        shape = (1, 3)

    completion = Tokens()

    class Generated:
        def __getitem__(self, key):
            assert key == (slice(None), slice(7, None))
            return completion

    def postprocess(value):
        calls.append(value)
        return ["  response  "]

    assert decode_response(SimpleNamespace(post_process_image_text_to_text=postprocess), Generated(), 7) == ("response", 3)
    assert calls == [completion]


def test_processor_must_expose_the_reviewed_api():
    check_processor_interface(SimpleNamespace(
        tokenizer=SimpleNamespace(apply_chat_template=lambda: None),
        post_process_image_text_to_text=lambda: None,
    ))
    with pytest.raises(SetupError):
        check_processor_interface(SimpleNamespace(apply_chat_template=lambda: None))


@pytest.mark.parametrize("floating,quantized_visual,should_pass", [
    (True, False, True), (False, False, False), (True, True, False),
])
def test_quantization_rejects_integer_visual_weights(floating, quantized_visual, should_pass):
    weight = SimpleNamespace(is_floating_point=lambda: floating)
    model = SimpleNamespace(
        vision_tower=SimpleNamespace(patch_embedding=SimpleNamespace(weight=weight)),
        named_modules=lambda: [
            ("model.vision_tower.patch_embedding", SimpleNamespace(
                weight=SimpleNamespace(quant_state=object() if quantized_visual else None))),
            ("model.language_model.layers.0.self_attn.qkv_proj", SimpleNamespace(
                weight=SimpleNamespace(quant_state=object()))),
        ],
    )
    if should_pass:
        validate_quantized_modules(model)
    else:
        with pytest.raises(SetupError):
            validate_quantized_modules(model)
