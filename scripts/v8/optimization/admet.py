"""Checkpoint-enabled ADMET prediction for V8."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import molecular_admet as legacy

from rdkit import Chem
from rdkit.Chem import Descriptors

from v8.core.checkpoint import (
    atomic_write_json,
    fingerprint,
    file_sha256,
)

from v8.core.reliability import (
    atomic_output,
    output_lock,
)

from v8.core.prediction_checkpoint import (
    PredictionCheckpoint,
)

from v8.core.model_fingerprint import (
    environment_fingerprint,
    directory_fingerprint,
    source_fingerprint,
    device_fingerprint,
)


REQUIRED_ENDPOINTS = [
    "Solubility_AqSolDB",
    "Lipophilicity_AstraZeneca",
]


def prediction_records(predictions, keys):

    if not isinstance(predictions, pd.DataFrame):
        raise TypeError(
            "Unexpected ADMET-AI prediction type"
        )

    if not predictions.index.is_unique:
        raise ValueError("Duplicate prediction indices")

    if not predictions.columns.is_unique:
        raise ValueError("Duplicate prediction endpoints")

    if set(predictions.index) != set(keys):
        raise ValueError("Prediction identity mismatch")

    missing = [
        col for col in REQUIRED_ENDPOINTS
        if col not in predictions.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required endpoints: {missing}"
        )

    numeric = predictions.apply(
        pd.to_numeric,
        errors="raise",
    )

    if not np.isfinite(
        numeric[REQUIRED_ENDPOINTS].to_numpy()
    ).all():
        raise ValueError(
            "Non-finite required ADMET predictions"
        )

    records = {}

    for key in keys:

        records[key] = {
            str(col): (
                float(value)
                if pd.notna(value) and np.isfinite(value)
                else None
            )
            for col, value in numeric.loc[key].items()
        }

    return records


def predictor_factory():

    from admet_ai import ADMETModel

    print("Loading ADMET-AI models...", flush=True)

    model = ADMETModel()

    def predict(keys):

        predictions = model.predict(smiles=keys)

        return prediction_records(
            predictions,
            keys,
        )

    return predict


def model_configuration():

    import admet_ai
    import v8.core.prediction_checkpoint as pc
    import v8.core.checkpoint as cp
    import v8.core.model_fingerprint as mf

    root = Path(
        admet_ai.__file__
    ).resolve().parent

    return {
        "backend": "ADMET-AI",
        "environment": environment_fingerprint(),
        "device": device_fingerprint(),
        "model_package": directory_fingerprint(root),
        "source": source_fingerprint(
            __file__,
            legacy.__file__,
            pc.__file__,
            cp.__file__,
            mf.__file__,
        ),
    }


def calculate_admet_ai(
    df,
    checkpoint_root,
    configuration,
    batch_size=512,
    factory=predictor_factory,
):

    smiles = (
        df["ADMET_SMILES"]
        .dropna()
        .unique()
        .tolist()
    )

    if not smiles:
        raise ValueError("No valid molecules")

    cache_id = fingerprint({
        "configuration": configuration,
        "smiles": smiles,
        "batch_size": batch_size,
    })

    directory = Path(checkpoint_root) / cache_id

    engine = PredictionCheckpoint(
        directory=directory,
        keys=smiles,
        configuration=configuration,
        batch_size=batch_size,
    )

    records = engine.run(factory)

    schemas = {
        tuple(sorted(record))
        for record in records.values()
    }

    if len(schemas) != 1:
        raise ValueError(
            "Inconsistent prediction endpoint schemas"
        )

    predictions = pd.DataFrame.from_dict(
        records,
        orient="index",
    )

    for column in REQUIRED_ENDPOINTS:

        if column not in predictions:
            raise ValueError(
                f"Missing endpoint: {column}"
            )

        if not np.isfinite(
            predictions[column].to_numpy(dtype=float)
        ).all():
            raise ValueError(
                f"Invalid endpoint: {column}"
            )

    predictions = predictions.add_prefix(
        "ADMETAI_"
    )

    df = df.join(
        predictions,
        on="ADMET_SMILES",
    )

    df["LogS_ADMETAI"] = pd.to_numeric(
        df["ADMETAI_Solubility_AqSolDB"],
        errors="coerce",
    )

    df["LogD_7_4_ADMETAI"] = pd.to_numeric(
        df["ADMETAI_Lipophilicity_AstraZeneca"],
        errors="coerce",
    )

    df["ADMETAI_Solubility_uM"] = (
        10.0 ** df["LogS_ADMETAI"] * 1e6
    )

    mw_lookup = {
        s: Descriptors.MolWt(
            Chem.MolFromSmiles(s)
        )
        for s in smiles
    }

    mw = df["ADMET_SMILES"].map(mw_lookup)

    df["ADMETAI_Solubility_mg_mL"] = (
        10.0 ** df["LogS_ADMETAI"] * mw
    )

    df["Score_Solubility_ADMETAI"] = (
        legacy.solubility_score(
            df["LogS_ADMETAI"]
        )
    )

    return df


def validate_output(original, output):

    if len(original) != len(output):
        raise ValueError("Row count changed")

    pd.testing.assert_frame_equal(
        original.reset_index(drop=True),
        output[original.columns].reset_index(drop=True),
    )

    if output["ADMET_SMILES"].isna().any():
        raise ValueError("Invalid molecular identities")

    required = [
        "LogS_ESOL",
        "LogS_ADMETAI",
        "LogD_7_4_ADMETAI",
        "LogS_Consensus",
        "Score_Solubility_Consensus",
    ]

    for col in required:

        if not np.isfinite(
            output[col].to_numpy(dtype=float)
        ).all():
            raise ValueError(
                f"Incomplete predictions: {col}"
            )


def run(args):

    source = Path(args.input).resolve()
    output = Path(args.output).resolve()

    if source == output:
        raise ValueError(
            "Input and output must be different"
        )

    input_hash = file_sha256(source)

    original = pd.read_csv(source)

    if original.empty:
        raise ValueError("Empty input library")

    df = original.copy()

    if args.smiles_column not in df:
        raise ValueError("SMILES column missing")

    df["ADMET_SMILES"] = df[
        args.smiles_column
    ].map(legacy.canonicalize)

    if df["ADMET_SMILES"].isna().any():
        raise ValueError(
            "Input contains invalid molecules"
        )

    configuration = model_configuration()

    df = legacy.calculate_esol(df)

    df = calculate_admet_ai(
        df,
        checkpoint_root=args.checkpoint_dir,
        configuration=configuration,
        batch_size=args.batch_size,
    )

    df = legacy.compare_predictions(df)

    validate_output(original, df)

    if file_sha256(source) != input_hash:
        raise RuntimeError(
            "Input changed during prediction"
        )

    with atomic_output(output) as temporary:

        df.to_csv(temporary, index=False)

    summary = {
        "input": str(source),
        "input_sha256": input_hash,
        "output": str(output),
        "output_sha256": file_sha256(output),
        "backend": "both",
        "total_molecules": len(df),
        "valid_molecules": len(df),
        "unique_molecules": int(
            df["ADMET_SMILES"].nunique()
        ),
        "batch_size": args.batch_size,
        "prediction_configuration": configuration,
    }

    for column in [
        "LogS_ESOL",
        "LogS_ADMETAI",
        "LogD_7_4_ADMETAI",
        "LogS_Consensus",
    ]:

        values = df[column]

        summary[column] = {
            "count": int(values.count()),
            "mean": float(values.mean()),
            "median": float(values.median()),
            "min": float(values.min()),
            "max": float(values.max()),
        }

    atomic_write_json(
        output.with_suffix(".summary.json"),
        summary,
    )

    print(
        f"ADMET COMPLETE: {len(df)} molecules",
        flush=True,
    )

    print(f"Output: {output}", flush=True)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)

    parser.add_argument(
        "--checkpoint-dir",
        required=True,
    )

    parser.add_argument(
        "--smiles-column",
        default="SMILES",
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=512,
    )

    args = parser.parse_args()

    if args.batch_size <= 0:
        parser.error("Batch size must be positive")

    lock_root = Path(args.output).resolve()

    with output_lock(lock_root):
        run(args)


if __name__ == "__main__":
    main()
