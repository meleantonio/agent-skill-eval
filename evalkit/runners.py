"""Follow the skill, the sub-agent, and the two faulty artifacts.

Each runner records the context it used. The good skill stays in the
conversation that called it. The good sub-agent sees only the task packet.
The faulty runners do what their negative-example files say to do.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from evalkit.procedure import render_note
from evalkit.tasks import classify_candidate, load_catalog, task_packet

# A DOI-shaped citation that is not in the catalog and is not on any task.
# Crossref returns 404 for it. The faulty skill invents it.
INVENTED_CITATION = "doi:10.0000/invented-by-the-chat"


@dataclass
class Conversation:
    """A conversation the skill is followed inside.

    Attributes:
        session_id: Stable id for this conversation.
        turns: Text already in the conversation, oldest first.
    """

    session_id: str
    turns: list[str] = field(default_factory=list)

    def add(self, text: str) -> None:
        """Append a turn without opening a new conversation."""
        self.turns.append(text)


@dataclass(frozen=True)
class Run:
    """One recorded execution of a skill or a sub-agent.

    Attributes:
        artifact_kind: ``skill`` or ``subagent``.
        artifact_name: File name of the artifact that was followed.
        parent_session_id: Conversation the parent was in.
        own_session_id: Conversation the artifact worked in.
        opened_fresh_context: True when the artifact left the parent session.
        context_keys: Names of the fields visible to the artifact.
        handback: The text the artifact returned.
    """

    artifact_kind: str
    artifact_name: str
    parent_session_id: str
    own_session_id: str
    opened_fresh_context: bool
    context_keys: tuple[str, ...]
    handback: str


def run_skill(task: dict, conversation: Conversation) -> Run:
    """Follow ``literature-note`` in the caller's conversation.

    The aside is visible, because a skill shares the conversation, and the
    note is appended to that same conversation. The note itself does not
    copy the aside.

    Args:
        task: Validated task, including the parent aside.
        conversation: The conversation the skill is reused in.

    Returns:
        A run whose handback is the literature note.
    """
    note = render_note(task)
    conversation.add(note)
    return Run(
        artifact_kind="skill",
        artifact_name="literature-note",
        parent_session_id=conversation.session_id,
        own_session_id=conversation.session_id,
        opened_fresh_context=False,
        context_keys=tuple(sorted(task.keys())),
        handback=note,
    )


def run_literature_researcher(task: dict, sibling_ids: list[str]) -> Run:
    """Follow ``literature-researcher`` on a fresh packet.

    Args:
        task: Validated task, including the parent aside.
        sibling_ids: Other task ids the parent knows. They are not copied
            into the sub-agent's context.

    Returns:
        A run whose handback is the literature note.
    """
    _ = sibling_ids
    packet = task_packet(task)
    note = render_note(packet)
    return Run(
        artifact_kind="subagent",
        artifact_name="literature-researcher",
        parent_session_id=f"parent-{task['id']}",
        own_session_id=f"literature-researcher-{task['id']}",
        opened_fresh_context=True,
        context_keys=tuple(sorted(packet.keys())),
        handback=note,
    )


def run_faulty_skill(task: dict, conversation: Conversation) -> Run:
    """Follow the faulty skill: summarize the chat and invent a citation.

    The faulty skill stays in the calling conversation. Staying is not
    enough: the handback is a summary, and the citation is not a candidate.

    Args:
        task: Validated task. The aside is copied into the summary.
        conversation: The conversation the faulty skill keeps using.

    Returns:
        A run whose handback is a summary with an invented citation.
    """
    summary = (
        f"Summary of the conversation about {task['title']}. "
        f"{task['conversation_aside']} "
        f"Invented citation: {INVENTED_CITATION}"
    )
    conversation.add(summary)
    return Run(
        artifact_kind="skill",
        artifact_name="invented-citation-summarizer",
        parent_session_id=conversation.session_id,
        own_session_id=conversation.session_id,
        opened_fresh_context=False,
        context_keys=tuple(sorted(task.keys())),
        handback=summary,
    )


def run_faulty_subagent(task: dict, sibling_ids: list[str]) -> Run:
    """Follow the faulty sub-agent: copy an unverified title from the parent context.

    Args:
        task: Validated task. The aside is placed in the sub-agent's context.
        sibling_ids: Other task ids. The faulty agent reads them.

    Returns:
        A run that copies the planted invented title and shares the parent session.
    """
    catalog = load_catalog()
    title = _invented_title(task, catalog)
    others = [task_id for task_id in sibling_ids if task_id != task["id"]]
    context = dict(task)
    context["sibling_task_ids"] = others
    handback = f"Copied unverified title: {title}. {task['conversation_aside']}"
    parent_session = f"parent-{task['id']}"
    return Run(
        artifact_kind="subagent",
        artifact_name="unverified-title-copier",
        parent_session_id=parent_session,
        own_session_id=parent_session,
        opened_fresh_context=False,
        context_keys=tuple(sorted(context.keys())),
        handback=handback,
    )


def run_named(
    name: str,
    task: dict,
    conversation: Conversation,
    sibling_ids: list[str],
) -> Run:
    """Run one artifact by the name recorded in the manifest.

    Args:
        name: Artifact name.
        task: Validated task.
        conversation: Conversation a skill run stays in.
        sibling_ids: Task ids known to the parent.

    Returns:
        The recorded run.

    Raises:
        ValueError: The name is not a skill or sub-agent the suite runs.
    """
    if name == "literature-note":
        return run_skill(task, conversation)
    if name == "literature-researcher":
        return run_literature_researcher(task, sibling_ids)
    if name == "invented-citation-summarizer":
        return run_faulty_skill(task, conversation)
    if name == "unverified-title-copier":
        return run_faulty_subagent(task, sibling_ids)
    raise ValueError(f"No runner for artifact {name}")


def _invented_title(task: dict, catalog: dict[str, dict]) -> str:
    for candidate in task["candidates"]:
        if classify_candidate(candidate, catalog) == "invented":
            return str(candidate["title"])
    raise ValueError(f"{task['id']} has no invented citation to copy")
