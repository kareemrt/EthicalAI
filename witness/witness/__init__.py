"""witness — tamper-evident audit trails for AI decisions."""

__version__ = "0.1.0"

from .chain import Trail, matches, seal, verify
from .oversight import analyze

__all__ = ["Trail", "__version__", "analyze", "matches", "seal", "verify"]
