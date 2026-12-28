"""Freeze guards never accept missing/changed evidence or overwrite a freeze."""

import json

import pytest

from scripts.freeze_evaluation import freeze
from scripts.review_calibration import tree_hash


def test_tree_hash_detects_content_and_names(tmp_path):
    (tmp_path/"a").write_bytes(b"one")
    first = tree_hash(tmp_path)
    (tmp_path/"a").write_bytes(b"two")
    assert tree_hash(tmp_path) != first
    (tmp_path/"a").write_bytes(b"one")
    (tmp_path/"a").rename(tmp_path/"b")
    assert tree_hash(tmp_path) != first


@pytest.mark.parametrize("receipt",[
    {"collection_review":"failed"},
    {"collection_review":"passed","selection":{"status":"no_feasible_policy"}},
    {"collection_review":"passed","selection":{"status":"selected"},"practice_verified":False},
    {"collection_review":"passed","selection":{"status":"selected"},"practice_verified":True,
     "zero_call_replay_verified":True,"held_out_outputs_read":True},
])
def test_incomplete_or_contaminated_calibration_cannot_freeze(tmp_path,receipt):
    path = tmp_path/"review.json"
    path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError):
        freeze(path,tmp_path/"output")
    assert not (tmp_path/"output").exists()
