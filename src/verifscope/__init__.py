"""VerifScope: verification coverage scope analyzer.

Ingest functional and code coverage data, compute coverage metrics,
identify coverage gaps ("holes"), merge coverage from multiple runs, and
generate text, JSON, and HTML reports.
"""

from .models import (
    Bin,
    CodeCoverage,
    CodeMetric,
    Coverpoint,
    CoverageModel,
    Cross,
    ModuleCoverage,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "Bin",
    "Coverpoint",
    "Cross",
    "CodeMetric",
    "ModuleCoverage",
    "CodeCoverage",
    "CoverageModel",
]
