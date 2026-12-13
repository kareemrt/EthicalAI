"""fairaudit — a transparent, dependency-free bias audit for automated decisions."""

__version__ = "0.1.0"

from .metrics import AttributeAudit, GroupResult, audit_attribute, median_split

__all__ = ["AttributeAudit", "GroupResult", "audit_attribute", "median_split", "__version__"]
