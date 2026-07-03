from verifscope.analysis import find_holes, merge, summarize
from verifscope.models import Bin, Coverpoint, CoverageModel


def test_summarize_counts(sample_model):
    s = summarize(sample_model)
    assert s.name == "sample"
    assert s.total_bins == 8
    assert s.covered_bins == 4
    assert s.hole_count == 4
    assert len(s.items) == 3  # 2 coverpoints + 1 cross
    assert len(s.modules) == 1


def test_find_holes_sorted_by_priority(sample_model):
    holes = find_holes(sample_model)
    priorities = [h.priority for h in holes]
    assert priorities == sorted(priorities, reverse=True)
    # highest priority hole is MUL (9)
    assert holes[0].bin_name == "MUL"


def test_find_holes_min_priority_filter(sample_model):
    holes = find_holes(sample_model, min_priority=8)
    names = {h.bin_name for h in holes}
    assert names == {"MUL", "overflow"}  # priority 9 and 8


def test_merge_sums_hits():
    a = CoverageModel(
        name="a",
        coverpoints=[Coverpoint("op", bins=[Bin("ADD", 3), Bin("SUB", 0)])],
    )
    b = CoverageModel(
        name="b",
        coverpoints=[Coverpoint("op", bins=[Bin("ADD", 2), Bin("SUB", 1), Bin("MUL", 5)])],
    )
    merged = merge([a, b], name="combined")
    assert merged.name == "combined"
    op = merged.coverpoints[0]
    by_name = {x.name: x.hits for x in op.bins}
    assert by_name == {"ADD": 5, "SUB": 1, "MUL": 5}
    assert merged.metadata["merged_count"] == 2


def test_merge_improves_coverage():
    a = CoverageModel(name="a", coverpoints=[Coverpoint("op", bins=[Bin("ADD", 1), Bin("SUB", 0)])])
    b = CoverageModel(name="b", coverpoints=[Coverpoint("op", bins=[Bin("SUB", 4)])])
    assert summarize(a).functional_coverage_pct == 50.0
    merged = merge([a, b])
    assert summarize(merged).functional_coverage_pct == 100.0


def test_merge_code_takes_max():
    from verifscope.models import CodeCoverage, CodeMetric, ModuleCoverage

    a = CoverageModel(
        name="a",
        code=CodeCoverage(modules=[ModuleCoverage("m", {"line": CodeMetric("line", 5, 10)})]),
    )
    b = CoverageModel(
        name="b",
        code=CodeCoverage(modules=[ModuleCoverage("m", {"line": CodeMetric("line", 8, 10)})]),
    )
    merged = merge([a, b])
    assert merged.code.modules[0].metrics["line"].covered == 8


def test_merge_requires_model():
    import pytest

    with pytest.raises(ValueError):
        merge([])
