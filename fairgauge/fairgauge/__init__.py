"""fairgauge — a zero-dependency bias audit for automated decisions."""
from .audit import Audit, Config, audit
from .data import load_csv

__all__ = ["Audit", "Config", "audit", "load_csv"]
__version__ = "0.1.0"
