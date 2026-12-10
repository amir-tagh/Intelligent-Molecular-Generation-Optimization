"""Integration tests for V8 molecular generation recovery."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from v8.generation import scaffold_libinvent as gen


class SimulatedInterruption(RuntimeError):
    pass


class MockEngine:

    def __init__(self, interrupt_after=None):
        self.calls = []
        self.interrupt_after = interrupt_after

    def sample(self, design, count, run_dir):

        batch = run_dir.parent.name

        self.calls.append(batch)

        if (
            self.interrupt_after is not None
            and len(self.calls) > self.interrupt_after
        ):
            raise SimulatedInterruption(
                "Simulated interruption"
            )

        molecules = {
            "design_0001_round_01": "Cc1ccccc1",
            "design_0002_round_01": "CCc1ccccc1",
            "design_0003_round_01": "CCCc1ccccc1",
        }

        return [{
            "SMILES": molecules.get(
                batch, "CCCCc1ccccc1"
            ),
            "R-groups": "",
            "NLL": 1.0,
        }]


def make_args(tmp_path, monkeypatch):

    model = tmp_path / "mock.prior"
    model.write_text("mock model")

    monkeypatch.setattr(sys, "argv", [
        "scaffold_libinvent",
        "--smiles", "c1ccccc1",
        "--model", str(model),
        "--out", str(tmp_path / "generation"),
        "--num-molecules", "3",
        "--max-rounds", "3",
        "--batch-size", "8",
        "--min-samples", "2",
        "--device", "cpu",
        "--no-filters",
    ])

    return gen.parse_args()


def read_checkpoint(args):

    path = args.out / "generation_checkpoint.json"

    return json.loads(
        path.read_text()
    )["payload"]["state"]


def test_interruption_and_resume(tmp_path, monkeypatch):

    args = make_args(tmp_path, monkeypatch)

    interrupted = MockEngine(interrupt_after=2)

    with pytest.raises(SimulatedInterruption):
        gen.process_hit(args, interrupted, None)

    state = read_checkpoint(args)

    assert len(state["generated"]) == 2
    assert len(state["completed_batches"]) == 2

    preserved = [
        row["SMILES"]
        for row in state["generated"]
    ]

    args.resume = True

    resumed = MockEngine()

    gen.process_hit(args, resumed, None)

    final = read_checkpoint(args)

    assert len(final["generated"]) == 3
    assert len(final["completed_batches"]) == 3

    assert [
        row["SMILES"]
        for row in final["generated"][:2]
    ] == preserved

    assert resumed.calls == [
        "design_0003_round_01"
    ]

    assert (args.out / "generated.csv").is_file()
    assert (args.out / "timing.json").is_file()


def test_completed_parent_not_resampled(
    tmp_path, monkeypatch
):

    args = make_args(tmp_path, monkeypatch)

    engine = MockEngine()

    gen.process_hit(args, engine, None)

    original = read_checkpoint(args)

    assert len(original["generated"]) == 3

    args.resume = True

    resumed = MockEngine()

    gen.process_hit(args, resumed, None)

    final = read_checkpoint(args)

    assert resumed.calls == []
    assert final["generated"] == original["generated"]


def test_resume_requires_identical_settings(
    tmp_path, monkeypatch
):

    args = make_args(tmp_path, monkeypatch)

    gen.process_hit(args, MockEngine(), None)

    args.resume = True
    args.num_molecules = 4

    with pytest.raises(gen.CheckpointError):
        gen.process_hit(args, MockEngine(), None)


def test_corrupted_checkpoint_rejected(
    tmp_path, monkeypatch
):

    args = make_args(tmp_path, monkeypatch)

    gen.process_hit(args, MockEngine(), None)

    path = args.out / "generation_checkpoint.json"

    envelope = json.loads(path.read_text())

    envelope["payload"]["state"]["generated"] = []

    path.write_text(json.dumps(envelope))

    args.resume = True

    with pytest.raises(gen.CheckpointError):
        gen.process_hit(args, MockEngine(), None)


def test_extra_recovery_rounds(tmp_path, monkeypatch):

    args = make_args(tmp_path, monkeypatch)

    args.num_molecules = 4
    args.max_rounds = 1
    args.extra_recovery_rounds = 2

    engine = MockEngine()

    gen.process_hit(args, engine, None)

    state = read_checkpoint(args)

    assert len(state["generated"]) == 4

    assert engine.calls == [
        "design_0001_round_01",
        "design_0002_round_01",
        "design_0003_round_01",
        "design_0001_round_02",
    ]


def test_bounded_shortfall(tmp_path, monkeypatch):

    args = make_args(tmp_path, monkeypatch)

    args.num_molecules = 10
    args.max_rounds = 1
    args.extra_recovery_rounds = 2

    engine = MockEngine()

    gen.process_hit(args, engine, None)

    state = read_checkpoint(args)

    assert len(state["generated"]) == 4
    assert len(engine.calls) == 9
    assert len(state["completed_batches"]) == 9

    assert not (
        args.out / "completion_manifest.json"
    ).exists()


def test_integrated_rng_restoration(tmp_path, monkeypatch):

    import random
    import numpy as np

    args = make_args(tmp_path, monkeypatch)

    random.seed(42)
    np.random.seed(42)

    class RandomEngine(MockEngine):

        def __init__(self, interrupt_after=None):
            super().__init__(interrupt_after)
            self.random_values = []

        def sample(self, design, count, run_dir):

            self.random_values.append((
                random.random(),
                float(np.random.random()),
            ))

            return super().sample(
                design, count, run_dir
            )

    interrupted = RandomEngine(interrupt_after=2)

    with pytest.raises(SimulatedInterruption):

        gen.process_hit(args, interrupted, None)

    expected = interrupted.random_values[-1]

    # Deliberately disturb the RNG states.
    random.seed(999)
    np.random.seed(999)

    args.resume = True

    resumed = RandomEngine()

    gen.process_hit(args, resumed, None)

    assert resumed.random_values[0] == expected
    assert len(read_checkpoint(args)["generated"]) == 3


def test_complete_run_reuse(tmp_path, monkeypatch):

    args = make_args(tmp_path, monkeypatch)

    engine = MockEngine()
    engine.load_seconds = 0.0

    monkeypatch.setattr(
        gen,
        "PersistentSampler",
        lambda args: engine,
    )

    gen.run_generation(args)

    manifest = args.out / "completion_manifest.json"

    assert manifest.is_file()

    original = json.loads(manifest.read_text())

    assert original["status"] == "complete"
    assert original["accepted"] == 3

    library = args.out / "combined_generated.csv"
    original_bytes = library.read_bytes()

    def forbidden_model_load(args):
        pytest.fail(
            "Completed run must not load the model"
        )

    monkeypatch.setattr(
        gen,
        "PersistentSampler",
        forbidden_model_load,
    )

    args.resume = True

    gen.run_generation(args)

    assert library.read_bytes() == original_bytes
    assert json.loads(manifest.read_text()) == original


def test_corrupted_export_rebuilt(tmp_path, monkeypatch):

    args = make_args(tmp_path, monkeypatch)

    engine = MockEngine()
    engine.load_seconds = 0.0

    monkeypatch.setattr(
        gen,
        "PersistentSampler",
        lambda args: engine,
    )

    gen.run_generation(args)

    library = args.out / "combined_generated.csv"

    original = library.read_bytes()

    library.write_text("CORRUPTED")

    resumed = MockEngine()
    resumed.load_seconds = 0.0

    monkeypatch.setattr(
        gen,
        "PersistentSampler",
        lambda args: resumed,
    )

    args.resume = True

    gen.run_generation(args)

    assert resumed.calls == []
    assert library.read_bytes() == original

    manifest = json.loads(
        (args.out / "completion_manifest.json").read_text()
    )

    assert manifest["status"] == "complete"


def test_shortfall_run_fails_closed(tmp_path, monkeypatch):

    args = make_args(tmp_path, monkeypatch)

    args.num_molecules = 10
    args.max_rounds = 1
    args.extra_recovery_rounds = 1

    engine = MockEngine()
    engine.load_seconds = 0.0

    monkeypatch.setattr(
        gen,
        "PersistentSampler",
        lambda args: engine,
    )

    with pytest.raises(SystemExit) as exc:

        gen.run_generation(args)

    assert exc.value.code == 1

    assert len(engine.calls) == 6

    assert not (
        args.out / "completion_manifest.json"
    ).exists()

    import csv

    with (args.out / "overall_summary.csv").open() as f:

        rows = list(csv.DictReader(f))

    assert len(rows) == 1
    assert rows[0]["Status"] == "shortfall"
    assert int(rows[0]["Accepted"]) == 4
    assert int(rows[0]["Requested"]) == 10
