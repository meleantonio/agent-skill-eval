"""Sample-restriction arithmetic and the note the artifacts hand back.

The skill and the restriction-counter sub-agent both follow this procedure.
The reviewer parses the text they hand back and recomputes the same steps
from the task rows.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    """One line of an attrition table.

    Attributes:
        order: Zero for the starting sample, then the restriction's order.
        rule: Plain-language label printed in the table.
        rows_left: Row count after this line.
        units_left: Distinct unit count after this line.
    """

    order: int
    rule: str
    rows_left: int
    units_left: int


@dataclass(frozen=True)
class ParsedNote:
    """Fields recovered from a rendered sample-restrictions note."""

    task_id: str
    source: str
    unit: str
    command: str
    steps: tuple[Step, ...]
    unit_ids: tuple[str, ...]


class NoteParseError(ValueError):
    """The handback is not a sample-restrictions note."""


CLOSING = "No causal claim is made. Counts are mechanical attrition only."


def apply_restrictions(
    rows: list[dict],
    restrictions: list[dict],
    id_field: str,
) -> tuple[tuple[Step, ...], tuple[str, ...]]:
    """Apply restrictions in order.

    Args:
        rows: Observation rows. A value of ``None`` is missing. Zero is kept
            by ``drop_missing``.
        restrictions: Ordered rules. Each rule needs ``kind`` and ``description``.
        id_field: Column that identifies the unit.

    Returns:
        Attrition steps, including the starting sample at order 0, and the
        sorted unit ids still in the sample.

    Raises:
        ValueError: A rule kind is unknown or a required key is missing.
    """
    current = [dict(row) for row in rows]
    steps = [
        Step(0, "Starting sample", len(current), _unit_count(current, id_field)),
    ]
    for index, rule in enumerate(restrictions, start=1):
        current = _apply_one(current, rule, id_field)
        steps.append(
            Step(
                index,
                str(rule["description"]),
                len(current),
                _unit_count(current, id_field),
            )
        )
    unit_ids = tuple(sorted({str(row[id_field]) for row in current}))
    return tuple(steps), unit_ids


def render_attrition_block(steps: tuple[Step, ...], unit_ids: tuple[str, ...]) -> str:
    """Render the table the count command prints.

    Args:
        steps: Attrition lines, including the starting sample.
        unit_ids: Unit ids still in the sample, already sorted.

    Returns:
        A Markdown table plus the ``Units remaining`` line.
    """
    lines = [
        "| Order | Rule | Rows left | Units left |",
        "| --- | --- | --- | --- |",
    ]
    for step in steps:
        lines.append(
            f"| {step.order} | {step.rule} | {step.rows_left} | {step.units_left} |"
        )
    remaining = ", ".join(unit_ids) if unit_ids else "(none)"
    lines.append("")
    lines.append(f"Units remaining: {remaining}")
    return "\n".join(lines)


def count_command(task_id: str) -> str:
    """Return the command the skill quotes for one task."""
    return f"python3 -m evalkit count --task {task_id}"


def render_note(task: dict) -> str:
    """Render the note the skill and the sub-agent hand back.

    The conversation aside is not read. A zero employment value stays in the
    sample because ``drop_missing`` only removes JSON nulls.

    Args:
        task: A validated task object.

    Returns:
        The full note, including the attrition block.
    """
    rows = task["rows"]
    restrictions = task["restrictions"]
    if not isinstance(rows, list) or not isinstance(restrictions, list):
        raise TypeError("task rows and restrictions must be lists")
    task_id = str(task["id"])
    steps, unit_ids = apply_restrictions(rows, restrictions, str(task["id_field"]))
    block = render_attrition_block(steps, unit_ids)
    parts = [
        "# Sample restrictions note",
        "",
        f"Task: {task_id}",
        f"Source: {task['source']}",
        f"Unit: {task['unit']}",
        "Synthetic: yes",
        f"Command: {count_command(task_id)}",
        "",
        block,
        "",
        CLOSING,
        "",
    ]
    return "\n".join(parts)


def parse_note(text: str) -> ParsedNote:
    """Parse a rendered sample-restrictions note.

    Args:
        text: The handback to parse.

    Returns:
        The parsed fields.

    Raises:
        NoteParseError: A required part is missing or inconsistent.
    """
    if not text.startswith("# Sample restrictions note\n"):
        raise NoteParseError("missing note heading")
    task_id = _require_field(text, "Task")
    source = _require_field(text, "Source")
    unit = _require_field(text, "Unit")
    synthetic = _require_field(text, "Synthetic")
    command = _require_field(text, "Command")
    if synthetic != "yes":
        raise NoteParseError("synthetic flag is not yes")
    if command != count_command(task_id):
        raise NoteParseError("command line does not match the task")
    if CLOSING not in text:
        raise NoteParseError("missing closing sentence")
    return ParsedNote(
        task_id=task_id,
        source=source,
        unit=unit,
        command=command,
        steps=_parse_steps(text),
        unit_ids=_parse_unit_ids(text),
    )


def _unit_count(rows: list[dict], id_field: str) -> int:
    return len({row[id_field] for row in rows})


def _apply_one(rows: list[dict], rule: dict, id_field: str) -> list[dict]:
    kind = rule.get("kind")
    rule_id = rule.get("id", "<unnamed>")
    try:
        if kind == "drop_missing":
            field = rule["field"]
            return [row for row in rows if row[field] is not None]
        if kind == "drop_unit_if_any":
            field = rule["field"]
            equals = rule["equals"]
            bad_units = {row[id_field] for row in rows if row[field] == equals}
            return [row for row in rows if row[id_field] not in bad_units]
        if kind == "require_values":
            field = rule["field"]
            needed = set(rule["values"])
            present: dict[object, set[object]] = {}
            for row in rows:
                present.setdefault(row[id_field], set()).add(row[field])
            keep = {unit for unit, values in present.items() if needed <= values}
            return [row for row in rows if row[id_field] in keep]
    except KeyError as exc:
        raise ValueError(f"Restriction {rule_id} is missing {exc}") from exc
    raise ValueError(f"Unknown restriction kind {kind!r} on rule {rule_id}")


def _require_field(text: str, label: str) -> str:
    match = re.search(rf"^{re.escape(label)}: (.+)$", text, re.MULTILINE)
    if match is None:
        raise NoteParseError(f"missing field {label}")
    return match.group(1).strip()


def _parse_steps(text: str) -> tuple[Step, ...]:
    steps: list[Step] = []
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 4 or not cells[0].isdigit():
            continue
        try:
            steps.append(
                Step(int(cells[0]), cells[1], int(cells[2]), int(cells[3]))
            )
        except ValueError as exc:
            raise NoteParseError(f"attrition row is not numeric: {line}") from exc
    if not steps:
        raise NoteParseError("attrition table is empty")
    return tuple(steps)


def _parse_unit_ids(text: str) -> tuple[str, ...]:
    match = re.search(r"^Units remaining: (.+)$", text, re.MULTILINE)
    if match is None:
        raise NoteParseError("missing units line")
    raw = match.group(1).strip()
    if raw == "(none)":
        return ()
    return tuple(part.strip() for part in raw.split(",") if part.strip())
