"""Parity: a zero-dependency bias audit for automated decisions."""

from .audit import Audit, Group, Report, audit_attribute, load_csv, run
from .stats import fisher_exact, wilson

__version__ = "0.1.0"
__all__ = ["Audit", "Group", "Report", "audit_attribute", "load_csv", "run", "fisher_exact", "wilson"]
