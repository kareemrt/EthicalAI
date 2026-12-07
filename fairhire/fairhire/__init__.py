"""fairhire — bias audits for automated hiring tools, in plain Python."""

from .audit import Audit, Settings, run
from .data import Dataset, InputError, load

__all__ = ["Audit", "Dataset", "InputError", "Settings", "load", "run"]
__version__ = "0.1.0"
