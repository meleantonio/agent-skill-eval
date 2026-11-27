"""Run every synthetic literature task through the skill, the sub-agent, and the faults."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from evalkit.reviewer import Verdict, review
from evalkit.runners import Conversation, Run, run_named
from evalkit.tasks import load_manifest, load_tasks, repo_root


@dataclass(frozen=True)
class CaseResult:
    """One reviewer judgment, and whether it matched the expected outcome.

    Attributes:
        run: The skill or sub-agent execution.
        verdict: What the reviewer handed back.
        expect_pass: True when this artifact is supposed to satisfy the checks.
        judgment_correct: True when the verdict agrees with ``expect_pass``.
    """

    run: Run
    verdict: Verdict
    expect_pass: bool
    judgment_correct: bool


@dataclass(frozen=True)
class SuiteReport:
    """The full set of judgments.

    Attributes:
        results: One entry per task and evaluated artifact.
    """

    results: tuple[CaseResult, ...]

    @property
    def ok(self) -> bool:
        """True when every judgment matched its expected pass or fail."""
        return all(result.judgment_correct for result in self.results)

    @property
    def matched(self) -> int:
        """How many judgments matched."""
        return sum(1 for result in self.results if result.judgment_correct)


def run_suite(root: Path | None = None) -> SuiteReport:
    """Exercise the skill and the sub-agent on every synthetic task.

    Positive artifacts are expected to pass the reviewer. Negative artifacts
    are expected to fail. The reviewer artifact is checked for its marker and
    is not itself a subject of the literature-note runs.

    Args:
        root: Repository root. Defaults to this package's parent.

    Returns:
        A report covering every task and every evaluated artifact.

    Raises:
        ValueError: An artifact file is missing its required marker, or the
            manifest names an artifact this suite does not know how to run.
    """
    root = repo_root() if root is None else root
    manifest = load_manifest(root)
    _require_artifacts(root, manifest)
    tasks = load_tasks(root)
    sibling_ids = [str(task["id"]) for task in tasks]
    subjects = [
        artifact
        for artifact in manifest["artifacts"]
        if artifact["role"] in {"positive", "negative"}
    ]
    results: list[CaseResult] = []
    for task in tasks:
        conversation = Conversation(session_id=f"skill-session-{task['id']}")
        for artifact in subjects:
            run = run_named(
                str(artifact["name"]),
                task,
                conversation,
                sibling_ids,
            )
            verdict = review(run, task)
            expect_pass = artifact["role"] == "positive"
            results.append(
                CaseResult(
                    run=run,
                    verdict=verdict,
                    expect_pass=expect_pass,
                    judgment_correct=verdict.passed is expect_pass,
                )
            )
    return SuiteReport(results=tuple(results))


def _require_artifacts(root: Path, manifest: dict) -> None:
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise ValueError("manifest artifacts must be a non-empty list")
    for artifact in artifacts:
        path = root / str(artifact["path"])
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise ValueError(f"Artifact file missing: {path}") from exc
        marker = str(artifact["marker"])
        if marker not in text:
            raise ValueError(f"{path} is missing the marker {marker!r}")
