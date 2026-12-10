"""Model and software provenance for prediction checkpoints."""

import sys
import platform
from pathlib import Path
from importlib.metadata import distributions

from v8.core.checkpoint import (
    file_sha256,
    fingerprint,
)


def environment_fingerprint():

    packages = sorted(
        (
            dist.metadata.get("Name", "").lower(),
            dist.version,
        )
        for dist in distributions()
    )

    return {
        "python": sys.version,
        "executable": sys.executable,
        "system": platform.system(),
        "architecture": platform.machine(),
        "packages_hash": fingerprint(packages),
    }


def directory_fingerprint(directory):

    directory = Path(directory).resolve()

    if not directory.is_dir():
        raise FileNotFoundError(directory)

    files = {}

    for path in sorted(directory.rglob("*")):

        if not path.is_file():
            continue

        if "__pycache__" in path.parts:
            continue

        if path.suffix in {".pyc", ".pyo"}:
            continue

        relative = str(path.relative_to(directory))

        files[relative] = file_sha256(path)

    if not files:
        raise ValueError(
            f"No model resources found: {directory}"
        )

    return {
        "directory": str(directory),
        "file_count": len(files),
        "content_hash": fingerprint(files),
        "files": files,
    }


def source_fingerprint(*paths):

    return {
        str(Path(path).resolve()): file_sha256(path)
        for path in paths
    }


def device_fingerprint():

    import torch

    cuda = torch.cuda.is_available()

    return {
        "torch": str(torch.__version__),
        "cuda_available": cuda,
        "cuda_version": torch.version.cuda,
        "device": "cuda" if cuda else "cpu",
    }
