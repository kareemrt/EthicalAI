"""Second Look: an explainable, offline scam-message checker."""

from .engine import analyze, load_rules

__all__ = ["analyze", "load_rules"]
__version__ = "1.0.0"
