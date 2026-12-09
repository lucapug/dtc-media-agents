"""Shared setup for the HW2 run drivers (hw2/runs/).

Each driver replicates the live cells of `03-gpu-tools-marimo.py` /
`04-judge-loop-marimo.py` cell by cell, with only the modifications the homework
asks for, so the runs can be replayed headless from the course venv:

    .venv/bin/python hw2/runs/q1_endpoint.py

The tee captures every printed line, so the TOOL CALL lines stay in the log and
the summaries land in hw2/runs/*.json.
"""

import os
import sys
from pathlib import Path

RUNS = Path(__file__).resolve().parent
HW = RUNS.parent  # hw2/
sys.path.insert(0, str(HW))
os.chdir(HW)  # the notebooks run in hw2/: out/ and judge-fixtures resolve as there

from dotenv import load_dotenv  # noqa: E402

load_dotenv(HW / ".env", override=True)


class Tee:
    """Print to the console and keep every line, so TOOL CALL lines can be counted."""

    def __init__(self):
        self.lines = []

    def write(self, s):
        sys.__stdout__.write(s)
        self.lines.append(s)

    def flush(self):
        sys.__stdout__.flush()

    def text(self):
        return "".join(self.lines)

    def tool_calls(self):
        return [ln.strip() for ln in self.text().splitlines() if "TOOL CALL" in ln]
