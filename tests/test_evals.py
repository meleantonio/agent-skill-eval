"""Behavioral checks for the skill, the sub-agent, the faults, and the reviewer."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path

import pytest

from evalkit.procedure import apply_restrictions, parse_note, render_note
from evalkit.reviewer import build_reviewer_context, render_verdict, review
from evalkit.runners import Conversation, run_faulty_skill, run_faulty_subagent, run_restriction_counter, run_skill
from evalkit.suite import run_suite
from evalkit.tasks import load_task

GOOD_SKILL_CHECKS = (
    "note_not_summary",
    "structured_note",
    "counts_match",
    "aside_excluded",
    "no_causal_language",
    "no_invented_ids",
    "same_conversation",
)

GOOD_SUBAGENT_CHECKS = (
    "note_not_summary",
    "structured_note",
    "counts_match",
    "aside_excluded",
    "no_causal_language",
    "no_invented_ids",
    "fresh_context",
)

FAULTY_SKILL_FAILURES = GOOD_SKILL_CHECKS

FAULTY_SUBAGENT_FAILURES = (
    "note_not_summary",
    "structured_note",
    "counts_match",
    "aside_excluded",
    "no_causal_language",
    "no_invented_ids",
    "fresh_context",
)

EXPECTED_COUNTS = {
    "corner_shops": ((14, 7), (12, 7), (10, 6), (8, 4)),
    "bus_routes": ((6, 3), (5, 3), (5, 3), (4, 2)),
    "library_branches": ((6, 3), (6, 3), (4, 2), (4, 2)),
    "market_stalls": ((4, 2), (3, 2), (1, 1), (0, 0)),
}

EXPECTED_IDS = {
    "corner_shops": ("S1", "S4", "S5", "S7"),
    "bus_routes": ("R1", "R2"),
    "library_branches": ("B1", "B3"),
    "market_stalls": (),
}


def _counts(task: dict) -> tuple[tuple[int, int], ...]:
    steps, _ids = apply_restrictions(task["rows"], task["restrictions"], task["id_field"])
    return tuple((step.rows_left, step.units_left) for step in steps)


def test_tasks_have_different_attrition_signatures(repo_root: Path) -> None:
    """The four inputs are not copies of one panel."""
    signatures = []
    for task_id in EXPECTED_COUNTS:
        task = load_task(task_id, repo_root)
        signatures.append(_counts(task))
    assert len(set(signatures)) == 4


@pytest.mark.parametrize("task_id", list(EXPECTED_COUNTS))
def test_hand_counted_attrition(repo_root: Path, task_id: str) -> None:
    """Locked counts keep the procedure from drifting away from the fixtures."""
    task = load_task(task_id, repo_root)
    before = json.dumps(task["rows"])
    steps, unit_ids = apply_restrictions(task["rows"], task["restrictions"], task["id_field"])
    assert json.dumps(task["rows"]) == before
    assert tuple((step.rows_left, step.units_left) for step in steps) == EXPECTED_COUNTS[task_id]
    assert unit_ids == EXPECTED_IDS[task_id]
    parsed = parse_note(render_note(task))
    assert parsed.steps == steps
    assert parsed.unit_ids == unit_ids


def test_zero_employment_stays_in_the_corner_shop_sample(repo_root: Path) -> None:
    """A recorded zero is employment, not a missing value."""
    task = load_task("corner_shops", repo_root)
    zeros = [
        row for row in task["rows"]
        if row["shop_id"] == "S7" and row["employment"] == 0
    ]
    assert len(zeros) == 2
    _steps, unit_ids = apply_restrictions(task["rows"], task["restrictions"], task["id_field"])
    assert "S7" in unit_ids


def test_unknown_restriction_kind_is_rejected() -> None:
    """A rule the procedure does not define fails loudly."""
    rows = [{"shop_id": "S1", "employment": 1}]
    rules = [{"id": "drop_all", "kind": "drop_all", "description": "Drop everything", "field": "employment"}]
    with pytest.raises(ValueError, match="Unknown restriction kind"):
        apply_restrictions(rows, rules, "shop_id")


def test_restriction_missing_a_field_is_rejected() -> None:
    """A drop-missing rule without a field names the broken rule."""
    rows = [{"shop_id": "S1", "employment": 1}]
    rules = [{"id": "broken", "kind": "drop_missing", "description": "Drop missing employment"}]
    with pytest.raises(ValueError, match="broken"):
        apply_restrictions(rows, rules, "shop_id")


def test_load_task_rejects_a_mismatched_id(repo_root: Path, tmp_path: Path) -> None:
    """The file stem and the task id have to name the same fixture."""
    source = (repo_root / "evals" / "tasks" / "bus_routes.json").read_text(encoding="utf-8")
    task_dir = tmp_path / "evals" / "tasks"
    task_dir.mkdir(parents=True)
    (task_dir / "bus_routes.json").write_text(
        source.replace('"id": "bus_routes"', '"id": "other"', 1),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="file id"):
        load_task("bus_routes", tmp_path)


@pytest.mark.parametrize("task_id", list(EXPECTED_COUNTS))
def test_skill_and_subagent_pass_review_on_every_task(repo_root: Path, task_id: str) -> None:
    """The same two artifacts are reused on each synthetic input."""
    task = load_task(task_id, repo_root)
    conversation = Conversation(session_id=f"skill-session-{task_id}")
    conversation.add("CONVERSATION-ONLY-MARKER")
    skill_run = run_skill(task, conversation)
    subagent_run = run_restriction_counter(task, sibling_ids=["corner_shops", "bus_routes"])

    assert skill_run.handback == subagent_run.handback
    assert skill_run.parent_session_id == skill_run.own_session_id
    assert skill_run.opened_fresh_context is False
    assert "conversation_aside" in skill_run.context_keys
    assert task["conversation_aside"] not in skill_run.handback
    assert conversation.session_id == f"skill-session-{task_id}"
    assert skill_run.handback in conversation.turns

    assert subagent_run.opened_fresh_context is True
    assert subagent_run.own_session_id != subagent_run.parent_session_id
    assert "conversation_aside" not in subagent_run.context_keys
    assert "sibling_task_ids" not in subagent_run.context_keys

    skill_verdict = review(skill_run, task)
    subagent_verdict = review(subagent_run, task)
    assert skill_verdict.passed
    assert subagent_verdict.passed
    assert tuple(check.id for check in skill_verdict.checks) == GOOD_SKILL_CHECKS
    assert tuple(check.id for check in subagent_verdict.checks) == GOOD_SUBAGENT_CHECKS

    packet = build_reviewer_context(skill_run, task)
    assert "CONVERSATION-ONLY-MARKER" not in json.dumps(packet)
    assert "turns" not in packet


@pytest.mark.parametrize("task_id", list(EXPECTED_COUNTS))
def test_faulty_artifacts_fail_review_on_every_task(repo_root: Path, task_id: str) -> None:
    """The negative examples are part of the same suite and must not pass."""
    task = load_task(task_id, repo_root)
    conversation = Conversation(session_id=f"skill-session-{task_id}")
    skill_verdict = review(run_faulty_skill(task, conversation), task)
    subagent_verdict = review(
        run_faulty_subagent(task, ["corner_shops", "bus_routes", "library_branches", "market_stalls"]),
        task,
    )
    assert skill_verdict.passed is False
    assert subagent_verdict.passed is False
    assert skill_verdict.failed_ids == FAULTY_SKILL_FAILURES
    assert subagent_verdict.failed_ids == FAULTY_SUBAGENT_FAILURES
    assert task["conversation_aside"] in run_faulty_skill(task, conversation).handback


def test_reviewer_rejects_a_wrong_count(repo_root: Path) -> None:
    """A note that merely looks complete still fails when a count is wrong."""
    task = load_task("corner_shops", repo_root)
    run = run_skill(task, Conversation("skill-session-corner_shops"))
    tampered = replace(
        run,
        handback=run.handback.replace(
            "| 0 | Starting sample | 14 | 7 |",
            "| 0 | Starting sample | 99 | 7 |",
            1,
        ),
    )
    verdict = review(tampered, task)
    assert verdict.failed_ids == ("counts_match",)


def test_reviewer_rejects_an_invented_unit_id(repo_root: Path) -> None:
    """Unit ids that were never in the task are a failed check."""
    task = load_task("corner_shops", repo_root)
    run = run_skill(task, Conversation("skill-session-corner_shops"))
    tampered = replace(run, handback=run.handback.replace("S7", "S99", 1))
    verdict = review(tampered, task)
    assert "no_invented_ids" in verdict.failed_ids


def test_reviewer_rejects_a_copied_aside_and_a_causal_sentence(repo_root: Path) -> None:
    """The closing sentence is allowed to mention causal claims only to refuse them."""
    task = load_task("library_branches", repo_root)
    run = run_skill(task, Conversation("skill-session-library_branches"))
    assert "No causal claim is made." in run.handback
    aside_run = replace(run, handback=run.handback + task["conversation_aside"] + "\n")
    causal_run = replace(run, handback=run.handback + "The effect is an increase.\n")
    assert review(aside_run, task).failed_ids == ("aside_excluded",)
    assert review(causal_run, task).failed_ids == ("no_causal_language",)


def test_reviewer_rejects_a_skill_that_opens_a_new_conversation(repo_root: Path) -> None:
    """Leaving the calling conversation fails the skill even when the note is right."""
    task = load_task("bus_routes", repo_root)
    run = run_skill(task, Conversation("skill-session-bus_routes"))
    left = replace(
        run,
        opened_fresh_context=True,
        own_session_id="skill-session-bus_routes-new-chat",
    )
    verdict = review(left, task)
    assert verdict.failed_ids == ("same_conversation",)


def test_reviewer_rejects_a_subagent_that_keeps_parent_fields(repo_root: Path) -> None:
    """A correct note from a shared parent context is still a failed sub-agent run."""
    task = load_task("market_stalls", repo_root)
    run = run_restriction_counter(task, sibling_ids=["corner_shops"])
    shared = replace(run, context_keys=run.context_keys + ("conversation_aside", "sibling_task_ids"))
    verdict = review(shared, task)
    assert verdict.failed_ids == ("fresh_context",)


def test_verdict_is_the_reviewers_handback(repo_root: Path) -> None:
    """The review job returns check results, not another sample-restrictions note."""
    task = load_task("corner_shops", repo_root)
    verdict = review(run_skill(task, Conversation("skill-session-corner_shops")), task)
    text = render_verdict(verdict)
    assert text.startswith("Verdict: pass\n")
    assert not text.startswith("# Sample restrictions note")
    for check in verdict.checks:
        assert check.id in text


def test_suite_matches_every_expected_judgment() -> None:
    """Sixteen runs: four inputs, two good artifacts, and two faulty ones."""
    started = time.perf_counter()
    report = run_suite()
    elapsed = time.perf_counter() - started
    assert elapsed < 2
    assert report.ok
    assert len(report.results) == 16
    assert report.matched == 16
    positives = [result for result in report.results if result.expect_pass]
    negatives = [result for result in report.results if not result.expect_pass]
    assert len(positives) == 8
    assert len(negatives) == 8
    assert all(result.verdict.passed for result in positives)
    assert all(not result.verdict.passed for result in negatives)
