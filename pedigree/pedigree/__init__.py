"""Pedigree: audit the licenses, consent and opt-outs behind AI training data."""

__version__ = "0.1.0"

from .audit import Policy, audit, summarize  # noqa: E402,F401
from .licenses import resolve  # noqa: E402,F401
from .manifest import load  # noqa: E402,F401
