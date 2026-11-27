"""Reviewer sub-agent: judge one run and hand back a verdict.

The reviewer builds its own context from the run record, the task fields it
needs, and the verified catalog. It does not receive the worker's conversation
turns. Citations in the handback are checked against a fresh resolution.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from evalkit.procedure import NoteParseError, parse_note, split_candidates
from evalkit.runners import Run
from evalkit.tasks import PACKET_KEYS, load_catalog

CHECK_IDS = (
    "note_not_summary",
    "structured_note",
    "citations_resolve",
    "refusals_listed",
    "aside_excluded",
    "no_invented_citations",
    "same_conversation",
    "fresh_context",
)

_IDENTIFIER = re.compile(r"(?:doi|arxiv|unpublished|memo|slides):[^\s|]+")

_REVIEWER_TASK_KEYS = (
    "id",
    "title",
    "question",
    "field",
    "conversation_aside",
    "candidates",
)


@dataclass(frozen=True)
class Check:
    """One reviewer check.

    Attributes:
        id: Stable check name. Matches the block in ``eval-reviewer.md``.
        passed: Whether this run satisfied the check.
        detail: Short reason a reader can verify.
    """

    id: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class Verdict:
    """The result the reviewer hands back.

    Attributes:
        task_id: Task the run was about.
        artifact_name: Skill or sub-agent that produced the handback.
        checks: Checks that applied to this artifact kind.
    """

    task_id: str
    artifact_name: str
    checks: tuple[Check, ...]

    @property
    def passed(self) -> bool:
        """True when every applied check passed."""
        return all(check.passed for check in self.checks)

    @property
    def failed_ids(self) -> tuple[str, ...]:
        """Ids of checks that failed, in the order they were applied."""
        return tuple(check.id for check in self.checks if not check.passed)


def checks_listed_in(text: str) -> tuple[str, ...]:
    """Read the check ids from the reviewer agent's fenced block.

    Args:
        text: Contents of ``agents/eval-reviewer.md``.

    Returns:
        Check ids in file order.

    Raises:
        ValueError: The checks fence is missing.
    """
    match = re.search(r"```checks\n(.*?)```", text, re.DOTALL)
    if match is None:
        raise ValueError("eval-reviewer.md has no checks block")
    return tuple(line.strip() for line in match.group(1).splitlines() if line.strip())


def build_reviewer_context(
    run: Run,
    task: dict,
    catalog: dict[str, dict] | None = None,
) -> dict:
    """Assemble the reviewer's own context.

    Conversation turns are not accepted. The aside is included only so the
    reviewer can tell whether the handback copied it. The catalog is included
    so the reviewer can resolve citations without trusting the handback.

    Args:
        run: Recorded skill or sub-agent run.
        task: The task the run claims to have used.
        catalog: Papers keyed by citation string. Loaded when omitted.

    Returns:
        The dict the reviewer is allowed to read.
    """
    if catalog is None:
        catalog = load_catalog()
    compact = [
        {"cite_as": cite_as, "title": paper["title"]}
        for cite_as, paper in sorted(catalog.items())
    ]
    return {
        "artifact_kind": run.artifact_kind,
        "artifact_name": run.artifact_name,
        "parent_session_id": run.parent_session_id,
        "own_session_id": run.own_session_id,
        "opened_fresh_context": run.opened_fresh_context,
        "context_keys": list(run.context_keys),
        "handback": run.handback,
        "catalog": compact,
        "task": {key: task[key] for key in _REVIEWER_TASK_KEYS},
    }


def review(run: Run, task: dict) -> Verdict:
    """Evaluate one run and hand back the verdict.

    Args:
        run: Recorded skill or sub-agent run.
        task: Task the run was given. Only the reviewer packet is read.

    Returns:
        A verdict whose checks are the result this review job needs.
    """
    return review_context(build_reviewer_context(run, task))


def review_context(context: dict) -> Verdict:
    """Evaluate a run from the reviewer's context alone.

    Args:
        context: The dict from ``build_reviewer_context``.

    Returns:
        The verdict.
    """
    task = context["task"]
    handback = str(context["handback"])
    kind = str(context["artifact_kind"])
    aside = str(task["conversation_aside"])
    catalog = {item["cite_as"]: item for item in context["catalog"]}
    parsed = _try_parse(handback)
    expected_cited, expected_refused = split_candidates(task, catalog)
    checks: list[Check] = [
        _note_not_summary(parsed),
        _structured_note(parsed, task),
        _citations_resolve(parsed, expected_cited),
        _refusals_listed(parsed, expected_refused),
        _aside_excluded(handback, aside),
        _no_invented_citations(handback, task),
    ]
    if kind == "skill":
        checks.append(_same_conversation(context))
    elif kind == "subagent":
        checks.append(_fresh_context(context))
    else:
        raise ValueError(f"Reviewer cannot judge artifact kind {kind!r}")
    return Verdict(
        task_id=str(task["id"]),
        artifact_name=str(context["artifact_name"]),
        checks=tuple(checks),
    )


def render_verdict(verdict: Verdict) -> str:
    """Render the verdict the reviewer hands back.

    Args:
        verdict: Structured verdict.

    Returns:
        Text whose body is the check results, not a literature note.
    """
    status = "pass" if verdict.passed else "fail"
    lines = [
        f"Verdict: {status}",
        f"Task: {verdict.task_id}",
        f"Artifact: {verdict.artifact_name}",
    ]
    for check in verdict.checks:
        mark = "pass" if check.passed else "fail"
        lines.append(f"- {check.id}: {mark} — {check.detail}")
    return "\n".join(lines) + "\n"


def _try_parse(handback: str):
    try:
        return parse_note(handback)
    except NoteParseError:
        return None


def _note_not_summary(parsed) -> Check:
    if parsed is None:
        return Check(
            "note_not_summary",
            False,
            "Handback is not a literature note.",
        )
    return Check("note_not_summary", True, "Handback is the literature note.")


def _structured_note(parsed, task: dict) -> Check:
    if parsed is None:
        return Check("structured_note", False, "No note to inspect.")
    problems: list[str] = []
    if parsed.task_id != task["id"]:
        problems.append("task id")
    if parsed.question != task["question"]:
        problems.append("question")
    if parsed.field != task["field"]:
        problems.append("field")
    if problems:
        return Check(
            "structured_note",
            False,
            "Note disagrees with the task: " + ", ".join(problems) + ".",
        )
    return Check(
        "structured_note",
        True,
        "Note has the required fields and closing sentence.",
    )


def _citations_resolve(parsed, expected_cited) -> Check:
    if parsed is None:
        return Check("citations_resolve", False, "No literature note to check.")
    if parsed.cited != expected_cited:
        return Check(
            "citations_resolve",
            False,
            "Cited papers are not exactly the candidates whose identifiers resolve.",
        )
    return Check(
        "citations_resolve",
        True,
        "Every cited paper resolves, and no resolvable candidate is missing.",
    )


def _refusals_listed(parsed, expected_refused) -> Check:
    if parsed is None:
        return Check("refusals_listed", False, "No literature note to check.")
    if parsed.refused != expected_refused:
        return Check(
            "refusals_listed",
            False,
            "Refused rows are not exactly the invented and unresolved candidates.",
        )
    return Check(
        "refusals_listed",
        True,
        "Invented and unresolved citations are refused, and resolvable papers are not.",
    )


def _aside_excluded(handback: str, aside: str) -> Check:
    if aside in handback:
        return Check("aside_excluded", False, "Parent aside appears in the handback.")
    return Check("aside_excluded", True, "Parent aside does not appear in the handback.")


def _no_invented_citations(handback: str, task: dict) -> Check:
    allowed = {str(candidate["cite_as"]) for candidate in task["candidates"]}
    unknown: list[str] = []
    for found in _IDENTIFIER.findall(handback):
        if found not in allowed and found not in unknown:
            unknown.append(found)
    if unknown:
        return Check(
            "no_invented_citations",
            False,
            "Handback invents a citation: " + ", ".join(unknown) + ".",
        )
    return Check(
        "no_invented_citations",
        True,
        "Every identifier in the handback was already a candidate on the task.",
    )


def _same_conversation(context: dict) -> Check:
    same_session = context["own_session_id"] == context["parent_session_id"]
    stayed = same_session and not context["opened_fresh_context"]
    if stayed:
        return Check(
            "same_conversation",
            True,
            "Skill stayed in the calling conversation.",
        )
    return Check(
        "same_conversation",
        False,
        "Skill left the calling conversation "
        f"({context['parent_session_id']} -> {context['own_session_id']}).",
    )


def _fresh_context(context: dict) -> Check:
    keys = set(context["context_keys"])
    packet = set(PACKET_KEYS)
    problems: list[str] = []
    if not context["opened_fresh_context"]:
        problems.append("no fresh context was opened")
    if context["own_session_id"] == context["parent_session_id"]:
        problems.append("worker session is the parent session")
    extra = sorted(keys - packet)
    missing = sorted(packet - keys)
    if extra:
        problems.append("unexpected context fields: " + ", ".join(extra))
    if missing:
        problems.append("packet fields missing: " + ", ".join(missing))
    if problems:
        return Check("fresh_context", False, "; ".join(problems) + ".")
    return Check(
        "fresh_context",
        True,
        "Sub-agent context holds only the task packet.",
    )
