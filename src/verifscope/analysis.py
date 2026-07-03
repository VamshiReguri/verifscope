"""Analysis routines over :class:`~verifscope.models.CoverageModel`.

Three capabilities are provided:

* :func:`summarize` -- compute a structured summary of coverage metrics.
* :func:`find_holes` -- enumerate uncovered functional bins, ranked by
  priority so the most important gaps surface first.
* :func:`merge` -- combine several runs into one aggregated model.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .models import (
    Bin,
    CodeCoverage,
    CodeMetric,
    Coverpoint,
    CoverageModel,
    Cross,
    ModuleCoverage,
)


@dataclass
class Hole:
    """An uncovered functional bin, with enough context to locate it."""

    scope_kind: str  # "coverpoint" or "cross"
    scope_name: str
    bin_name: str
    hits: int
    at_least: int
    priority: int
    description: Optional[str] = None

    @property
    def qualified_name(self) -> str:
        return f"{self.scope_name}.{self.bin_name}"


@dataclass
class ItemSummary:
    name: str
    kind: str
    covered_bins: int
    total_bins: int
    coverage_pct: float
    weight: float


@dataclass
class ModuleSummary:
    name: str
    metrics: Dict[str, float]  # metric name -> pct
    coverage_pct: float


@dataclass
class Summary:
    name: str
    functional_coverage_pct: float
    code_coverage_pct: float
    overall_coverage_pct: float
    total_bins: int
    covered_bins: int
    hole_count: int
    items: List[ItemSummary] = field(default_factory=list)
    modules: List[ModuleSummary] = field(default_factory=list)
    metric_totals: Dict[str, float] = field(default_factory=dict)
    metadata: Dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, object]:
        return {
            "name": self.name,
            "functional_coverage_pct": self.functional_coverage_pct,
            "code_coverage_pct": self.code_coverage_pct,
            "overall_coverage_pct": self.overall_coverage_pct,
            "total_bins": self.total_bins,
            "covered_bins": self.covered_bins,
            "hole_count": self.hole_count,
            "items": [
                {
                    "name": it.name,
                    "kind": it.kind,
                    "covered_bins": it.covered_bins,
                    "total_bins": it.total_bins,
                    "coverage_pct": it.coverage_pct,
                    "weight": it.weight,
                }
                for it in self.items
            ],
            "modules": [
                {
                    "name": m.name,
                    "coverage_pct": m.coverage_pct,
                    "metrics": m.metrics,
                }
                for m in self.modules
            ],
            "metric_totals": self.metric_totals,
            "metadata": self.metadata,
        }


def summarize(
    model: CoverageModel,
    functional_weight: float = 0.5,
    code_weight: float = 0.5,
) -> Summary:
    """Compute a structured :class:`Summary` for ``model``."""
    items: List[ItemSummary] = []
    total_bins = 0
    covered_bins = 0

    for cp in model.coverpoints:
        items.append(
            ItemSummary(
                name=cp.name,
                kind="coverpoint",
                covered_bins=cp.covered_bins,
                total_bins=cp.total_bins,
                coverage_pct=cp.coverage_pct,
                weight=cp.weight,
            )
        )
        total_bins += cp.total_bins
        covered_bins += cp.covered_bins

    for cr in model.crosses:
        items.append(
            ItemSummary(
                name=cr.name,
                kind="cross",
                covered_bins=cr.covered_bins,
                total_bins=cr.total_bins,
                coverage_pct=cr.coverage_pct,
                weight=cr.weight,
            )
        )
        total_bins += cr.total_bins
        covered_bins += cr.covered_bins

    modules = [
        ModuleSummary(
            name=m.name,
            metrics={k: v.coverage_pct for k, v in m.metrics.items()},
            coverage_pct=m.coverage_pct,
        )
        for m in model.code.modules
    ]

    metric_totals = {k: v.coverage_pct for k, v in model.code.metric_totals().items()}

    return Summary(
        name=model.name,
        functional_coverage_pct=model.functional_coverage_pct,
        code_coverage_pct=model.code_coverage_pct,
        overall_coverage_pct=model.overall_coverage_pct(functional_weight, code_weight),
        total_bins=total_bins,
        covered_bins=covered_bins,
        hole_count=total_bins - covered_bins,
        items=items,
        modules=modules,
        metric_totals=metric_totals,
        metadata=dict(model.metadata),
    )


def find_holes(model: CoverageModel, min_priority: int = 1) -> List[Hole]:
    """Return uncovered bins with ``priority >= min_priority``.

    Results are sorted by descending priority, then by fewest hits, then by
    qualified name -- so the highest-value, least-exercised gaps come first.
    """
    holes: List[Hole] = []

    def collect(scope_kind: str, name: str, bins: List[Bin]) -> None:
        for b in bins:
            if b.is_covered or b.priority < min_priority:
                continue
            holes.append(
                Hole(
                    scope_kind=scope_kind,
                    scope_name=name,
                    bin_name=b.name,
                    hits=b.hits,
                    at_least=b.at_least,
                    priority=b.priority,
                    description=b.description,
                )
            )

    for cp in model.coverpoints:
        collect("coverpoint", cp.name, cp.bins)
    for cr in model.crosses:
        collect("cross", cr.name, cr.bins)

    holes.sort(key=lambda h: (-h.priority, h.hits, h.qualified_name))
    return holes


def _merge_bins(dest: List[Bin], src: List[Bin]) -> List[Bin]:
    """Merge two lists of bins by name, summing hits (union semantics)."""
    by_name: Dict[str, Bin] = {}
    order: List[str] = []
    for b in dest:
        by_name[b.name] = Bin(
            name=b.name,
            hits=b.hits,
            at_least=b.at_least,
            priority=b.priority,
            description=b.description,
        )
        order.append(b.name)
    for b in src:
        if b.name in by_name:
            existing = by_name[b.name]
            existing.hits += b.hits
            # Preserve the stricter threshold and higher priority.
            existing.at_least = max(existing.at_least, b.at_least)
            existing.priority = max(existing.priority, b.priority)
            existing.description = existing.description or b.description
        else:
            by_name[b.name] = Bin(
                name=b.name,
                hits=b.hits,
                at_least=b.at_least,
                priority=b.priority,
                description=b.description,
            )
            order.append(b.name)
    return [by_name[name] for name in order]


def _merge_two(a: CoverageModel, b: CoverageModel) -> CoverageModel:
    # -- coverpoints --------------------------------------------------------
    cp_by_name: Dict[str, Coverpoint] = {}
    cp_order: List[str] = []
    for cp in a.coverpoints:
        cp_by_name[cp.name] = Coverpoint(
            name=cp.name, bins=list(cp.bins), weight=cp.weight, description=cp.description
        )
        cp_order.append(cp.name)
    for cp in b.coverpoints:
        if cp.name in cp_by_name:
            existing = cp_by_name[cp.name]
            existing.bins = _merge_bins(existing.bins, cp.bins)
        else:
            cp_by_name[cp.name] = Coverpoint(
                name=cp.name,
                bins=list(cp.bins),
                weight=cp.weight,
                description=cp.description,
            )
            cp_order.append(cp.name)

    # -- crosses ------------------------------------------------------------
    cr_by_name: Dict[str, Cross] = {}
    cr_order: List[str] = []
    for cr in a.crosses:
        cr_by_name[cr.name] = Cross(
            name=cr.name,
            coverpoints=list(cr.coverpoints),
            bins=list(cr.bins),
            weight=cr.weight,
            description=cr.description,
        )
        cr_order.append(cr.name)
    for cr in b.crosses:
        if cr.name in cr_by_name:
            existing = cr_by_name[cr.name]
            existing.bins = _merge_bins(existing.bins, cr.bins)
        else:
            cr_by_name[cr.name] = Cross(
                name=cr.name,
                coverpoints=list(cr.coverpoints),
                bins=list(cr.bins),
                weight=cr.weight,
                description=cr.description,
            )
            cr_order.append(cr.name)

    # -- code coverage ------------------------------------------------------
    # Counts alone cannot express a true union of covered lines, so we take the
    # maximum covered per (module, metric) as the best conservative estimate.
    mod_by_name: Dict[str, ModuleCoverage] = {}
    mod_order: List[str] = []
    for m in a.code.modules:
        mod_by_name[m.name] = ModuleCoverage(
            name=m.name,
            metrics={k: CodeMetric(k, v.covered, v.total) for k, v in m.metrics.items()},
        )
        mod_order.append(m.name)
    for m in b.code.modules:
        if m.name in mod_by_name:
            existing = mod_by_name[m.name]
            for k, metric in m.metrics.items():
                if k in existing.metrics:
                    cur = existing.metrics[k]
                    cur.covered = max(cur.covered, metric.covered)
                    cur.total = max(cur.total, metric.total)
                else:
                    existing.metrics[k] = CodeMetric(k, metric.covered, metric.total)
        else:
            mod_by_name[m.name] = ModuleCoverage(
                name=m.name,
                metrics={k: CodeMetric(k, v.covered, v.total) for k, v in m.metrics.items()},
            )
            mod_order.append(m.name)

    merged_metadata = {**a.metadata, **b.metadata}
    merged_metadata.setdefault("merged_from", [])

    return CoverageModel(
        name=a.name,
        coverpoints=[cp_by_name[n] for n in cp_order],
        crosses=[cr_by_name[n] for n in cr_order],
        code=CodeCoverage(modules=[mod_by_name[n] for n in mod_order]),
        metadata=merged_metadata,
    )


def merge(models: List[CoverageModel], name: Optional[str] = None) -> CoverageModel:
    """Merge multiple coverage models into a single aggregated model.

    Functional bins are combined with union semantics (hits summed); code
    metrics take the maximum covered/total per module. The result's name is
    ``name`` if given, else the first model's name.
    """
    if not models:
        raise ValueError("merge() requires at least one model")

    result = models[0]
    for other in models[1:]:
        result = _merge_two(result, other)

    result.name = name or models[0].name
    result.metadata["merged_from"] = [m.name for m in models]
    result.metadata["merged_count"] = len(models)
    return result
