"""Production reliability utilities for IMGO V8."""

from __future__ import annotations

import os
import json
import fcntl
import random
import tempfile

from pathlib import Path
from contextlib import contextmanager

from v8.core.checkpoint import (
    atomic_write_json,
    file_sha256,
    CheckpointError,
)


class RunLockedError(RuntimeError):
    pass


@contextmanager
def output_lock(root):
    """Exclusive process-level lock for an output directory."""

    root = Path(root).resolve()
    root.parent.mkdir(parents=True, exist_ok=True)

    lock_path = root.parent / f".{root.name}.lock"

    with lock_path.open("a+") as handle:

        try:
            fcntl.flock(
                handle.fileno(),
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )
        except BlockingIOError as exc:
            raise RunLockedError(
                f"Another process owns output directory: {root}"
            ) from exc

        try:
            handle.seek(0)
            handle.truncate()

            handle.write(
                json.dumps({
                    "pid": os.getpid(),
                    "output": str(root),
                    "slurm_job": os.environ.get("SLURM_JOB_ID"),
                })
            )

            handle.flush()
            yield

        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


@contextmanager
def atomic_output(path):
    """Write to a temporary file and commit by atomic replacement."""

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
    )

    os.close(fd)
    temporary = Path(temporary)

    try:
        yield temporary

        with temporary.open("rb") as handle:
            os.fsync(handle.fileno())

        os.replace(temporary, path)

        directory_fd = os.open(path.parent, os.O_RDONLY)

        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)

    finally:
        temporary.unlink(missing_ok=True)


def atomic_write_text(path, content):

    with atomic_output(path) as temporary:
        temporary.write_text(content, encoding="utf-8")


def capture_rng(engine=None):
    """Capture JSON-serializable random generator states."""

    import numpy as np

    numpy_state = np.random.get_state()

    state = {
        "python": random.getstate(),
        "numpy": [
            numpy_state[0],
            numpy_state[1].tolist(),
            int(numpy_state[2]),
            int(numpy_state[3]),
            float(numpy_state[4]),
        ],
        "torch_cpu": None,
        "torch_cuda": None,
    }

    torch = getattr(engine, "torch", None)

    if torch is not None:

        state["torch_cpu"] = (
            torch.get_rng_state().tolist()
        )

        if torch.cuda.is_initialized():

            state["torch_cuda"] = [
                x.tolist()
                for x in torch.cuda.get_rng_state_all()
            ]

    return state


def restore_rng(state, engine=None):
    """Restore Python, NumPy and PyTorch RNG states."""

    import numpy as np

    def as_tuple(value):
        if isinstance(value, list):
            return tuple(as_tuple(x) for x in value)
        return value

    random.setstate(as_tuple(state["python"]))

    n = state["numpy"]

    np.random.set_state((
        n[0],
        np.asarray(n[1], dtype=np.uint32),
        n[2],
        n[3],
        n[4],
    ))

    torch = getattr(engine, "torch", None)

    if state["torch_cpu"] is not None:

        if torch is None:
            raise CheckpointError(
                "PyTorch RNG restoration requires PyTorch"
            )

        torch.set_rng_state(
            torch.tensor(
                state["torch_cpu"],
                dtype=torch.uint8,
                device="cpu",
            )
        )

    if state["torch_cuda"] is not None:

        if torch is None or not torch.cuda.is_available():
            raise CheckpointError(
                "CUDA RNG restoration requires CUDA"
            )

        if len(state["torch_cuda"]) != torch.cuda.device_count():
            raise CheckpointError(
                "CUDA device count differs from checkpoint"
            )

        torch.cuda.set_rng_state_all([
            torch.tensor(x, dtype=torch.uint8, device="cpu")
            for x in state["torch_cuda"]
        ])


def write_completion_manifest(
    directory,
    configuration_hash,
    files,
    accepted,
    requested,
):
    """Commit a completion manifest only for a full library."""

    directory = Path(directory)

    if accepted != requested:
        raise ValueError(
            "Cannot mark an incomplete library as complete"
        )

    checksums = {}

    for name in files:

        path = directory / name

        if not path.is_file():
            raise FileNotFoundError(path)

        checksums[name] = file_sha256(path)

    manifest = {
        "schema_version": 1,
        "configuration_hash": configuration_hash,
        "status": "complete",
        "accepted": accepted,
        "requested": requested,
        "files": checksums,
    }

    atomic_write_json(
        directory / "completion_manifest.json",
        manifest,
    )


def validate_completion_manifest(
    directory,
    configuration_hash,
    requested,
    required_files,
):
    """Return True only for a complete, verified result."""

    directory = Path(directory)

    path = directory / "completion_manifest.json"

    if not path.is_file():
        return False

    try:
        manifest = json.loads(path.read_text())

        if manifest["schema_version"] != 1:
            return False

        if manifest["status"] != "complete":
            return False

        if manifest["configuration_hash"] != configuration_hash:
            return False

        if manifest["accepted"] != requested:
            return False

        if manifest["requested"] != requested:
            return False

        files = manifest["files"]

        if not set(required_files).issubset(files):
            return False

        for name, expected in files.items():

            candidate = (directory / name).resolve()

            if not candidate.is_relative_to(directory.resolve()):
                return False

            if not candidate.is_file():
                return False

            if file_sha256(candidate) != expected:
                return False

        return True

    except (OSError, ValueError, KeyError, TypeError):
        return False
