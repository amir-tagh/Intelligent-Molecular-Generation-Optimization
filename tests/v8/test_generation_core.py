import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from v8.core.checkpoint import (
    Checkpoint,
    CheckpointError,
)

from v8.generation.adaptive_sampling import (
    adaptive_sample,
)


class MockSampler:

    def __init__(self, failures=0, error=None):
        self.failures = failures
        self.error = error or IndexError(
            "Dimension out of range"
        )
        self.calls = []

    def sample(self, design, count, run_dir):
        self.calls.append(count)

        if len(self.calls) <= self.failures:
            raise self.error

        return [{"SMILES": "CCO"}]


def test_checkpoint_roundtrip(tmp_path):

    cp = Checkpoint(
        tmp_path / "checkpoint.json",
        {"target": 1000},
    )

    state = {
        "accepted": [{"SMILES": "CCO"}],
        "next_batch": 2,
    }

    cp.save(state)

    assert cp.exists()
    assert cp.load() == state


def test_checkpoint_configuration_mismatch(tmp_path):

    path = tmp_path / "checkpoint.json"

    Checkpoint(path, {"target": 100}).save(
        {"accepted": []}
    )

    with pytest.raises(CheckpointError):
        Checkpoint(
            path, {"target": 1000}
        ).load()


def test_checkpoint_corruption(tmp_path):

    path = tmp_path / "checkpoint.json"
    cp = Checkpoint(path, {"target": 100})

    cp.save({"accepted": 10})

    envelope = json.loads(path.read_text())
    envelope["payload"]["state"]["accepted"] = 999
    path.write_text(json.dumps(envelope))

    with pytest.raises(CheckpointError):
        cp.load()


def test_checkpoint_replacement(tmp_path):

    cp = Checkpoint(
        tmp_path / "checkpoint.json",
        {"target": 100},
    )

    cp.save({"accepted": 10})
    cp.save({"accepted": 20})

    assert cp.load()["accepted"] == 20


def test_sampling_success(tmp_path):

    engine = MockSampler()

    result = adaptive_sample(
        engine, {}, 512, tmp_path
    )

    assert result.success
    assert result.attempts == 1
    assert engine.calls == [512]


def test_adaptive_dimension_recovery(tmp_path):

    engine = MockSampler(failures=2)

    result = adaptive_sample(
        engine, {}, 512, tmp_path
    )

    assert result.success
    assert result.requested == 128
    assert result.attempts == 3
    assert engine.calls == [512, 256, 128]
    assert len(result.errors) == 2


def test_cuda_oom_recovery(tmp_path):

    engine = MockSampler(
        failures=1,
        error=RuntimeError("CUDA out of memory"),
    )

    result = adaptive_sample(
        engine, {}, 512, tmp_path
    )

    assert result.success
    assert engine.calls == [512, 256]
    assert result.errors[0]["error_type"] == "cuda_oom"


def test_sampling_retry_exhaustion(tmp_path):

    engine = MockSampler(failures=10)

    result = adaptive_sample(
        engine, {}, 512, tmp_path
    )

    assert not result.success
    assert result.rows == []
    assert result.attempts == 5
    assert engine.calls == [512, 256, 128, 64, 32]


def test_unexpected_error_propagates(tmp_path):

    engine = MockSampler(
        failures=1,
        error=ValueError("Unexpected model error"),
    )

    with pytest.raises(ValueError):
        adaptive_sample(
            engine, {}, 512, tmp_path
        )


def test_small_batch(tmp_path):

    engine = MockSampler(failures=1)

    result = adaptive_sample(
        engine, {}, 16, tmp_path
    )

    assert result.success
    assert engine.calls == [16, 16]
