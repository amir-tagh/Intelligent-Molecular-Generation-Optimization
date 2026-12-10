"""Shared execution and recovery infrastructure for V8."""

import json
import subprocess
import time
from pathlib import Path
from datetime import datetime, timezone

from v8.core.checkpoint import (
    atomic_write_json,
    fingerprint,
    file_sha256,
)
from v8.core.reliability import output_lock


def utc_now():
    return datetime.now(timezone.utc).isoformat()


class StageError(RuntimeError):
    pass


class StageManager:

    def __init__(self, root):

        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def run(
        self,
        name,
        command,
        inputs,
        outputs,
        dependencies=(),
        configuration=None,
        validator=None,
    ):

        if not name or Path(name).name != name or name in (".", ".."):
            raise ValueError("Invalid stage name")

        directory = self.root / name
        directory.mkdir(parents=True, exist_ok=True)

        with output_lock(directory):

            return self._execute(
                directory,
                name,
                command,
                inputs,
                outputs,
                dependencies,
                configuration,
                validator,
            )

    def _execute(
        self,
        directory,
        name,
        command,
        inputs,
        outputs,
        dependencies,
        configuration,
        validator,
    ):

        state_path = directory / "stage_state.json"
        log_path = directory / "execution.log"

        command = [str(x) for x in command]
        outputs = [Path(p).resolve() for p in outputs]

        if not outputs or len(set(outputs)) != len(outputs):
            raise StageError("Invalid stage outputs")

        tracked = [
            Path(p).resolve()
            for p in list(inputs) + list(dependencies)
        ]

        if set(tracked).intersection(outputs):
            raise StageError(
                "Stage inputs and outputs must be distinct"
            )

        def dependency_hashes():
            return {
                str(path): file_sha256(path)
                for path in tracked
            }

        initial_hashes = dependency_hashes()

        signature = fingerprint({
            "command": command,
            "configuration": configuration or {},
            "dependencies": initial_hashes,
            "outputs": [str(p) for p in outputs],
            "manager": file_sha256(Path(__file__)),
        })

        previous = {}

        if state_path.is_file():

            try:
                previous = json.loads(
                    state_path.read_text()
                )
            except (OSError, ValueError):
                previous = {}

        if (
            previous.get("status") == "COMPLETE"
            and previous.get("signature") == signature
        ):

            expected = previous.get("outputs", {})

            valid = (
                set(expected) == {
                    str(p) for p in outputs
                }
                and all(
                    p.is_file()
                    and file_sha256(p) == expected[str(p)]
                    for p in outputs
                )
            )

            if valid:

                if validator is not None:
                    validator()

                print(f"REUSED STAGE: {name}", flush=True)

                return previous

        state = {
            "schema_version": 1,
            "stage": name,
            "status": "RUNNING",
            "signature": signature,
            "started_at": utc_now(),
            "command": command,
            "dependencies": initial_hashes,
            "configuration": configuration or {},
            "outputs": {},
        }

        atomic_write_json(state_path, state)

        start = time.monotonic()

        print(f"RUNNING STAGE: {name}", flush=True)

        try:

            # Prevent stale outputs from satisfying validation.
            for path in outputs:
                path.unlink(missing_ok=True)

            with log_path.open("a") as log:

                log.write(
                    f"\n===== {utc_now()} =====\n"
                )
                log.flush()

                subprocess.run(
                    command,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=True,
                )

            state["status"] = "VALIDATING"

            atomic_write_json(state_path, state)

            for path in outputs:

                if not path.is_file():
                    raise StageError(
                        f"Missing output: {path}"
                    )

                if path.stat().st_size == 0:
                    raise StageError(
                        f"Empty output: {path}"
                    )

            if validator is not None:
                validator()

            if dependency_hashes() != initial_hashes:
                raise StageError(
                    "Dependencies changed during execution"
                )

            state["outputs"] = {
                str(path): file_sha256(path)
                for path in outputs
            }

            state["status"] = "COMPLETE"

        except BaseException as exc:

            state["status"] = (
                "INTERRUPTED"
                if isinstance(exc, KeyboardInterrupt)
                else "FAILED"
            )

            state["error"] = str(exc)
            state["error_type"] = type(exc).__name__

            raise

        finally:

            state["finished_at"] = utc_now()

            state["elapsed_seconds"] = round(
                time.monotonic() - start, 3
            )

            atomic_write_json(state_path, state)

        print(
            f"COMPLETE STAGE: {name} "
            f"({state['elapsed_seconds']:.2f}s)",
            flush=True,
        )

        return state
