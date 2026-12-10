"""Persistent batch-level molecular prediction recovery."""

from pathlib import Path

from v8.core.checkpoint import (
    Checkpoint,
    CheckpointError,
    fingerprint,
)
from v8.core.reliability import output_lock


class PredictionCheckpoint:

    def __init__(
        self,
        directory,
        keys,
        configuration,
        batch_size=512,
    ):

        if batch_size <= 0:
            raise ValueError("Batch size must be positive")

        self.directory = Path(directory).resolve()

        self.directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.keys = list(dict.fromkeys(keys))

        if not self.keys:
            raise ValueError("No prediction keys supplied")

        if not all(
            isinstance(k, str) and k
            for k in self.keys
        ):
            raise ValueError("Invalid prediction keys")

        self.batch_size = batch_size

        self.configuration = {
            "prediction_configuration": configuration,
            "keys_hash": fingerprint(self.keys),
            "total_keys": len(self.keys),
            "batch_size": batch_size,
        }

        self.batches = [
            self.keys[i:i + batch_size]
            for i in range(
                0, len(self.keys), batch_size
            )
        ]

    def checkpoint(self, index):

        return Checkpoint(
            self.directory / f"batch_{index:06d}.json",
            {
                **self.configuration,
                "batch_index": index,
                "batch_keys": self.batches[index],
            },
        )

    def validate_records(self, records, keys):

        if not isinstance(records, dict):
            raise CheckpointError(
                "Predictions must be a dictionary"
            )

        if set(records) != set(keys):
            raise CheckpointError(
                "Prediction keys do not match batch keys"
            )

        if not all(
            isinstance(value, dict)
            for value in records.values()
        ):
            raise CheckpointError(
                "Each prediction must be a dictionary"
            )

    def run(self, predictor_factory):

        with output_lock(self.directory):

            return self._run(predictor_factory)

    def _run(self, predictor_factory):

        predictions = {}
        pending = []

        # Validate all existing checkpoints before
        # loading any prediction model.

        for index, keys in enumerate(self.batches):

            checkpoint = self.checkpoint(index)

            if checkpoint.exists():

                state = checkpoint.load()

                records = state["predictions"]

                self.validate_records(records, keys)

                predictions.update(records)

                print(
                    f"REUSED PREDICTION BATCH: "
                    f"{index + 1}/{len(self.batches)} "
                    f"({len(keys)} molecules)",
                    flush=True,
                )

            else:

                pending.append(index)

        reused = len(predictions)

        print(
            f"Previously committed predictions: "
            f"{reused}/{len(self.keys)}",
            flush=True,
        )

        # Lazy initialization: do not load the model
        # when all predictions are already available.

        predictor = (
            predictor_factory()
            if pending else None
        )

        for index in pending:

            keys = self.batches[index]

            records = predictor(keys)

            self.validate_records(records, keys)

            self.checkpoint(index).save({
                "predictions": records,
            })

            predictions.update(records)

            print(
                f"PREDICTION CHECKPOINT: "
                f"batch={index + 1}/{len(self.batches)} "
                f"completed={len(predictions)}"
                f"/{len(self.keys)}",
                flush=True,
            )

        if set(predictions) != set(self.keys):
            raise CheckpointError(
                "Incomplete prediction library"
            )

        print(
            f"PREDICTION COMPLETE: "
            f"total={len(predictions)} "
            f"reused={reused} "
            f"new={len(predictions) - reused}",
            flush=True,
        )

        return {
            key: predictions[key]
            for key in self.keys
        }
