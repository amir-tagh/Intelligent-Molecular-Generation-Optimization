"""Atomic, integrity-checked JSON checkpoints for IMGO V8."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from datetime import datetime, timezone


SCHEMA_VERSION = 1


class CheckpointError(RuntimeError):
    pass


def canonical_json(data):
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def fingerprint(data):
    return hashlib.sha256(
        canonical_json(data).encode("utf-8")
    ).hexdigest()


def file_sha256(path):
    digest = hashlib.sha256()

    with Path(path).open("rb") as handle:
        for block in iter(
            lambda: handle.read(1024 * 1024), b""
        ):
            digest.update(block)

    return digest.hexdigest()


def atomic_write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(
                data,
                handle,
                indent=2,
                allow_nan=False,
            )
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temporary, path)

        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)

    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class Checkpoint:

    def __init__(self, path, configuration):
        self.path = Path(path)
        self.configuration_hash = fingerprint(configuration)

    def exists(self):
        return self.path.is_file()

    def save(self, state):

        payload = {
            "schema_version": SCHEMA_VERSION,
            "configuration_hash": self.configuration_hash,
            "updated_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "state": state,
        }

        envelope = {
            "payload": payload,
            "checksum": fingerprint(payload),
        }

        atomic_write_json(self.path, envelope)

    def load(self):

        if not self.exists():
            raise FileNotFoundError(self.path)

        try:
            envelope = json.loads(
                self.path.read_text(encoding="utf-8")
            )

            payload = envelope["payload"]

            if envelope["checksum"] != fingerprint(payload):
                raise CheckpointError(
                    "Checkpoint checksum mismatch"
                )

            if payload["schema_version"] != SCHEMA_VERSION:
                raise CheckpointError(
                    "Incompatible checkpoint schema"
                )

            if (
                payload["configuration_hash"]
                != self.configuration_hash
            ):
                raise CheckpointError(
                    "Checkpoint configuration mismatch"
                )

            return payload["state"]

        except CheckpointError:
            raise

        except Exception as exc:
            raise CheckpointError(
                f"Invalid checkpoint: {self.path}: {exc}"
            ) from exc
