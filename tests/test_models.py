import pytest

from verifscope.models import Bin, CodeMetric, Coverpoint, Cross


def test_bin_covered_threshold():
    assert Bin("a", hits=1).is_covered
    assert not Bin("a", hits=0).is_covered
    assert not Bin("a", hits=1, at_least=2).is_covered
    assert Bin("a", hits=2, at_least=2).is_covered


def test_bin_validation():
    with pytest.raises(ValueError):
        Bin("bad", hits=-1)
    with pytest.raises(ValueError):
        Bin("bad", at_least=0)


def test_coverpoint_coverage_pct():
    cp = Coverpoint("op", bins=[Bin("a", 1), Bin("b", 0), Bin("c", 3), Bin("d", 0)])
    assert cp.total_bins == 4
    assert cp.covered_bins == 2
    assert cp.coverage_pct == 50.0
    assert {b.name for b in cp.holes()} == {"b", "d"}


def test_empty_coverpoint_is_zero_not_error():
    cp = Coverpoint("empty", bins=[])
    assert cp.coverage_pct == 0.0


def test_code_metric_validation():
    with pytest.raises(ValueError):
        CodeMetric("line", covered=10, total=5)


def test_cross_coverage():
    cr = Cross("x", coverpoints=["a", "b"], bins=[Bin("a.b", 1), Bin("a.c", 0)])
    assert cr.coverage_pct == 50.0


def test_functional_coverage_weighted(sample_model):
    # opcode: 2/4 = 50% (w=2), flags: 1/2 = 50% (w=1), cross: 1/2 = 50% (w=1)
    assert sample_model.functional_coverage_pct == 50.0


def test_code_coverage_pct(sample_model):
    # (80 + 30) / (100 + 50) = 110/150 = 73.33
    assert sample_model.code_coverage_pct == pytest.approx(73.33, abs=0.01)


def test_overall_blend(sample_model):
    overall = sample_model.overall_coverage_pct()
    # blend of 50 and 73.33 at equal weight
    assert overall == pytest.approx((50.0 + 73.33) / 2, abs=0.01)


def test_overall_drops_empty_dimension():
    from verifscope.models import CoverageModel

    only_func = CoverageModel(
        name="f",
        coverpoints=[Coverpoint("op", bins=[Bin("a", 1), Bin("b", 0)])],
    )
    # No code coverage, so overall == functional.
    assert only_func.overall_coverage_pct() == only_func.functional_coverage_pct == 50.0
