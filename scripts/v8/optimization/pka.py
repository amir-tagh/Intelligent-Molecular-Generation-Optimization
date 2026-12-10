"""MolGpKa prediction with persistent batch recovery."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import prop_profiler
import torch

import molecular_pka as legacy

from v8.core import checkpoint
from v8.core import prediction_checkpoint
from v8.core import model_fingerprint

from v8.core.checkpoint import (
    fingerprint,
    file_sha256,
)

from v8.core.reliability import (
    output_lock,
    atomic_output,
)

from v8.core.prediction_checkpoint import PredictionCheckpoint

from v8.core.model_fingerprint import (
    environment_fingerprint,
    directory_fingerprint,
    source_fingerprint,
    device_fingerprint,
)


def model_configuration(device):

    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested but unavailable")

    return {
        "backend": "MolGpKa",
        "requested_device": device,
        "environment": environment_fingerprint(),
        "device": device_fingerprint(),
        "model_package": directory_fingerprint(
            Path(prop_profiler.__file__).parent
        ),
        "source": source_fingerprint(
            __file__,
            legacy.__file__,
            checkpoint.__file__,
            prediction_checkpoint.__file__,
            model_fingerprint.__file__,
        ),
    }


def predictor_factory(device):

    print("Loading MolGpKa models...", flush=True)

    predictor = legacy.MolecularPKA(device=device)

    def predict_batch(keys):

        records = {}

        for key in keys:

            result = predictor.predict(key)

            records[key] = {
                name: None if pd.isna(value) else value
                for name, value in result.items()
            }

        return records

    return predict_batch


def run(args):

    input_path = Path(args.input).resolve()
    output_path = Path(args.output).resolve()

    if input_path == output_path:
        raise ValueError("Input and output must differ")

    with output_lock(output_path):

        input_hash = file_sha256(input_path)

        df = pd.read_csv(input_path)

        if args.smiles_column not in df.columns:
            raise ValueError("SMILES column not found")

        if df.empty:
            raise ValueError("Empty input library")

        if df[args.smiles_column].isna().any():
            raise ValueError("Missing SMILES")

        keys = df[args.smiles_column].astype(str).tolist()
        unique_keys = list(dict.fromkeys(keys))

        configuration = model_configuration(args.device)

        cache_id = fingerprint({
            "configuration": configuration,
            "keys": unique_keys,
            "batch_size": args.batch_size,
        })

        recovery = PredictionCheckpoint(
            Path(args.checkpoint_dir) / cache_id,
            unique_keys,
            configuration,
            batch_size=args.batch_size,
        )

        records = recovery.run(
            lambda: predictor_factory(args.device)
        )

        predictions = pd.DataFrame(
            [records[key] for key in keys]
        )

        numeric_columns = [
            "pKa_Basic",
            "pKa_Acidic_Min",
            "pKa_Acidic_Max",
            "Num_Basic_Sites",
            "Num_Acidic_Sites",
        ]

        for col in numeric_columns:
            predictions[col] = pd.to_numeric(
                predictions[col], errors="raise"
            )

        predictions["Score_CNS_pKa"] = predictions.apply(
            legacy.basic_pka_desirability,
            axis=1,
        )

        if set(df.columns) & set(predictions.columns):
            raise ValueError("Prediction columns already exist")

        output = pd.concat(
            [
                df.reset_index(drop=True),
                predictions.reset_index(drop=True),
            ],
            axis=1,
        )

        pd.testing.assert_frame_equal(
            df.reset_index(drop=True),
            output[df.columns],
        )

        if file_sha256(input_path) != input_hash:
            raise RuntimeError("Input changed during prediction")

        output_path.parent.mkdir(
            parents=True, exist_ok=True
        )

        with atomic_output(output_path) as temporary:
            output.to_csv(temporary, index=False)

        print("\nPrediction status:")
        print(output["pKa_Status"].value_counts())

        print("Input molecules:", len(df))
        print("Unique molecules:", len(unique_keys))
        print(f"COMPLETE: {output_path}")


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--checkpoint-dir", required=True)
    parser.add_argument("--smiles-column", default="SMILES")
    parser.add_argument("--batch-size", type=int, default=128)

    parser.add_argument(
        "--device",
        choices=["cpu", "cuda"],
        default="cpu",
    )

    run(parser.parse_args())


if __name__ == "__main__":
    main()
