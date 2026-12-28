"""CPU counterfactual operators; they construct copies and never call a model."""

from src.operators import distractor, evidence_drop, value_swap

__all__ = ["value_swap", "evidence_drop", "distractor"]
