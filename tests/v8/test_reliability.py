"""Tests for production reliability utilities."""

import json
import random

import numpy as np
import pytest

from v8.core.reliability import (
    output_lock,
    RunLockedError,
    atomic_output,
    atomic_write_text,
    capture_rng,
    restore_rng,
    write_completion_manifest,
    validate_completion_manifest,
)


def test_output_lock(tmp_path):

    root = tmp_path / "generation"

    with output_lock(root):

        with pytest.raises(RunLockedError):

            with output_lock(root):
                pass


def test_lock_released_after_exception(tmp_path):

    root = tmp_path / "generation"

    with pytest.raises(RuntimeError):

        with output_lock(root):
            raise RuntimeError("Interrupted")

    with output_lock(root):
        pass


def test_atomic_output_success(tmp_path):

    path = tmp_path / "library.csv"

    atomic_write_text(path, "SMILES\nCCO\n")

    assert path.read_text() == "SMILES\nCCO\n"

    atomic_write_text(path, "SMILES\nCCN\n")

    assert path.read_text() == "SMILES\nCCN\n"


def test_atomic_output_failure(tmp_path):

    path = tmp_path / "library.csv"

    path.write_text("original")

    with pytest.raises(RuntimeError):

        with atomic_output(path) as temporary:

            temporary.write_text("incomplete")

            raise RuntimeError("Interrupted export")

    assert path.read_text() == "original"

    assert not list(tmp_path.glob("*.tmp"))


def test_rng_restoration():

    random.seed(42)
    np.random.seed(42)

    state = capture_rng()

    # Simulate a checkpoint serialization round trip.
    state = json.loads(json.dumps(state))

    expected_python = [
        random.random() for _ in range(10)
    ]

    expected_numpy = np.random.random(10)

    restore_rng(state)

    assert [
        random.random() for _ in range(10)
    ] == expected_python

    assert np.array_equal(
        np.random.random(10),
        expected_numpy,
    )


def test_torch_rng_restoration():

    torch = pytest.importorskip("torch")

    class Engine:
        pass

    engine = Engine()
    engine.torch = torch

    torch.manual_seed(42)

    state = capture_rng(engine)

    state = json.loads(json.dumps(state))

    expected = torch.rand(10)

    restore_rng(state, engine)

    assert torch.equal(
        expected,
        torch.rand(10),
    )


def test_completion_manifest(tmp_path):

    (tmp_path / "generated.csv").write_text(
        "SMILES\nCCO\n"
    )

    write_completion_manifest(
        tmp_path,
        "configuration_a",
        ["generated.csv"],
        accepted=1,
        requested=1,
    )

    assert validate_completion_manifest(
        tmp_path,
        "configuration_a",
        1,
        ["generated.csv"],
    )


def test_manifest_corruption(tmp_path):

    path = tmp_path / "generated.csv"

    path.write_text("SMILES\nCCO\n")

    write_completion_manifest(
        tmp_path,
        "configuration_a",
        ["generated.csv"],
        1,
        1,
    )

    path.write_text("corrupted")

    assert not validate_completion_manifest(
        tmp_path,
        "configuration_a",
        1,
        ["generated.csv"],
    )


def test_manifest_configuration_mismatch(tmp_path):

    (tmp_path / "generated.csv").write_text(
        "SMILES\nCCO\n"
    )

    write_completion_manifest(
        tmp_path,
        "configuration_a",
        ["generated.csv"],
        1,
        1,
    )

    assert not validate_completion_manifest(
        tmp_path,
        "configuration_b",
        1,
        ["generated.csv"],
    )


def test_shortfall_not_marked_complete(tmp_path):

    with pytest.raises(ValueError):

        write_completion_manifest(
            tmp_path,
            "configuration_a",
            [],
            accepted=80,
            requested=100,
        )

    assert not (
        tmp_path / "completion_manifest.json"
    ).exists()
