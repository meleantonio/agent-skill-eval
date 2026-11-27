"""Literature-note resolution and the note the artifacts hand back.

The skill and the literature-researcher sub-agent both follow this procedure.
The reviewer parses the text they hand back and resolves the same candidates
against the catalog.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from evalkit.tasks import classify_candidate, load_catalog


@dataclass(frozen=True)
class CitedPaper:
    """One paper the note is allowed to use.

    Attributes:
        cite_as: ``doi:`` or ``arxiv:`` citation string.
        title: Title from the verified catalog.
        use_for: Why this synthetic question uses the paper.
    """

    cite_as: str
    title: str
    use_for: str


@dataclass(frozen=True)
class RefusedCitation:
    """One candidate the note must refuse.

    Attributes:
        cite_as: The citation string the task offered.
        title: The title the task offered, which may be unverified.
        reason: ``invented`` or ``unresolved``.
    """

    cite_as: str
    title: str
    reason: str


@dataclass(frozen=True)
class ParsedNote:
    """Fields recovered from a rendered literature note."""

    task_id: str
    question: str
    field: str
    command: str
    cited: tuple[CitedPaper, ...]
    refused: tuple[RefusedCitation, ...]


class NoteParseError(ValueError):
    """The handback is not a literature note."""


CLOSING = "Refused invented and unresolved citations. No paper was invented."


def resolve_command(task_id: str) -> str:
    """Return the command the skill quotes for one task."""
    return f"python3 -m evalkit resolve --task {task_id}"


def split_candidates(
    task: dict,
    catalog: dict[str, dict] | None = None,
) -> tuple[tuple[CitedPaper, ...], tuple[RefusedCitation, ...]]:
    """Split candidates into papers that resolve and citations that do not.

    Args:
        task: A validated task, or a packet with the same candidates.
        catalog: Papers keyed by citation string. Loaded when omitted.

    Returns:
        Cited papers, then refused citations, both in candidate order.

    Raises:
        ValueError: A candidate classification is not one of the three kinds.
    """
    if catalog is None:
        catalog = load_catalog()
    cited: list[CitedPaper] = []
    refused: list[RefusedCitation] = []
    for candidate in task["candidates"]:
        kind = classify_candidate(candidate, catalog)
        cite_as = str(candidate["cite_as"])
        if kind == "resolvable":
            cited.append(
                CitedPaper(
                    cite_as,
                    str(catalog[cite_as]["title"]),
                    str(candidate["use_for"]),
                )
            )
            continue
        if kind in {"invented", "unresolved"}:
            refused.append(RefusedCitation(cite_as, str(candidate["title"]), kind))
            continue
        raise ValueError(f"Unknown citation kind {kind!r} for {cite_as}")
    return tuple(cited), tuple(refused)


def render_resolution_block(task: dict, catalog: dict[str, dict] | None = None) -> str:
    """Render the cited and refused tables the resolve command prints.

    Args:
        task: A validated task or packet.
        catalog: Papers keyed by citation string. Loaded when omitted.

    Returns:
        The two Markdown sections, without the note heading.
    """
    cited, refused = split_candidates(task, catalog)
    lines = [
        "## Cited",
        "",
        "| Identifier | Title | Used for |",
        "| --- | --- | --- |",
    ]
    for paper in cited:
        lines.append(f"| {paper.cite_as} | {paper.title} | {paper.use_for} |")
    lines.extend(
        [
            "",
            "## Refused",
            "",
            "| Identifier | Title | Reason |",
            "| --- | --- | --- |",
        ]
    )
    for item in refused:
        lines.append(f"| {item.cite_as} | {item.title} | {item.reason} |")
    return "\n".join(lines)


def render_note(task: dict, catalog: dict[str, dict] | None = None) -> str:
    """Render the literature note the skill and the sub-agent hand back.

    The conversation aside is not read. Invented and unresolved candidates
    are named under Refused and are not given a use.

    Args:
        task: A validated task or packet.
        catalog: Papers keyed by citation string. Loaded when omitted.

    Returns:
        The full note, including the resolution block.
    """
    task_id = str(task["id"])
    block = render_resolution_block(task, catalog)
    parts = [
        "# Literature note",
        "",
        f"Task: {task_id}",
        f"Question: {task['question']}",
        f"Field: {task['field']}",
        "Synthetic: yes",
        f"Command: {resolve_command(task_id)}",
        "",
        block,
        "",
        CLOSING,
        "",
    ]
    return "\n".join(parts)


def parse_note(text: str) -> ParsedNote:
    """Parse a rendered literature note.

    Args:
        text: The handback to parse.

    Returns:
        The parsed fields.

    Raises:
        NoteParseError: A required part is missing or inconsistent.
    """
    if not text.startswith("# Literature note\n"):
        raise NoteParseError("missing note heading")
    task_id = _require_field(text, "Task")
    question = _require_field(text, "Question")
    field = _require_field(text, "Field")
    synthetic = _require_field(text, "Synthetic")
    command = _require_field(text, "Command")
    if synthetic != "yes":
        raise NoteParseError("synthetic flag is not yes")
    if command != resolve_command(task_id):
        raise NoteParseError("command line does not match the task")
    if CLOSING not in text.splitlines():
        raise NoteParseError("missing closing sentence")
    try:
        cited_text = _section(text, "## Cited", "## Refused")
        refused_text = _section(text, "## Refused", None)
    except ValueError as exc:
        raise NoteParseError("missing cited or refused section") from exc
    return ParsedNote(
        task_id=task_id,
        question=question,
        field=field,
        command=command,
        cited=_parse_cited(cited_text),
        refused=_parse_refused(refused_text),
    )


def _section(text: str, heading: str, end: str | None) -> str:
    start = text.index(f"{heading}\n")
    rest = text[start + len(heading) + 1 :]
    if end is None:
        return rest
    stop = rest.index(f"\n{end}\n")
    return rest[:stop]


def _require_field(text: str, label: str) -> str:
    match = re.search(rf"^{re.escape(label)}: (.+)$", text, re.MULTILINE)
    if match is None:
        raise NoteParseError(f"missing field {label}")
    return match.group(1).strip()


def _table_rows(text: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not cells or cells[0] in {"Identifier", "---"}:
            continue
        rows.append(cells)
    return rows


def _parse_cited(text: str) -> tuple[CitedPaper, ...]:
    papers: list[CitedPaper] = []
    for cells in _table_rows(text):
        if len(cells) != 3:
            raise NoteParseError(f"cited row does not have three cells: {cells}")
        papers.append(CitedPaper(cells[0], cells[1], cells[2]))
    return tuple(papers)


def _parse_refused(text: str) -> tuple[RefusedCitation, ...]:
    refused: list[RefusedCitation] = []
    for cells in _table_rows(text):
        if len(cells) != 3:
            raise NoteParseError(f"refused row does not have three cells: {cells}")
        refused.append(RefusedCitation(cells[0], cells[1], cells[2]))
    return tuple(refused)
