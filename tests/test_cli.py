import json
from pathlib import Path

from verifscope.cli import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
NIGHTLY = str(EXAMPLES / "alu_nightly.yaml")
REGRESSION = str(EXAMPLES / "alu_regression.json")


def test_analyze_text(capsys):
    rc = main(["analyze", NIGHTLY])
    out = capsys.readouterr().out
    assert rc == 0
    assert "VerifScope summary" in out
    assert "alu_verification" in out


def test_analyze_json(capsys):
    rc = main(["analyze", NIGHTLY, "--format", "json"])
    out = capsys.readouterr().out
    assert rc == 0
    data = json.loads(out)
    assert data["name"] == "alu_verification"
    assert "overall_coverage_pct" in data


def test_analyze_fail_under_triggers(capsys):
    rc = main(["analyze", NIGHTLY, "--fail-under", "100"])
    assert rc == 2
    assert "FAIL" in capsys.readouterr().out


def test_analyze_fail_under_passes():
    rc = main(["analyze", NIGHTLY, "--fail-under", "1"])
    assert rc == 0


def test_gaps_json_sorted(capsys):
    rc = main(["gaps", NIGHTLY, "--format", "json"])
    out = capsys.readouterr().out
    assert rc == 0
    holes = json.loads(out)
    assert holes, "expected some holes"
    prios = [h["priority"] for h in holes]
    assert prios == sorted(prios, reverse=True)


def test_gaps_min_priority(capsys):
    rc = main(["gaps", NIGHTLY, "--format", "json", "--min-priority", "9"])
    out = capsys.readouterr().out
    assert rc == 0
    holes = json.loads(out)
    assert all(h["priority"] >= 9 for h in holes)


def test_merge_writes_output(tmp_path, capsys):
    out = tmp_path / "merged.yaml"
    rc = main(["merge", NIGHTLY, REGRESSION, "-o", str(out)])
    assert rc == 0
    assert out.exists()
    from verifscope.parsers import load

    merged = load(out)
    assert merged.metadata["merged_count"] == 2


def test_report_generates_html(tmp_path, capsys):
    out = tmp_path / "report.html"
    rc = main(["report", NIGHTLY, "-o", str(out)])
    assert rc == 0
    assert out.exists()
    html = out.read_text(encoding="utf-8")
    assert "VerifScope report" in html
    assert "alu_verification" in html


def test_bad_file_returns_error(capsys):
    rc = main(["analyze", "nonexistent_file.yaml"])
    assert rc == 1
    assert "error:" in capsys.readouterr().out
