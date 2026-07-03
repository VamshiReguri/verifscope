"""Command-line interface for VerifScope.

Subcommands:

* ``analyze`` -- print a coverage summary (text or JSON).
* ``gaps``    -- list uncovered bins, ranked by priority (text or JSON).
* ``merge``   -- merge multiple coverage files into one.
* ``report``  -- generate a self-contained HTML dashboard.

Use ``--fail-under N`` with ``analyze`` to make the process exit non-zero when
overall coverage drops below ``N`` -- handy in CI gating.
"""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional, Sequence

from rich.console import Console

from . import __version__
from .analysis import find_holes, merge, summarize
from .parsers import CoverageParseError, dump, load
from .report import (
    holes_to_json,
    render_holes_text,
    render_html,
    render_summary_text,
    summary_to_json,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="verifscope",
        description="Verification coverage scope analyzer.",
    )
    parser.add_argument("--version", action="version", version=f"verifscope {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    # analyze --------------------------------------------------------------
    p_analyze = sub.add_parser("analyze", help="Summarise coverage for a file.")
    p_analyze.add_argument("file", help="Coverage file (YAML or JSON).")
    p_analyze.add_argument(
        "--format", choices=["text", "json"], default="text", help="Output format."
    )
    p_analyze.add_argument(
        "--functional-weight", type=float, default=0.5,
        help="Weight of functional coverage in the overall score (default 0.5).",
    )
    p_analyze.add_argument(
        "--code-weight", type=float, default=0.5,
        help="Weight of code coverage in the overall score (default 0.5).",
    )
    p_analyze.add_argument(
        "--fail-under", type=float, default=None,
        help="Exit non-zero if overall coverage is below this percentage.",
    )

    # gaps -----------------------------------------------------------------
    p_gaps = sub.add_parser("gaps", help="List uncovered bins (coverage holes).")
    p_gaps.add_argument("file", help="Coverage file (YAML or JSON).")
    p_gaps.add_argument(
        "--format", choices=["text", "json"], default="text", help="Output format."
    )
    p_gaps.add_argument(
        "--min-priority", type=int, default=1,
        help="Only report holes with at least this priority (default 1).",
    )

    # merge ----------------------------------------------------------------
    p_merge = sub.add_parser("merge", help="Merge multiple coverage files.")
    p_merge.add_argument("files", nargs="+", help="Two or more coverage files.")
    p_merge.add_argument("-o", "--output", required=True, help="Output file (YAML or JSON).")
    p_merge.add_argument("--name", default=None, help="Name for the merged model.")

    # report ---------------------------------------------------------------
    p_report = sub.add_parser("report", help="Generate an HTML dashboard.")
    p_report.add_argument("file", help="Coverage file (YAML or JSON).")
    p_report.add_argument("-o", "--output", default="coverage.report.html", help="Output HTML file.")
    p_report.add_argument("--functional-weight", type=float, default=0.5)
    p_report.add_argument("--code-weight", type=float, default=0.5)

    return parser


def _cmd_analyze(args: argparse.Namespace, console: Console) -> int:
    model = load(args.file)
    summary = summarize(model, args.functional_weight, args.code_weight)
    if args.format == "json":
        # Plain stdout keeps the JSON byte-for-byte parseable (no wrapping/markup).
        print(summary_to_json(summary))
    else:
        render_summary_text(summary, console)
    if args.fail_under is not None and summary.overall_coverage_pct < args.fail_under:
        console.print(
            f"[bold red]FAIL[/bold red] overall coverage "
            f"{summary.overall_coverage_pct:.2f}% < --fail-under {args.fail_under:.2f}%",
            highlight=False,
        )
        return 2
    return 0


def _cmd_gaps(args: argparse.Namespace, console: Console) -> int:
    model = load(args.file)
    holes = find_holes(model, min_priority=args.min_priority)
    if args.format == "json":
        print(holes_to_json(holes))
    else:
        render_holes_text(holes, console)
    return 0


def _cmd_merge(args: argparse.Namespace, console: Console) -> int:
    if len(args.files) < 2:
        console.print("[yellow]note:[/yellow] merging a single file just normalises it.")
    models = [load(f) for f in args.files]
    merged = merge(models, name=args.name)
    dump(merged, args.output)
    summary = summarize(merged)
    console.print(
        f"[bold green]Merged[/bold green] {len(models)} file(s) into "
        f"[cyan]{args.output}[/cyan] "
        f"(overall {summary.overall_coverage_pct:.2f}%)."
    )
    return 0


def _cmd_report(args: argparse.Namespace, console: Console) -> int:
    model = load(args.file)
    out = render_html(model, args.output, args.functional_weight, args.code_weight)
    console.print(f"[bold green]Wrote[/bold green] HTML report to [cyan]{out}[/cyan].")
    return 0


_DISPATCH = {
    "analyze": _cmd_analyze,
    "gaps": _cmd_gaps,
    "merge": _cmd_merge,
    "report": _cmd_report,
}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    console = Console()
    handler = _DISPATCH[args.command]
    try:
        return handler(args, console)
    except CoverageParseError as exc:
        console.print(f"[bold red]error:[/bold red] {exc}", highlight=False)
        return 1
    except (ValueError, OSError) as exc:
        console.print(f"[bold red]error:[/bold red] {exc}", highlight=False)
        return 1


if __name__ == "__main__":
    sys.exit(main())
