# VerifScope

**Verification coverage scope analyzer.** VerifScope ingests functional and
code coverage data from your verification runs, computes coverage metrics,
surfaces the highest-priority coverage gaps ("holes"), merges coverage across
multiple runs, and generates text, JSON, or a self-contained HTML dashboard.

It is language- and simulator-agnostic: you feed it a simple YAML/JSON coverage
document (easy to emit from any flow), and it does the analysis and reporting.

---

## Features

- **Functional coverage** modelling with coverpoints, bins, and crosses.
  Bins support `at_least` thresholds and a `priority` used to rank gaps.
- **Code coverage** modelling per module with arbitrary metrics (line, branch,
  toggle, ...).
- **Scope / gap analysis** — enumerate uncovered bins ranked by priority, then
  by how few hits they have.
- **Merge** multiple coverage runs (functional hits are summed; code metrics
  take the best observed).
- **Reports** — colourised terminal output, machine-readable JSON, and a
  polished standalone HTML dashboard.
- **CI gating** with `--fail-under`.

## Installation

```bash
python -m venv .venv
# Windows PowerShell:  .venv\Scripts\Activate.ps1
# macOS/Linux:         source .venv/bin/activate

pip install -e ".[dev]"
```

This installs the `verifscope` command.

## Quick start

```bash
# Summarise a coverage run
verifscope analyze examples/alu_nightly.yaml

# As JSON (for scripting / CI)
verifscope analyze examples/alu_nightly.yaml --format json

# List coverage holes, highest priority first
verifscope gaps examples/alu_nightly.yaml

# Only show the most important gaps
verifscope gaps examples/alu_nightly.yaml --min-priority 7

# Merge two runs into one aggregated model
verifscope merge examples/alu_nightly.yaml examples/alu_regression.json -o out/merged.yaml

# Generate an HTML dashboard
verifscope report examples/alu_nightly.yaml -o out/report.html

# Fail CI if overall coverage is under a threshold
verifscope analyze examples/alu_nightly.yaml --fail-under 90
```

You can also run it as a module: `python -m verifscope analyze ...`.

## Coverage file format

VerifScope reads a single schema in either YAML or JSON:

```yaml
name: alu_verification            # required
metadata:                         # optional free-form key/values
  dut: alu
  run: nightly-2026-07-03

functional:
  coverpoints:
    - name: opcode
      weight: 2.0                  # weight in the functional score (default 1)
      bins:
        - {name: ADD, hits: 128}
        - {name: MUL, hits: 0, priority: 9, description: "multiply path uncovered"}
        - {name: LONG_RUN, hits: 1, at_least: 5}   # needs >=5 hits to count
  crosses:
    - name: opcode_x_flags
      coverpoints: [opcode, flags]
      bins:
        - {name: "ADD.overflow", hits: 0, priority: 7}

code:
  modules:
    - name: alu_core
      line:   {covered: 142, total: 150}
      branch: {covered: 48,  total: 64}
      toggle: {covered: 410, total: 512}
```

### Field reference

| Field | Where | Meaning |
|-------|-------|---------|
| `name` | root | Run / model name (required). |
| `metadata` | root | Arbitrary key/values, shown in reports. |
| `functional.coverpoints[]` | root | Named collections of bins. |
| `functional.crosses[]` | root | Products of coverpoints, each with bins. |
| `weight` | coverpoint / cross | Relative weight in the functional score. |
| `bins[].hits` | bin | Times the scenario was observed (default 0). |
| `bins[].at_least` | bin | Hits required to count as covered (default 1). |
| `bins[].priority` | bin | 1–10 ranking used to sort holes (default 1). |
| `code.modules[]` | root | Per-module code coverage. Any key other than `name` is treated as a metric with `{covered, total}`. |

## How metrics are computed

- **Coverpoint / cross coverage** = covered bins ÷ total bins. A bin is covered
  when `hits >= at_least`.
- **Functional coverage** = weighted average of all coverpoint and cross
  coverages (by `weight`).
- **Code coverage** = total covered ÷ total across all modules and metrics.
- **Overall coverage** = weighted blend of functional and code coverage
  (`--functional-weight` / `--code-weight`, default 0.5 each). Dimensions with
  no data are dropped from the blend.

## Merge semantics

- Functional bins are matched by `(scope name, bin name)` and their `hits` are
  **summed** (union of stimulus across runs). The stricter `at_least` and higher
  `priority` are preserved.
- Code metrics are matched by `(module, metric)` and take the **maximum**
  `covered`/`total`. Raw counts cannot express a true union of covered lines, so
  the max is used as a conservative estimate — document this in your flow if you
  need exact merges.

## Project layout

```
src/verifscope/
  models.py      # dataclasses for the coverage model
  parsers.py     # YAML/JSON load & dump with validation
  analysis.py    # summarize(), find_holes(), merge()
  report.py      # text / JSON / HTML rendering
  cli.py         # argparse-based command-line interface
  templates/
    dashboard.html.j2
examples/        # sample coverage documents
tests/           # pytest suite
```

## Development

```bash
pip install -e ".[dev]"
pytest                     # run the test suite
pytest --cov=verifscope    # with coverage
```

## License

MIT — see [LICENSE](LICENSE).
