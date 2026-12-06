# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Launch the standalone worker relative to its extracted distribution."""

import sys
from pathlib import Path


def launch() -> int:
    """Disable bytecode writes before importing the private application package."""
    sys.dont_write_bytecode = True
    from commentary_lab.worker import main

    return main(Path(__file__).resolve().parent)


if __name__ == "__main__":
    raise SystemExit(launch())
