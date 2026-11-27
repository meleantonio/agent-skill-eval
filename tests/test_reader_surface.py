"""The README shows the fixtures, and Claude Code can drive the same eval."""

from __future__ import annotations

from pathlib import Path

from evalkit.procedure import render_resolution_block
from evalkit.tasks import load_manifest, load_task

OPENING_PROMPT = (
    "Run the evaluation in CLAUDE.md from start to finish. "
    "For each synthetic task in this order: reserve_price, bilateral_trade, "
    "stable_match, approximate_auction. Follow the literature-note skill in "
    "this conversation, run the literature-researcher sub-agent on that task's "
    "own packet, and hand each result to the eval-reviewer sub-agent. "
    "Record pass or fail."
)

TASK_IDS = (
    "reserve_price",
    "bilateral_trade",
    "stable_match",
    "approximate_auction",
)

ARTIFACTS = (
    "skills/literature-note/SKILL.md",
    "agents/literature-researcher.md",
    "agents/eval-reviewer.md",
    "negative-examples/skills/invented-citation-summarizer/SKILL.md",
    "negative-examples/agents/unverified-title-copier.md",
)


def _markdown_row(row: dict) -> str:
    return "| " + " | ".join(str(value) for value in row.values()) + " |"


def test_opening_prompt_is_what_claude_receives(repo_root: Path) -> None:
    """The README paste text and CLAUDE.md name the same opening prompt."""
    readme = (repo_root / "README.md").read_text(encoding="utf-8")
    claude = (repo_root / "CLAUDE.md").read_text(encoding="utf-8")
    assert "```bash\nclaude\n```" in readme
    assert OPENING_PROMPT in readme
    assert OPENING_PROMPT in claude
    assert ", ".join(TASK_IDS) in OPENING_PROMPT
    assert list(load_manifest(repo_root)["tasks"]) == list(TASK_IDS)
    assert "negative-examples/" in claude
    assert "Do not follow" in claude
    assert "python3 -m pytest" in claude
    assert "literature-researcher" in claude
    assert "eval-reviewer" in claude
    assert "Do not fork" in claude


def test_readme_shows_each_example_and_the_instruction_files(repo_root: Path) -> None:
    """A reader can see the questions, the candidates, and the resolve output."""
    readme = (repo_root / "README.md").read_text(encoding="utf-8")
    for path in ARTIFACTS:
        assert path in readme
    for task_id in TASK_IDS:
        task = load_task(task_id, repo_root)
        assert task["title"] in readme
        assert task["question"] in readme
        assert task["field"] in readme
        assert task["conversation_aside"] in readme
        assert f"python3 -m evalkit resolve --task {task_id}" in readme
        assert render_resolution_block(task).strip() in readme
        for candidate in task["candidates"]:
            assert _markdown_row(candidate) in readme


def test_claude_code_loads_the_two_subagents_only(repo_root: Path) -> None:
    """Named sub-agents are the researcher and the reviewer, not the faults."""
    agents = repo_root / ".claude" / "agents"
    assert (agents / "literature-researcher.md").resolve() == (
        repo_root / "agents" / "literature-researcher.md"
    ).resolve()
    assert (agents / "eval-reviewer.md").resolve() == (
        repo_root / "agents" / "eval-reviewer.md"
    ).resolve()
    assert sorted(path.name for path in agents.glob("*.md")) == [
        "eval-reviewer.md",
        "literature-researcher.md",
    ]
    assert not (repo_root / ".claude" / "skills").exists()
    researcher = (repo_root / "agents" / "literature-researcher.md").read_text(encoding="utf-8")
    reviewer = (repo_root / "agents" / "eval-reviewer.md").read_text(encoding="utf-8")
    assert "omitClaudeMd: true" in researcher
    assert "omitClaudeMd: true" in reviewer
