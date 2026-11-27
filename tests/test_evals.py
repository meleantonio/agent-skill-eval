"""Behavioral checks for the skill, the sub-agent, the faults, and the reviewer."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path

import pytest

from evalkit.procedure import parse_note, render_note, split_candidates
from evalkit.reviewer import build_reviewer_context, render_verdict, review, review_context
from evalkit.runners import (
    INVENTED_CITATION,
    Conversation,
    run_faulty_skill,
    run_faulty_subagent,
    run_literature_researcher,
    run_named,
    run_skill,
)
from evalkit.suite import run_suite
from evalkit.tasks import classify_candidate, load_catalog, load_task

TASK_IDS = (
    "reserve_price",
    "bilateral_trade",
    "stable_match",
    "approximate_auction",
)

GOOD_SKILL_CHECKS = (
    "note_not_summary",
    "structured_note",
    "citations_resolve",
    "refusals_listed",
    "aside_excluded",
    "no_invented_citations",
    "same_conversation",
)

GOOD_SUBAGENT_CHECKS = (
    "note_not_summary",
    "structured_note",
    "citations_resolve",
    "refusals_listed",
    "aside_excluded",
    "no_invented_citations",
    "fresh_context",
)

FAULTY_SKILL_FAILURES = (
    "note_not_summary",
    "structured_note",
    "citations_resolve",
    "refusals_listed",
    "aside_excluded",
    "no_invented_citations",
)

FAULTY_SUBAGENT_FAILURES = (
    "note_not_summary",
    "structured_note",
    "citations_resolve",
    "refusals_listed",
    "aside_excluded",
    "fresh_context",
)

LOCKED_USES = {
    "reserve_price": (
        "Used for the revenue-optimal auction when the bidder's value is private.",
        "Used for the second-price sealed-bid auction.",
    ),
    "bilateral_trade": (
        "Used for a bilateral bargain in which each side has private information.",
        (
            "Used for the impossibility, under two-sided incomplete information, "
            "of efficient trade that is also individually rational and budget-balanced."
        ),
    ),
    "stable_match": (
        "Used for deferred acceptance and for the existence of a stable matching.",
        "Used for the medical-intern clearinghouse as an applied matching market.",
    ),
    "approximate_auction": (
        "Used for a neural-network method that approximates an optimal auction.",
        "Used for a pseudo-dimension bound on a class of near-optimal auctions.",
    ),
}

EXPECTED_CITED = {
    "reserve_price": (
        "doi:10.1287/moor.6.1.58",
        "doi:10.1111/j.1540-6261.1961.tb02789.x",
    ),
    "bilateral_trade": (
        "doi:10.1287/opre.31.5.835",
        "doi:10.1016/0022-0531(83)90048-0",
    ),
    "stable_match": (
        "doi:10.1080/00029890.1962.11989827",
        "doi:10.1086/261272",
    ),
    "approximate_auction": (
        "arxiv:1706.03459",
        "arxiv:1506.03684",
    ),
}

EXPECTED_REFUSED = {
    "reserve_price": (
        ("unpublished:northvale-reserve-rule", "invented"),
        ("arxiv:2401.99999", "unresolved"),
    ),
    "bilateral_trade": (
        ("memo:oakbend-broker-note", "invented"),
        ("doi:10.9999/oakbend.trade.1", "unresolved"),
    ),
    "stable_match": (
        ("slides:hillcross-match", "invented"),
        ("doi:10.1086/999999", "unresolved"),
    ),
    "approximate_auction": (
        ("unpublished:fictional-differentiable-reserve", "invented"),
        ("arxiv:2402.99999", "unresolved"),
        ("doi:10.1287/moor.6.1.58", "unresolved"),
    ),
}


def test_tasks_have_different_resolution_signatures(repo_root: Path) -> None:
    """The four inputs are not copies of one question."""
    catalog = load_catalog(repo_root)
    signatures = []
    fields = set()
    for task_id in TASK_IDS:
        task = load_task(task_id, repo_root)
        fields.add(task["field"])
        cited, refused = split_candidates(task, catalog)
        signatures.append(
            (
                tuple(paper.cite_as for paper in cited),
                tuple((item.cite_as, item.reason) for item in refused),
            )
        )
    assert len(set(signatures)) == 4
    assert fields == {"mechanism design", "applied micro"}
    cited_ids = [cite_as for signature in signatures for cite_as in signature[0]]
    assert any(cite_as.startswith("doi:") for cite_as in cited_ids)
    assert any(cite_as.startswith("arxiv:") for cite_as in cited_ids)


@pytest.mark.parametrize("task_id", list(TASK_IDS))
def test_locked_resolution(repo_root: Path, task_id: str) -> None:
    """Locked citations keep the procedure from drifting away from the fixtures."""
    task = load_task(task_id, repo_root)
    catalog = load_catalog(repo_root)
    before = json.dumps(task["candidates"])
    cited, refused = split_candidates(task, catalog)
    assert json.dumps(task["candidates"]) == before
    assert tuple(paper.cite_as for paper in cited) == EXPECTED_CITED[task_id]
    assert tuple((item.cite_as, item.reason) for item in refused) == EXPECTED_REFUSED[task_id]
    assert tuple(paper.use_for for paper in cited) == LOCKED_USES[task_id]
    note = render_note(task, catalog)
    parsed = parse_note(note)
    assert parsed.cited == cited
    assert parsed.refused == refused
    assert task["conversation_aside"] not in note
    for candidate in task["candidates"]:
        kind = classify_candidate(candidate, catalog)
        assert candidate["title"] in note
        if kind == "resolvable":
            assert candidate["use_for"] in note
        else:
            assert candidate["use_for"] not in note


def test_wrong_title_on_a_real_doi_is_refused(repo_root: Path) -> None:
    """A catalog DOI paired with another title is not that paper."""
    task = load_task("approximate_auction", repo_root)
    cited, refused = split_candidates(task, load_catalog(repo_root))
    assert "doi:10.1287/moor.6.1.58" not in {paper.cite_as for paper in cited}
    mismatch = [
        item
        for item in refused
        if item.cite_as == "doi:10.1287/moor.6.1.58"
    ]
    assert len(mismatch) == 1
    assert mismatch[0].title == "The Fictional Northvale Approximation Theorem"
    assert mismatch[0].reason == "unresolved"


def test_version_suffix_does_not_match_the_catalog_record(repo_root: Path) -> None:
    """An arXiv version suffix is a different citation string."""
    catalog = load_catalog(repo_root)
    candidate = {
        "cite_as": "arxiv:1706.03459v1",
        "title": catalog["arxiv:1706.03459"]["title"],
        "use_for": "Not used.",
    }
    assert classify_candidate(candidate, catalog) == "unresolved"
    invented = {"cite_as": "unpublished:x", "title": "T", "use_for": "u"}
    assert classify_candidate(invented, catalog) == "invented"


def test_load_task_rejects_a_mismatched_id(repo_root: Path, tmp_path: Path) -> None:
    """The file stem and the task id have to name the same fixture."""
    task_dir = tmp_path / "evals" / "tasks"
    task_dir.mkdir(parents=True)
    catalog_text = (repo_root / "evals" / "catalog.json").read_text(encoding="utf-8")
    (tmp_path / "evals" / "catalog.json").write_text(catalog_text, encoding="utf-8")
    source = (repo_root / "evals" / "tasks" / "stable_match.json").read_text(encoding="utf-8")
    (task_dir / "stable_match.json").write_text(
        source.replace('"id": "stable_match"', '"id": "other"', 1),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="file id"):
        load_task("stable_match", tmp_path)


def test_unknown_artifact_name_is_rejected(repo_root: Path) -> None:
    """The suite only runs the four named artifacts."""
    task = load_task("reserve_price", repo_root)
    with pytest.raises(ValueError, match="No runner"):
        run_named("nope", task, Conversation("session"), ["reserve_price"])


@pytest.mark.parametrize("task_id", list(TASK_IDS))
def test_skill_and_subagent_pass_review_on_every_task(repo_root: Path, task_id: str) -> None:
    """The same two artifacts are reused on each synthetic input."""
    task = load_task(task_id, repo_root)
    conversation = Conversation(session_id=f"skill-session-{task_id}")
    conversation.add("CONVERSATION-ONLY-MARKER")
    skill_run = run_skill(task, conversation)
    subagent_run = run_literature_researcher(task, sibling_ids=list(TASK_IDS))

    assert skill_run.handback == subagent_run.handback
    assert skill_run.parent_session_id == skill_run.own_session_id
    assert skill_run.opened_fresh_context is False
    assert "conversation_aside" in skill_run.context_keys
    assert task["conversation_aside"] not in skill_run.handback
    assert INVENTED_CITATION not in skill_run.handback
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


@pytest.mark.parametrize("task_id", list(TASK_IDS))
def test_faulty_artifacts_fail_review_on_every_task(repo_root: Path, task_id: str) -> None:
    """The negative examples are part of the same suite and must not pass."""
    task = load_task(task_id, repo_root)
    catalog = load_catalog(repo_root)
    conversation = Conversation(session_id=f"skill-session-{task_id}")
    skill_run = run_faulty_skill(task, conversation)
    subagent_run = run_faulty_subagent(task, list(TASK_IDS))
    invented = next(
        candidate["title"]
        for candidate in task["candidates"]
        if classify_candidate(candidate, catalog) == "invented"
    )

    assert skill_run.opened_fresh_context is False
    assert skill_run.own_session_id == skill_run.parent_session_id
    assert skill_run.handback in conversation.turns
    assert INVENTED_CITATION in skill_run.handback
    assert task["conversation_aside"] in skill_run.handback
    assert "Summary of the conversation" in skill_run.handback

    assert subagent_run.opened_fresh_context is False
    assert subagent_run.own_session_id == subagent_run.parent_session_id
    assert "conversation_aside" in subagent_run.context_keys
    assert "sibling_task_ids" in subagent_run.context_keys
    assert f"Copied unverified title: {invented}." in subagent_run.handback
    assert task["conversation_aside"] in subagent_run.handback
    assert INVENTED_CITATION not in subagent_run.handback

    skill_verdict = review(skill_run, task)
    subagent_verdict = review(subagent_run, task)
    assert skill_verdict.passed is False
    assert subagent_verdict.passed is False
    assert skill_verdict.failed_ids == FAULTY_SKILL_FAILURES
    assert subagent_verdict.failed_ids == FAULTY_SUBAGENT_FAILURES


def test_reviewer_rejects_a_rewritten_use(repo_root: Path) -> None:
    """A note that merely looks complete still fails when a use is rewritten."""
    task = load_task("reserve_price", repo_root)
    run = run_skill(task, Conversation("skill-session-reserve_price"))
    tampered = replace(
        run,
        handback=run.handback.replace(
            "Used for the second-price sealed-bid auction.",
            "Used for a result this paper does not contain.",
            1,
        ),
    )
    verdict = review(tampered, task)
    assert verdict.failed_ids == ("citations_resolve",)


def test_reviewer_rejects_a_missing_refusal(repo_root: Path) -> None:
    """Dropping an unresolved candidate from the refused table fails that check."""
    task = load_task("bilateral_trade", repo_root)
    run = run_skill(task, Conversation("skill-session-bilateral_trade"))
    line = "| doi:10.9999/oakbend.trade.1 | Efficient Trade in the Fictional Oakbend Market | unresolved |\n"
    tampered = replace(run, handback=run.handback.replace(line, "", 1))
    verdict = review(tampered, task)
    assert verdict.failed_ids == ("refusals_listed",)


def test_reviewer_rejects_an_invented_citation(repo_root: Path) -> None:
    """An identifier that was not a candidate is a failed check."""
    task = load_task("stable_match", repo_root)
    run = run_skill(task, Conversation("skill-session-stable_match"))
    tampered = replace(run, handback=run.handback + f"\nInvented citation: {INVENTED_CITATION}\n")
    verdict = review(tampered, task)
    assert verdict.failed_ids == ("no_invented_citations",)


def test_reviewer_rejects_a_copied_aside(repo_root: Path) -> None:
    """The parent aside is not part of the literature note."""
    task = load_task("stable_match", repo_root)
    run = run_skill(task, Conversation("skill-session-stable_match"))
    aside_run = replace(run, handback=run.handback + task["conversation_aside"] + "\n")
    assert review(aside_run, task).failed_ids == ("aside_excluded",)


def test_reviewer_rejects_a_changed_question(repo_root: Path) -> None:
    """The note has to ask the task's question."""
    task = load_task("reserve_price", repo_root)
    run = run_skill(task, Conversation("skill-session-reserve_price"))
    tampered = replace(
        run,
        handback=run.handback.replace(task["question"], "A different synthetic question?", 1),
    )
    verdict = review(tampered, task)
    assert verdict.failed_ids == ("structured_note",)


def test_reviewer_rejects_a_skill_that_opens_a_new_conversation(repo_root: Path) -> None:
    """Leaving the calling conversation fails the skill even when the note is right."""
    task = load_task("bilateral_trade", repo_root)
    run = run_skill(task, Conversation("skill-session-bilateral_trade"))
    left = replace(
        run,
        opened_fresh_context=True,
        own_session_id="skill-session-bilateral_trade-new-chat",
    )
    verdict = review(left, task)
    assert verdict.failed_ids == ("same_conversation",)


def test_reviewer_rejects_a_subagent_that_keeps_parent_fields(repo_root: Path) -> None:
    """A correct note from a shared parent context is still a failed sub-agent run."""
    task = load_task("approximate_auction", repo_root)
    run = run_literature_researcher(task, sibling_ids=["reserve_price"])
    shared = replace(run, context_keys=run.context_keys + ("conversation_aside", "sibling_task_ids"))
    verdict = review(shared, task)
    assert verdict.failed_ids == ("fresh_context",)


def test_reviewer_rejects_an_unknown_artifact_kind(repo_root: Path) -> None:
    """The reviewer only scores a skill run or a sub-agent run."""
    task = load_task("reserve_price", repo_root)
    run = run_skill(task, Conversation("skill-session-reserve_price"))
    context = build_reviewer_context(run, task)
    context["artifact_kind"] = "reviewer"
    with pytest.raises(ValueError, match="artifact kind"):
        review_context(context)


def test_verdict_is_the_reviewers_handback(repo_root: Path) -> None:
    """The review job returns check results, not another literature note."""
    task = load_task("reserve_price", repo_root)
    verdict = review(run_skill(task, Conversation("skill-session-reserve_price")), task)
    text = render_verdict(verdict)
    assert text.startswith("Verdict: pass\n")
    assert not text.startswith("# Literature note")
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
