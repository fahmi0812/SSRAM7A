"""Forward `python3 -m cli.muse7_ctl` to the wrapped Muse7 studio engine."""
import os
import runpy
import sys
from pathlib import Path

_STUDIO = Path(__file__).resolve().parent.parent / "engines" / "studio"


def _forward() -> None:
    os.chdir(_STUDIO)
    studio = str(_STUDIO)
    if studio in sys.path:
        sys.path.remove(studio)
    sys.path.insert(0, studio)
    for key in list(sys.modules):
        if key == "cli" or key.startswith("cli."):
            del sys.modules[key]
    runpy.run_module("cli.muse7_ctl", run_name="__main__")


if __name__ == "__main__":
    _forward()
