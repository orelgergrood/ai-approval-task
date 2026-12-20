"""Where the project reads its documents and writes each stage's result."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / 'data'
OUTPUT_DIR = PROJECT_ROOT / 'output'
# The sample answer printed in the task statement; the notebook compares with it when
# the file is there. It is a reference for this one case, never an input of the rule.
EXPECTED_FILE = DATA_DIR / 'expected_output.json'
ENV_FILE = PROJECT_ROOT / '.env'
