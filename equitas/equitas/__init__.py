"""equitas - a zero-dependency bias auditor for automated decisions."""

from .audit import Audit, Dimension, Group, Settings, resolve_outcomes, run_audit

__version__ = "0.1.0"
__all__ = ["Audit", "Dimension", "Group", "Settings", "resolve_outcomes", "run_audit", "__version__"]
