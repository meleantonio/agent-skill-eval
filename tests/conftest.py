"""Shared paths for the evaluation tests."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def repo_root() -> Path:
    """Return the repository root that holds ``evalkit`` and ``evals``."""
    return Path(__file__).resolve().parents[1]
