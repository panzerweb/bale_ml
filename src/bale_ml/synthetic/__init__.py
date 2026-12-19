"""Deterministic, explicitly synthetic source data, independent of trained models."""

from .generator import GenerationConfig, GenerationResult, generate_bundle

__all__ = ["GenerationConfig", "GenerationResult", "generate_bundle"]
