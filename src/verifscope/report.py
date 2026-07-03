"""Render coverage summaries and holes as text, JSON, or an HTML dashboard."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Union

from jinja2 import Environment, PackageLoader, select_autoescape
from rich.console import Console
from rich.table import Table

from .analysis import Hole, Summary, find_holes, summarize
from .models import CoverageModel

_TEMPLATE_ENV = Environment(
    loader=PackageLoader("verifscope", "templates"),
    autoescape=select_autoescape(["html", "xml"]),
)


def _grade(pct: float) -> str:
    if pct >= 95:
        return "excellent"
    if pct >= 80:
        return "good"
    if pct >= 60:
        return "fair"
    return "poor"


def summary_to_json(summary: Summary, indent: int = 2) -> str:
    return json.dumps(summary.to_dict(), indent=indent)


def holes_to_json(holes: List[Hole], indent: int = 2) -> str:
    payload = [
        {
            "scope_kind": h.scope_kind,
            "scope_name": h.scope_name,
            "bin_name": h.bin_name,
            "qualified_name": h.qualified_name,
            "hits": h.hits,
            "at_least": h.at_least,
            "priority": h.priority,
            "description": h.description,
        }
        for h in holes
    ]
    return json.dumps(payload, indent=indent)


def render_summary_text(summary: Summary, console: Console) -> None:
    """Print a rich, colourised summary to ``console``."""
    console.rule(f"[bold]VerifScope summary: {summary.name}[/bold]")

    overview = Table(show_header=False, box=None, pad_edge=False)
    overview.add_column(style="bold cyan")
    overview.add_column()
    overview.add_row("Overall coverage", _pct_markup(summary.overall_coverage_pct))
    overview.add_row("Functional coverage", _pct_markup(summary.functional_coverage_pct))
    overview.add_row("Code coverage", _pct_markup(summary.code_coverage_pct))
    overview.add_row("Bins covered", f"{summary.covered_bins}/{summary.total_bins}")
    overview.add_row("Coverage holes", str(summary.hole_count))
    console.print(overview)

    if summary.items:
        table = Table(title="Functional coverage", title_justify="left")
        table.add_column("Item")
        table.add_column("Kind")
        table.add_column("Bins", justify="right")
        table.add_column("Coverage", justify="right")
        table.add_column("Weight", justify="right")
        for it in summary.items:
            table.add_row(
                it.name,
                it.kind,
                f"{it.covered_bins}/{it.total_bins}",
                _pct_markup(it.coverage_pct),
                f"{it.weight:g}",
            )
        console.print(table)

    if summary.modules:
        metric_names = sorted({m for mod in summary.modules for m in mod.metrics})
        table = Table(title="Code coverage", title_justify="left")
        table.add_column("Module")
        for name in metric_names:
            table.add_column(name, justify="right")
        table.add_column("Total", justify="right")
        for mod in summary.modules:
            row = [mod.name]
            for name in metric_names:
                if name in mod.metrics:
                    row.append(_pct_markup(mod.metrics[name]))
                else:
                    row.append("-")
            row.append(_pct_markup(mod.coverage_pct))
            table.add_row(*row)
        console.print(table)


def render_holes_text(holes: List[Hole], console: Console) -> None:
    if not holes:
        console.print("[bold green]No coverage holes found.[/bold green]")
        return
    table = Table(title=f"Coverage holes ({len(holes)})", title_justify="left")
    table.add_column("Priority", justify="right")
    table.add_column("Scope")
    table.add_column("Bin")
    table.add_column("Hits", justify="right")
    table.add_column("Needs", justify="right")
    table.add_column("Description")
    for h in holes:
        table.add_row(
            _priority_markup(h.priority),
            f"{h.scope_name} ({h.scope_kind})",
            h.bin_name,
            str(h.hits),
            str(h.at_least),
            h.description or "",
        )
    console.print(table)


def _pct_markup(pct: float) -> str:
    grade = _grade(pct)
    color = {
        "excellent": "green",
        "good": "green",
        "fair": "yellow",
        "poor": "red",
    }[grade]
    return f"[{color}]{pct:.2f}%[/{color}]"


def _priority_markup(priority: int) -> str:
    if priority >= 7:
        return f"[bold red]{priority}[/bold red]"
    if priority >= 4:
        return f"[yellow]{priority}[/yellow]"
    return str(priority)


def render_html(
    model: CoverageModel,
    output: Union[str, Path],
    functional_weight: float = 0.5,
    code_weight: float = 0.5,
    max_holes: int = 100,
) -> Path:
    """Render a self-contained HTML dashboard for ``model`` to ``output``."""
    summary = summarize(model, functional_weight, code_weight)
    holes = find_holes(model)
    template = _TEMPLATE_ENV.get_template("dashboard.html.j2")
    metric_names = sorted({m for mod in summary.modules for m in mod.metrics})
    html = template.render(
        summary=summary,
        holes=holes[:max_holes],
        total_holes=len(holes),
        metric_names=metric_names,
        grade=_grade,
    )
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")
    return output
