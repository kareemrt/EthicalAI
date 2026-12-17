"""invite — find wording in job ads that quietly turns people away, and fix it."""
__version__ = "0.1.0"

from .checks import Finding, Report, analyze, fix  # noqa: E402

__all__ = ["Finding", "Report", "analyze", "fix", "__version__"]
