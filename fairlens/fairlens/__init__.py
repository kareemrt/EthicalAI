"""fairlens — a zero-dependency bias audit for automated decisions."""

from .metrics import Audit, audit, audit_attribute
from .report import to_html, to_json, to_markdown, to_svg

__all__ = ["Audit", "audit", "audit_attribute", "to_html", "to_json", "to_markdown", "to_svg"]
__version__ = "0.1.0"
