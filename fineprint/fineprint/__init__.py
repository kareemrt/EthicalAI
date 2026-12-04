"""fineprint: explainable, offline scanner for Terms of Service and privacy policies.

    >>> from fineprint import scan
    >>> report = scan("We may use your content to train our AI models.")
    >>> [f.rule.id for f in report.risks]
    ['ai-training']
"""
__version__ = "1.0.0"

from .diff import compare  # noqa: E402
from .scan import load, scan  # noqa: E402

__all__ = ["scan", "load", "compare", "__version__"]
