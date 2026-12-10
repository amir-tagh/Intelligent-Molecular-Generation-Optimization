import pytest

from v8.core.checkpoint import CheckpointError
from v8.core.prediction_checkpoint import (
    PredictionCheckpoint,
)


KEYS = ["A", "B", "C", "D", "E"]


def make_engine(tmp_path, **kwargs):

    settings = {
        "directory": tmp_path / "predictions",
        "keys": KEYS,
        "configuration": {"model": "mock-v1"},
        "batch_size": 2,
    }

    settings.update(kwargs)

    return PredictionCheckpoint(**settings)


def mock_predictor(keys):

    return {
        key: {"value": ord(key)}
        for key in keys
    }


def test_complete_prediction(tmp_path):

    engine = make_engine(tmp_path)

    result = engine.run(
        lambda: mock_predictor
    )

    assert list(result) == KEYS
    assert result["A"]["value"] == 65

    assert len(list(
        engine.directory.glob("batch_*.json")
    )) == 3


def test_complete_reuse_without_model(tmp_path):

    engine = make_engine(tmp_path)

    first = engine.run(
        lambda: mock_predictor
    )

    def forbidden():
        pytest.fail("Model should not be loaded")

    second = engine.run(forbidden)

    assert first == second


def test_interruption_and_resume(tmp_path):

    engine = make_engine(tmp_path)

    calls = []

    def interrupted(keys):

        calls.append(list(keys))

        if keys == ["C", "D"]:
            raise KeyboardInterrupt()

        return mock_predictor(keys)

    with pytest.raises(KeyboardInterrupt):

        engine.run(lambda: interrupted)

    assert engine.checkpoint(0).exists()
    assert not engine.checkpoint(1).exists()

    resumed_calls = []

    def resumed(keys):

        resumed_calls.append(list(keys))

        return mock_predictor(keys)

    result = engine.run(lambda: resumed)

    assert resumed_calls == [
        ["C", "D"],
        ["E"],
    ]

    assert list(result) == KEYS
    assert result["A"]["value"] == 65


def test_corrupted_checkpoint(tmp_path):

    engine = make_engine(tmp_path)

    engine.run(lambda: mock_predictor)

    engine.checkpoint(0).path.write_text(
        "corrupted"
    )

    with pytest.raises(CheckpointError):

        engine.run(lambda: mock_predictor)


def test_configuration_mismatch(tmp_path):

    engine = make_engine(tmp_path)

    engine.run(lambda: mock_predictor)

    changed = make_engine(
        tmp_path,
        configuration={"model": "mock-v2"},
    )

    with pytest.raises(CheckpointError):

        changed.run(lambda: mock_predictor)


def test_input_change(tmp_path):

    engine = make_engine(tmp_path)

    engine.run(lambda: mock_predictor)

    changed = make_engine(
        tmp_path,
        keys=["A", "B", "X"],
    )

    with pytest.raises(CheckpointError):

        changed.run(lambda: mock_predictor)


def test_missing_prediction(tmp_path):

    engine = make_engine(tmp_path)

    def incomplete(keys):

        return {
            keys[0]: {"value": 1}
        }

    with pytest.raises(CheckpointError):

        engine.run(lambda: incomplete)

    assert not engine.checkpoint(0).exists()


def test_unexpected_prediction(tmp_path):

    engine = make_engine(tmp_path)

    def invalid(keys):

        result = mock_predictor(keys)
        result["unexpected"] = {"value": 1}

        return result

    with pytest.raises(CheckpointError):

        engine.run(lambda: invalid)


def test_duplicate_keys(tmp_path):

    engine = make_engine(
        tmp_path,
        keys=["A", "A", "B", "B", "C"],
    )

    result = engine.run(
        lambda: mock_predictor
    )

    assert list(result) == ["A", "B", "C"]


def test_invalid_batch_size(tmp_path):

    with pytest.raises(ValueError):

        make_engine(
            tmp_path,
            batch_size=0,
        )


def test_batch_size_change(tmp_path):

    engine = make_engine(tmp_path)

    engine.run(lambda: mock_predictor)

    changed = make_engine(
        tmp_path,
        batch_size=3,
    )

    with pytest.raises(CheckpointError):

        changed.run(lambda: mock_predictor)


def test_prediction_failure_recovery(tmp_path):

    engine = make_engine(tmp_path)

    def failed(keys):

        raise RuntimeError(
            "Prediction model failed"
        )

    with pytest.raises(RuntimeError):

        engine.run(lambda: failed)

    assert not engine.checkpoint(0).exists()

    result = engine.run(
        lambda: mock_predictor
    )

    assert len(result) == len(KEYS)
