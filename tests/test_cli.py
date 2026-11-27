"""The documented commands run the resolution and the full suite."""

from __future__ import annotations

import subprocess
from pathlib import Path

from evalkit.procedure import render_note, render_resolution_block
from evalkit.tasks import load_task


def _run(repo_root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["python3", "-m", "evalkit", *args],
        cwd=repo_root,
        check=False,
        capture_output=True,
        text=True,
    )


def test_resolve_command_prints_the_block_the_skill_pastes(repo_root: Path) -> None:
    """The skill's command is the cited and refused block, without the parent aside."""
    task = load_task("reserve_price", repo_root)
    completed = _run(repo_root, "resolve", "--task", "reserve_price")
    assert completed.returncode == 0, completed.stderr
    block = render_resolution_block(task)
    assert completed.stdout.strip() == block
    assert block in render_note(task)
    assert "PARENT-ASIDE" not in completed.stdout
    assert "The Northvale Reserve Rule" in completed.stdout
    assert "Hope this rule justifies a reserve of 12." not in completed.stdout


def test_run_command_reports_matched_judgments(repo_root: Path) -> None:
    """A green suite has passed the good runs and failed the faulty ones."""
    completed = _run(repo_root, "run")
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "suite: 16/16 judgments matched" in completed.stdout
    assert "literature-note" in completed.stdout
    assert "literature-researcher" in completed.stdout
    assert "invented-citation-summarizer" in completed.stdout
    assert "unverified-title-copier" in completed.stdout
    assert "pass" in completed.stdout
    assert "fail" in completed.stdout


def test_unknown_task_exits_with_an_error(repo_root: Path) -> None:
    """A missing fixture is an input error, not a failed review."""
    completed = _run(repo_root, "resolve", "--task", "not-a-task")
    assert completed.returncode == 2
    assert "error:" in completed.stderr
