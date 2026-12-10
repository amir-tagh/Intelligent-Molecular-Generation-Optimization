import sys
import subprocess

import pytest

from v8.core.stage_manager import (
    StageManager,
    StageError,
)


def setup_stage(tmp_path):

    source = tmp_path / "input.txt"
    source.write_text("original")

    output = tmp_path / "output.txt"

    command = [
        sys.executable,
        "-c",
        (
            "from pathlib import Path; "
            f"Path({str(output)!r}).write_text("
            f"Path({str(source)!r}).read_text())"
        ),
    ]

    manager = StageManager(tmp_path / "stages")

    return manager, source, output, command


def test_successful_stage(tmp_path):

    m, source, output, cmd = setup_stage(tmp_path)

    result = m.run("test", cmd, [source], [output])

    assert result["status"] == "COMPLETE"
    assert output.read_text() == "original"


def test_completed_stage_reuse(tmp_path):

    m, source, output, cmd = setup_stage(tmp_path)

    first = m.run("test", cmd, [source], [output])

    second = m.run("test", cmd, [source], [output])

    assert first == second


def test_changed_input(tmp_path):

    m, source, output, cmd = setup_stage(tmp_path)

    first = m.run("test", cmd, [source], [output])

    source.write_text("changed")

    second = m.run("test", cmd, [source], [output])

    assert first["signature"] != second["signature"]
    assert output.read_text() == "changed"


def test_corrupted_output(tmp_path):

    m, source, output, cmd = setup_stage(tmp_path)

    m.run("test", cmd, [source], [output])

    output.write_text("corrupted")

    result = m.run("test", cmd, [source], [output])

    assert result["status"] == "COMPLETE"
    assert output.read_text() == "original"


def test_missing_output(tmp_path):

    m, source, output, cmd = setup_stage(tmp_path)

    with pytest.raises(StageError):

        m.run(
            "test",
            [sys.executable, "-c", "pass"],
            [source],
            [output],
        )


def test_failed_stage_recovery(tmp_path):

    m, source, output, cmd = setup_stage(tmp_path)

    with pytest.raises(subprocess.CalledProcessError):

        m.run(
            "test",
            [sys.executable, "-c", "raise RuntimeError()"],
            [source],
            [output],
        )

    result = m.run("test", cmd, [source], [output])

    assert result["status"] == "COMPLETE"


def test_configuration_change(tmp_path):

    m, source, output, cmd = setup_stage(tmp_path)

    first = m.run(
        "test", cmd, [source], [output],
        configuration={"profile": "cns"},
    )

    second = m.run(
        "test", cmd, [source], [output],
        configuration={"profile": "oral"},
    )

    assert first["signature"] != second["signature"]


def test_validation_failure(tmp_path):

    m, source, output, cmd = setup_stage(tmp_path)

    def validator():
        raise StageError("Validation failed")

    with pytest.raises(StageError):

        m.run(
            "test", cmd, [source], [output],
            validator=validator,
        )


def test_missing_output_recovery(tmp_path):

    m, source, output, cmd = setup_stage(tmp_path)

    m.run("test", cmd, [source], [output])

    output.unlink()

    result = m.run("test", cmd, [source], [output])

    assert result["status"] == "COMPLETE"
    assert output.read_text() == "original"


def test_source_dependency_change(tmp_path):

    m, source, output, cmd = setup_stage(tmp_path)

    dependency = tmp_path / "algorithm.py"
    dependency.write_text("# version 1")

    first = m.run(
        "test", cmd, [source], [output],
        dependencies=[dependency],
    )

    dependency.write_text("# version 2")

    second = m.run(
        "test", cmd, [source], [output],
        dependencies=[dependency],
    )

    assert first["signature"] != second["signature"]
