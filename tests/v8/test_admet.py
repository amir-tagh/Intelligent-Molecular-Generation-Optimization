import numpy as np
import pandas as pd
import pytest

from v8.optimization.admet import (
    prediction_records,
    calculate_admet_ai,
    validate_output,
)


def mock_predictions(keys):

    return pd.DataFrame(
        {
            "Solubility_AqSolDB": [-3.0] * len(keys),
            "Lipophilicity_AstraZeneca": [2.0] * len(keys),
            "Extra_Endpoint": [0.5] * len(keys),
        },
        index=keys,
    )


def test_prediction_records():

    result = prediction_records(
        mock_predictions(["CC", "CCC"]),
        ["CC", "CCC"],
    )

    assert result["CC"]["Solubility_AqSolDB"] == -3.0

    assert result["CCC"]["Extra_Endpoint"] == 0.5


def test_prediction_identity_mismatch():

    with pytest.raises(ValueError):

        prediction_records(
            mock_predictions(["CC"]),
            ["CCC"],
        )


def test_missing_endpoint():

    predictions = mock_predictions(["CC"])

    predictions = predictions.drop(
        columns=["Solubility_AqSolDB"]
    )

    with pytest.raises(ValueError):

        prediction_records(
            predictions,
            ["CC"],
        )


def test_nonfinite_required_endpoint():

    predictions = mock_predictions(["CC"])

    predictions.loc[
        "CC", "Solubility_AqSolDB"
    ] = np.nan

    with pytest.raises(ValueError):

        prediction_records(
            predictions,
            ["CC"],
        )


def test_optional_missing_endpoint():

    predictions = mock_predictions(["CC"])

    predictions.loc[
        "CC", "Extra_Endpoint"
    ] = np.nan

    records = prediction_records(
        predictions,
        ["CC"],
    )

    assert records["CC"]["Extra_Endpoint"] is None


def test_admet_checkpoint_reuse(tmp_path):

    df = pd.DataFrame({
        "GeneratedID": ["A", "B", "C"],
        "SMILES": ["CC", "CCC", "CC"],
        "ADMET_SMILES": ["CC", "CCC", "CC"],
    })

    calls = []

    def factory():

        calls.append("model_loaded")

        def predict(keys):

            return prediction_records(
                mock_predictions(keys),
                keys,
            )

        return predict

    first = calculate_admet_ai(
        df,
        tmp_path,
        {"model": "mock"},
        batch_size=1,
        factory=factory,
    )

    second = calculate_admet_ai(
        df,
        tmp_path,
        {"model": "mock"},
        batch_size=1,
        factory=factory,
    )

    assert calls == ["model_loaded"]

    assert len(first) == 3

    assert first["GeneratedID"].tolist() == [
        "A", "B", "C"
    ]

    assert first["LogS_ADMETAI"].eq(-3.0).all()

    assert first["ADMETAI_Extra_Endpoint"].eq(0.5).all()

    pd.testing.assert_frame_equal(first, second)


def test_changed_model_creates_new_cache(tmp_path):

    df = pd.DataFrame({
        "ADMET_SMILES": ["CC", "CCC"]
    })

    calls = []

    def factory():

        calls.append("loaded")

        return lambda keys: prediction_records(
            mock_predictions(keys),
            keys,
        )

    for model in ["v1", "v2"]:

        calculate_admet_ai(
            df,
            tmp_path,
            {"model": model},
            factory=factory,
        )

    assert len(calls) == 2


def test_output_identity_validation():

    original = pd.DataFrame({
        "SMILES": ["CC"],
        "GeneratedID": ["A"],
    })

    output = original.copy()

    output["ADMET_SMILES"] = "CC"

    for col in [
        "LogS_ESOL",
        "LogS_ADMETAI",
        "LogD_7_4_ADMETAI",
        "LogS_Consensus",
        "Score_Solubility_Consensus",
    ]:
        output[col] = 0.5

    validate_output(original, output)

    output["GeneratedID"] = "B"

    with pytest.raises(AssertionError):

        validate_output(original, output)
