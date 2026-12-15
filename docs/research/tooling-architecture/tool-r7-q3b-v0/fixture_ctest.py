"""Source for the separately staged ctest fixture entry, never invoked offline.

Use the bound interpreter in isolated mode. Keep fixture.py under its
original basename so nested writer children select the helper entry.
"""
import os
from pathlib import Path
import runpy
import signal
import sys


if __name__ == "__main__":
    signal.alarm(9)
    helper = runpy.run_path(str(Path(__file__).with_name("fixture.py")))
    sys.exit(helper["ctest"](os.environ["FIXTURE_MODE"], sys.argv[1:]))
