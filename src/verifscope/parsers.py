"""Load and serialise :class:`~verifscope.models.CoverageModel` instances.

Supported on-disk formats are YAML and JSON, sharing a single schema::

    name: <run name>
    metadata: {<free-form key/values>}
    functional:
      coverpoints:
        - name: opcode
          weight: 1.0
          bins:
            - {name: ADD, hits: 12}
            - {name: SUB, hits: 0, at_least: 2, priority: 5}
      crosses:
        - name: opcode_x_mode
          coverpoints: [opcode, mode]
          bins:
            - {name: "ADD.fast", hits: 3}
    code:
      modules:
        - name: alu
          line:   {covered: 120, total: 150}
          branch: {covered: 40, total: 60}
          toggle: {covered: 200, total: 512}

The loader is intentionally forgiving about ordering and optional keys but
raises :class:`CoverageParseError` with a helpful message on malformed input.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Union

import yaml

from .models import (
    Bin,
    CodeCoverage,
    CodeMetric,
    Coverpoint,
    CoverageModel,
    Cross,
    ModuleCoverage,
)

# Keys under a module that are not code metrics.
_RESERVED_MODULE_KEYS = {"name"}


class CoverageParseError(ValueError):
    """Raised when a coverage document cannot be parsed into a model."""


def _require_mapping(value: Any, context: str) -> Dict[str, Any]:
    if not isinstance(value, dict):
        raise CoverageParseError(f"{context}: expected a mapping, got {type(value).__name__}")
    return value


def _parse_bin(raw: Any, context: str) -> Bin:
    data = _require_mapping(raw, context)
    if "name" not in data:
        raise CoverageParseError(f"{context}: bin is missing required 'name'")
    try:
        return Bin(
            name=str(data["name"]),
            hits=int(data.get("hits", 0)),
            at_least=int(data.get("at_least", 1)),
            priority=int(data.get("priority", 1)),
            description=data.get("description"),
        )
    except (TypeError, ValueError) as exc:
        raise CoverageParseError(f"{context}: {exc}") from exc


def _parse_coverpoint(raw: Any, index: int) -> Coverpoint:
    data = _require_mapping(raw, f"coverpoint[{index}]")
    if "name" not in data:
        raise CoverageParseError(f"coverpoint[{index}]: missing required 'name'")
    name = str(data["name"])
    bins_raw = data.get("bins", []) or []
    bins = [_parse_bin(b, f"coverpoint '{name}' bin[{i}]") for i, b in enumerate(bins_raw)]
    return Coverpoint(
        name=name,
        bins=bins,
        weight=float(data.get("weight", 1.0)),
        description=data.get("description"),
    )


def _parse_cross(raw: Any, index: int) -> Cross:
    data = _require_mapping(raw, f"cross[{index}]")
    if "name" not in data:
        raise CoverageParseError(f"cross[{index}]: missing required 'name'")
    name = str(data["name"])
    bins_raw = data.get("bins", []) or []
    bins = [_parse_bin(b, f"cross '{name}' bin[{i}]") for i, b in enumerate(bins_raw)]
    return Cross(
        name=name,
        coverpoints=[str(c) for c in data.get("coverpoints", []) or []],
        bins=bins,
        weight=float(data.get("weight", 1.0)),
        description=data.get("description"),
    )


def _parse_module(raw: Any, index: int) -> ModuleCoverage:
    data = _require_mapping(raw, f"module[{index}]")
    if "name" not in data:
        raise CoverageParseError(f"module[{index}]: missing required 'name'")
    name = str(data["name"])
    metrics: Dict[str, CodeMetric] = {}
    for key, value in data.items():
        if key in _RESERVED_MODULE_KEYS:
            continue
        metric = _require_mapping(value, f"module '{name}' metric '{key}'")
        try:
            metrics[key] = CodeMetric(
                name=key,
                covered=int(metric.get("covered", 0)),
                total=int(metric.get("total", 0)),
            )
        except (TypeError, ValueError) as exc:
            raise CoverageParseError(f"module '{name}' metric '{key}': {exc}") from exc
    return ModuleCoverage(name=name, metrics=metrics)


def model_from_dict(data: Any) -> CoverageModel:
    """Build a :class:`CoverageModel` from a plain dict (already deserialised)."""
    data = _require_mapping(data, "document root")
    if "name" not in data:
        raise CoverageParseError("document root: missing required 'name'")

    functional = _require_mapping(data.get("functional", {}) or {}, "functional")
    coverpoints = [
        _parse_coverpoint(cp, i)
        for i, cp in enumerate(functional.get("coverpoints", []) or [])
    ]
    crosses = [
        _parse_cross(cr, i) for i, cr in enumerate(functional.get("crosses", []) or [])
    ]

    code_raw = _require_mapping(data.get("code", {}) or {}, "code")
    modules = [
        _parse_module(m, i) for i, m in enumerate(code_raw.get("modules", []) or [])
    ]

    return CoverageModel(
        name=str(data["name"]),
        coverpoints=coverpoints,
        crosses=crosses,
        code=CodeCoverage(modules=modules),
        metadata=dict(data.get("metadata", {}) or {}),
    )


def load(path: Union[str, Path]) -> CoverageModel:
    """Load a coverage model from a YAML or JSON file (by extension)."""
    path = Path(path)
    if not path.exists():
        raise CoverageParseError(f"file not found: {path}")
    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    try:
        if suffix in {".yaml", ".yml"}:
            data = yaml.safe_load(text)
        elif suffix == ".json":
            data = json.loads(text)
        else:
            # Fall back to YAML, which is a superset of JSON.
            data = yaml.safe_load(text)
    except (yaml.YAMLError, json.JSONDecodeError) as exc:
        raise CoverageParseError(f"{path}: could not parse document: {exc}") from exc
    if data is None:
        raise CoverageParseError(f"{path}: document is empty")
    return model_from_dict(data)


def dump(model: CoverageModel, path: Union[str, Path]) -> None:
    """Serialise a coverage model to YAML or JSON (by file extension)."""
    path = Path(path)
    data = model.to_dict()
    suffix = path.suffix.lower()
    if suffix == ".json":
        text = json.dumps(data, indent=2, sort_keys=False)
    else:
        text = yaml.safe_dump(data, sort_keys=False, default_flow_style=False)
    path.write_text(text, encoding="utf-8")
