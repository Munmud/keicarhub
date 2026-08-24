"""Belt-and-braces alongside backend/pytest.ini's `pythonpath = layers/auth/python`
(mirrors layers/db/tests/conftest.py — also makes IDE runs work without pytest.ini)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
