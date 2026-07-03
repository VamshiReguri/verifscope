import pytest

from verifscope.models import (
    Bin,
    CodeCoverage,
    CodeMetric,
    Coverpoint,
    CoverageModel,
    Cross,
    ModuleCoverage,
)


@pytest.fixture
def sample_model() -> CoverageModel:
    opcode = Coverpoint(
        name="opcode",
        weight=2.0,
        bins=[
            Bin("ADD", hits=10),
            Bin("SUB", hits=5),
            Bin("MUL", hits=0, priority=9),
            Bin("DIV", hits=0, priority=3),
        ],
    )
    flags = Coverpoint(
        name="flags",
        bins=[
            Bin("carry", hits=4),
            Bin("overflow", hits=0, priority=8),
        ],
    )
    cross = Cross(
        name="opcode_x_flags",
        coverpoints=["opcode", "flags"],
        weight=1.0,
        bins=[
            Bin("ADD.carry", hits=2),
            Bin("SUB.overflow", hits=0, priority=7),
        ],
    )
    code = CodeCoverage(
        modules=[
            ModuleCoverage(
                name="core",
                metrics={
                    "line": CodeMetric("line", covered=80, total=100),
                    "branch": CodeMetric("branch", covered=30, total=50),
                },
            )
        ]
    )
    return CoverageModel(
        name="sample",
        coverpoints=[opcode, flags],
        crosses=[cross],
        code=code,
        metadata={"dut": "sample"},
    )
