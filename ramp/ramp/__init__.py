"""ramp: find accessibility barriers in HTML before your users do."""
__version__ = "0.1.0"

from .scan import PageResult, scan, scan_html  # noqa: E402

__all__ = ["scan", "scan_html", "PageResult", "__version__"]
