"""Data models for verification coverage.

The model mirrors the concepts used in most verification flows:

* Functional coverage is organised into *coverpoints* (each holding *bins*)
  and *crosses* (products of coverpoints, also holding bins).
* A *bin* records how many times a particular scenario was observed (``hits``)
  and, optionally, how many hits are required for it to count as covered
  (``at_least``, default 1).
* Code coverage is organised per *module* with a set of named metrics
  (line, branch, toggle, ...), each expressed as ``covered`` / ``total``.

All models are plain dataclasses so they are trivially serialisable and can be
constructed directly in Python or loaded from YAML/JSON (see :mod:`parsers`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


def _pct(covered: float, total: float) -> float:
    """Return ``covered / total`` as a percentage, guarding against zero."""
    if total <= 0:
        return 0.0
    return round(100.0 * covered / total, 2)


@dataclass
class Bin:
    """A single functional coverage bin.

    ``priority`` is a user-supplied weight (1-10 by convention) used to rank
    coverage holes; higher means more important to close.
    """

    name: str
    hits: int = 0
    at_least: int = 1
    priority: int = 1
    description: Optional[str] = None

    def __post_init__(self) -> None:
        if self.hits < 0:
            raise ValueError(f"bin '{self.name}': hits must be >= 0, got {self.hits}")
        if self.at_least < 1:
            raise ValueError(
                f"bin '{self.name}': at_least must be >= 1, got {self.at_least}"
            )

    @property
    def is_covered(self) -> bool:
        return self.hits >= self.at_least

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {"name": self.name, "hits": self.hits}
        if self.at_least != 1:
            data["at_least"] = self.at_least
        if self.priority != 1:
            data["priority"] = self.priority
        if self.description:
            data["description"] = self.description
        return data


@dataclass
class Coverpoint:
    """A functional coverpoint: a named collection of bins."""

    name: str
    bins: List[Bin] = field(default_factory=list)
    weight: float = 1.0
    description: Optional[str] = None

    @property
    def total_bins(self) -> int:
        return len(self.bins)

    @property
    def covered_bins(self) -> int:
        return sum(1 for b in self.bins if b.is_covered)

    @property
    def coverage_pct(self) -> float:
        return _pct(self.covered_bins, self.total_bins)

    def holes(self) -> List[Bin]:
        return [b for b in self.bins if not b.is_covered]

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "name": self.name,
            "bins": [b.to_dict() for b in self.bins],
        }
        if self.weight != 1.0:
            data["weight"] = self.weight
        if self.description:
            data["description"] = self.description
        return data


@dataclass
class Cross:
    """A cross coverage item: the product of two or more coverpoints."""

    name: str
    coverpoints: List[str] = field(default_factory=list)
    bins: List[Bin] = field(default_factory=list)
    weight: float = 1.0
    description: Optional[str] = None

    @property
    def total_bins(self) -> int:
        return len(self.bins)

    @property
    def covered_bins(self) -> int:
        return sum(1 for b in self.bins if b.is_covered)

    @property
    def coverage_pct(self) -> float:
        return _pct(self.covered_bins, self.total_bins)

    def holes(self) -> List[Bin]:
        return [b for b in self.bins if not b.is_covered]

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "name": self.name,
            "coverpoints": list(self.coverpoints),
            "bins": [b.to_dict() for b in self.bins],
        }
        if self.weight != 1.0:
            data["weight"] = self.weight
        if self.description:
            data["description"] = self.description
        return data


@dataclass
class CodeMetric:
    """A single code-coverage metric (e.g. line, branch, toggle)."""

    name: str
    covered: int = 0
    total: int = 0

    def __post_init__(self) -> None:
        if self.covered < 0 or self.total < 0:
            raise ValueError(f"metric '{self.name}': counts must be >= 0")
        if self.covered > self.total:
            raise ValueError(
                f"metric '{self.name}': covered ({self.covered}) exceeds "
                f"total ({self.total})"
            )

    @property
    def coverage_pct(self) -> float:
        return _pct(self.covered, self.total)

    def to_dict(self) -> Dict[str, Any]:
        return {"covered": self.covered, "total": self.total}


@dataclass
class ModuleCoverage:
    """Code coverage for a single design module/unit."""

    name: str
    metrics: Dict[str, CodeMetric] = field(default_factory=dict)

    @property
    def coverage_pct(self) -> float:
        total = sum(m.total for m in self.metrics.values())
        covered = sum(m.covered for m in self.metrics.values())
        return _pct(covered, total)

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, **{k: v.to_dict() for k, v in self.metrics.items()}}


@dataclass
class CodeCoverage:
    """Container of per-module code coverage."""

    modules: List[ModuleCoverage] = field(default_factory=list)

    def metric_totals(self) -> Dict[str, CodeMetric]:
        """Aggregate each metric across all modules."""
        totals: Dict[str, CodeMetric] = {}
        for module in self.modules:
            for name, metric in module.metrics.items():
                agg = totals.setdefault(name, CodeMetric(name=name))
                agg.covered += metric.covered
                agg.total += metric.total
        return totals

    @property
    def coverage_pct(self) -> float:
        totals = self.metric_totals()
        covered = sum(m.covered for m in totals.values())
        total = sum(m.total for m in totals.values())
        return _pct(covered, total)

    def to_dict(self) -> Dict[str, Any]:
        return {"modules": [m.to_dict() for m in self.modules]}


@dataclass
class CoverageModel:
    """Top-level coverage model for a verification run."""

    name: str
    coverpoints: List[Coverpoint] = field(default_factory=list)
    crosses: List[Cross] = field(default_factory=list)
    code: CodeCoverage = field(default_factory=CodeCoverage)
    metadata: Dict[str, Any] = field(default_factory=dict)

    # -- functional coverage -------------------------------------------------
    @property
    def functional_items(self) -> List[Any]:
        """All functional coverage items (coverpoints + crosses)."""
        return [*self.coverpoints, *self.crosses]

    @property
    def functional_coverage_pct(self) -> float:
        """Weighted average of coverpoint and cross coverage."""
        items = self.functional_items
        weighted_sum = sum(item.coverage_pct * item.weight for item in items)
        weight_total = sum(item.weight for item in items)
        if weight_total <= 0:
            return 0.0
        return round(weighted_sum / weight_total, 2)

    @property
    def code_coverage_pct(self) -> float:
        return self.code.coverage_pct

    def overall_coverage_pct(
        self, functional_weight: float = 0.5, code_weight: float = 0.5
    ) -> float:
        """Blend functional and code coverage into a single score.

        Metrics that have no data (0 total items) are dropped from the blend so
        a project with only functional coverage still reports a sensible score.
        """
        parts: List[tuple] = []
        if self.functional_items:
            parts.append((self.functional_coverage_pct, functional_weight))
        if self.code.modules:
            parts.append((self.code_coverage_pct, code_weight))
        if not parts:
            return 0.0
        weighted_sum = sum(pct * w for pct, w in parts)
        weight_total = sum(w for _, w in parts)
        return round(weighted_sum / weight_total, 2)

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {"name": self.name}
        if self.metadata:
            data["metadata"] = self.metadata
        data["functional"] = {
            "coverpoints": [c.to_dict() for c in self.coverpoints],
            "crosses": [c.to_dict() for c in self.crosses],
        }
        data["code"] = self.code.to_dict()
        return data
