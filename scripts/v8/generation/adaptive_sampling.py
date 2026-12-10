"""Bounded adaptive sampling recovery for LibInvent."""

from __future__ import annotations

import gc
import sys
from dataclasses import dataclass


@dataclass
class SamplingResult:
    rows: list
    requested: int
    attempts: int
    errors: list
    success: bool


def recoverable_error(exc):

    message = str(exc).lower()

    if isinstance(exc, IndexError):
        if "dimension out of range" in message:
            return "tensor_dimension"

    if isinstance(exc, RuntimeError):
        if "cuda" in message and "out of memory" in message:
            return "cuda_oom"

    return None


def adaptive_sample(
    engine,
    design,
    count,
    run_dir,
    max_attempts=5,
    minimum_batch=32,
):

    if min(count, max_attempts, minimum_batch) < 1:
        raise ValueError("Sampling parameters must be positive")

    current = int(count)
    floor = min(current, minimum_batch)
    errors = []

    for attempt in range(1, max_attempts + 1):

        error_type = None

        try:
            rows = engine.sample(
                design,
                current,
                run_dir / f"attempt_{attempt:02d}",
            )

            return SamplingResult(
                rows=rows,
                requested=current,
                attempts=attempt,
                errors=errors,
                success=True,
            )

        except Exception as exc:

            error_type = recoverable_error(exc)

            if error_type is None:
                raise

            errors.append({
                "attempt": attempt,
                "batch_size": current,
                "error_type": error_type,
                "message": str(exc),
            })

            print(
                f"WARNING: {error_type}; "
                f"attempt={attempt}/{max_attempts}; "
                f"batch_size={current}",
                file=sys.stderr,
                flush=True,
            )

        if error_type == "cuda_oom":
            gc.collect()

            torch = getattr(engine, "torch", None)

            if torch is not None and torch.cuda.is_available():
                torch.cuda.empty_cache()

        current = max(floor, current // 2)

    return SamplingResult(
        rows=[],
        requested=errors[-1]["batch_size"],
        attempts=max_attempts,
        errors=errors,
        success=False,
    )
