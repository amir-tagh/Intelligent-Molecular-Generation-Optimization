"""Command-line interface for recoverable pipeline stages."""

import argparse

from v8.core.stage_manager import StageManager


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--root", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--inputs", nargs="+", required=True)
    parser.add_argument("--outputs", nargs="+", required=True)
    parser.add_argument("--dependencies", nargs="*", default=[])
    parser.add_argument("command", nargs=argparse.REMAINDER)

    args = parser.parse_args()

    command = args.command

    if command and command[0] == "--":
        command = command[1:]

    if not command:
        parser.error("Missing stage command")

    manager = StageManager(args.root)

    manager.run(
        name=args.name,
        command=command,
        inputs=args.inputs,
        outputs=args.outputs,
        dependencies=args.dependencies,
    )


if __name__ == "__main__":
    main()
