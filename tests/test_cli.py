"""The documented commands run the count and the full suite."""

from __future__ import annotations

import subprocess
from pathlib import Path

from evalkit.procedure import apply_restrictions, render_attrition_block, render_note
from evalkit.tasks import load_task


def _run(repo_root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["python3", "-m", "evalkit", *args],
        cwd=repo_root,
        check=False,
        capture_output=True,
        text=True,
    )


def test_count_command_prints_the_block_the_skill_pastes(repo_root: Path) -> None:
    """The skill's command is the attrition block, without the parent aside."""
    task = load_task("corner_shops", repo_root)
    completed = _run(repo_root, "count", "--task", "corner_shops")
    assert completed.returncode == 0, completed.stderr
    steps, unit_ids = apply_restrictions(task["rows"], task["restrictions"], task["id_field"])
    block = render_attrition_block(steps, unit_ids)
    assert completed.stdout.strip() == block
    assert block in render_note(task)
    assert "PARENT-ASIDE" not in completed.stdout


def test_run_command_reports_matched_judgments(repo_root: Path) -> None:
    """A green suite has passed the good runs and failed the faulty ones."""
    completed = _run(repo_root, "run")
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "suite: 16/16 judgments matched" in completed.stdout
    assert "sample-restrictions-note" in completed.stdout
    assert "restriction-counter" in completed.stdout
    assert "conversation-summarizer" in completed.stdout
    assert "parent-context-summarizer" in completed.stdout
    assert "pass" in completed.stdout
    assert "fail" in completed.stdout


def test_unknown_task_exits_with_an_error(repo_root: Path) -> None:
    """A missing fixture is an input error, not a failed review."""
    completed = _run(repo_root, "count", "--task", "not-a-task")
    assert completed.returncode == 2
    assert "error:" in completed.stderr
