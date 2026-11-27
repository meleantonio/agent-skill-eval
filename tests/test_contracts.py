"""The instruction files match the skill and sub-agent definitions."""

from __future__ import annotations

from pathlib import Path

from evalkit.reviewer import CHECK_IDS, checks_listed_in
from evalkit.tasks import load_manifest

DENYLIST = (
    "smarter-agent-mechanism-design",
    "ghp_",
    "github_pat_",
    "AKIA",
    "BEGIN RSA PRIVATE KEY",
    "BEGIN OPENSSH PRIVATE KEY",
    "sk-ant-",
    "xoxb-",
    "xoxp-",
)


def _read(root: Path, relative: str) -> str:
    return (root / relative).read_text(encoding="utf-8")


def _frontmatter(text: str) -> str:
    assert text.startswith("---\n")
    end = text.index("\n---\n", 4)
    return text[4:end]


def test_scope_is_one_skill_one_subagent_and_one_reviewer(repo_root: Path) -> None:
    """The tree under test stays at one of each, with the faults kept apart."""
    skills = list((repo_root / "skills").rglob("SKILL.md"))
    agents = sorted(path.name for path in (repo_root / "agents").glob("*.md"))
    faulty_skills = list((repo_root / "negative-examples").rglob("SKILL.md"))
    faulty_agents = list((repo_root / "negative-examples" / "agents").glob("*.md"))
    assert [path.relative_to(repo_root).as_posix() for path in skills] == [
        "skills/literature-note/SKILL.md",
    ]
    assert agents == ["eval-reviewer.md", "literature-researcher.md"]
    assert len(faulty_skills) == 1
    assert len(faulty_agents) == 1


def test_good_skill_is_repeatable_instructions_for_this_conversation(repo_root: Path) -> None:
    """The skill tells the agent to stay here and to paste the resolve command."""
    text = _read(repo_root, "skills/literature-note/SKILL.md")
    frontmatter = _frontmatter(text)
    assert "name: literature-note" in frontmatter
    assert "description: Use when" in frontmatter
    assert "same conversation" in text
    assert "python3 -m evalkit resolve --task" in text
    assert "## Do not" in text
    assert "summary of the chat" in text
    assert "NEGATIVE EXAMPLE" not in text
    assert "Do not open a new conversation" in text


def test_good_subagent_has_its_own_context_and_hands_back_the_note(repo_root: Path) -> None:
    """A summary is named as one possible result, not as the definition."""
    text = _read(repo_root, "agents/literature-researcher.md")
    frontmatter = _frontmatter(text)
    assert "name: literature-researcher" in frontmatter
    assert "your own context" in text
    assert "Hand back the note." in text
    assert "not the definition" in text
    assert "parent conversation" in text
    assert "evals/tasks/" in text
    assert "omitClaudeMd: true" in frontmatter
    assert "NEGATIVE EXAMPLE" not in text


def test_reviewer_is_a_separate_subagent_and_lists_the_implemented_checks(repo_root: Path) -> None:
    """The reviewer file is the checklist the Python reviewer carries out."""
    text = _read(repo_root, "agents/eval-reviewer.md")
    frontmatter = _frontmatter(text)
    assert "name: eval-reviewer" in frontmatter
    assert "your own context" in text
    assert "Hand back the verdict" in text
    assert "omitClaudeMd: true" in frontmatter
    assert checks_listed_in(text) == CHECK_IDS


def test_faulty_artifacts_are_labeled_negative_examples(repo_root: Path) -> None:
    """The mixed-in faults are obvious, and they describe the bad behavior."""
    skill = _read(
        repo_root,
        "negative-examples/skills/invented-citation-summarizer/SKILL.md",
    )
    subagent = _read(repo_root, "negative-examples/agents/unverified-title-copier.md")
    assert "NEGATIVE EXAMPLE" in skill
    assert "summary" in skill.lower()
    assert "doi:10.0000/invented-by-the-chat" in skill
    assert "python3 -m evalkit resolve" not in skill
    assert "NEGATIVE EXAMPLE" in subagent
    assert "Do not open a fresh context." in subagent
    assert "unverified title" in subagent.lower()
    assert "not the definition" in subagent


def test_manifest_mixes_positive_and_negative_artifacts(repo_root: Path) -> None:
    """The suite listing itself mixes the faults in with the artifacts under test."""
    manifest = load_manifest(repo_root)
    roles = [artifact["role"] for artifact in manifest["artifacts"]]
    assert roles.count("positive") == 2
    assert roles.count("negative") == 2
    assert roles.count("reviewer") == 1
    assert manifest["tasks"] == [
        "reserve_price",
        "bilateral_trade",
        "stable_match",
        "approximate_auction",
    ]


def test_repository_text_stays_synthetic(repo_root: Path) -> None:
    """Fixtures and docs do not carry the private manuscript repo or credentials."""
    skipped = {".git", ".pytest_cache", "__pycache__", ".venv"}
    own = Path(__file__).resolve()
    offenders: list[str] = []
    for path in repo_root.rglob("*"):
        if not path.is_file() or path.resolve() == own:
            continue
        if any(part in skipped for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for banned in DENYLIST:
            if banned in text:
                offenders.append(f"{path.relative_to(repo_root)} contains {banned}")
    assert offenders == []
