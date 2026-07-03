import json

import pytest

from verifscope.parsers import CoverageParseError, dump, load, model_from_dict

VALID_DOC = {
    "name": "run",
    "metadata": {"dut": "x"},
    "functional": {
        "coverpoints": [
            {"name": "op", "weight": 2, "bins": [{"name": "a", "hits": 3}, {"name": "b"}]}
        ],
        "crosses": [
            {"name": "x", "coverpoints": ["op"], "bins": [{"name": "a.b", "hits": 0}]}
        ],
    },
    "code": {
        "modules": [
            {"name": "m", "line": {"covered": 5, "total": 10}}
        ]
    },
}


def test_model_from_dict_roundtrip_shape():
    model = model_from_dict(VALID_DOC)
    assert model.name == "run"
    assert model.metadata == {"dut": "x"}
    assert len(model.coverpoints) == 1
    assert model.coverpoints[0].weight == 2
    assert model.coverpoints[0].bins[1].hits == 0  # default
    assert len(model.crosses) == 1
    assert model.code.modules[0].metrics["line"].total == 10


def test_missing_name_raises():
    with pytest.raises(CoverageParseError):
        model_from_dict({"functional": {}})


def test_bin_missing_name_raises():
    with pytest.raises(CoverageParseError):
        model_from_dict({"name": "r", "functional": {"coverpoints": [{"name": "c", "bins": [{"hits": 1}]}]}})


def test_load_yaml_and_json_equivalent(tmp_path):
    yaml_path = tmp_path / "c.yaml"
    json_path = tmp_path / "c.json"
    import yaml

    yaml_path.write_text(yaml.safe_dump(VALID_DOC), encoding="utf-8")
    json_path.write_text(json.dumps(VALID_DOC), encoding="utf-8")

    m1 = load(yaml_path)
    m2 = load(json_path)
    assert m1.to_dict() == m2.to_dict()


def test_load_missing_file():
    with pytest.raises(CoverageParseError):
        load("does_not_exist_12345.yaml")


def test_dump_then_load_roundtrip(tmp_path):
    model = model_from_dict(VALID_DOC)
    out = tmp_path / "out.yaml"
    dump(model, out)
    reloaded = load(out)
    assert reloaded.to_dict() == model.to_dict()


def test_examples_load():
    from pathlib import Path

    examples = Path(__file__).resolve().parents[1] / "examples"
    for name in ("alu_nightly.yaml", "alu_regression.json"):
        model = load(examples / name)
        assert model.name
