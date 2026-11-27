"""Load the synthetic task packets and the eval manifest."""

from __future__ import annotations

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

REQUIRED_TASK_KEYS = (
    "id",
    "title",
    "unit",
    "unit_noun",
    "id_field",
    "source",
    "conversation_aside",
    "rows",
    "restrictions",
)

# Fields a fresh sub-agent context may hold. The parent aside is not one of them.
PACKET_KEYS = (
    "id",
    "title",
    "unit",
    "unit_noun",
    "id_field",
    "source",
    "rows",
    "restrictions",
)

RULE_KINDS = frozenset({"drop_missing", "drop_unit_if_any", "require_values"})


def repo_root() -> Path:
    """Return the repository root, the parent of this package."""
    return Path(__file__).resolve().parents[1]


def load_manifest(root: Path | None = None) -> dict:
    """Load ``evals/manifest.json``.

    Args:
        root: Repository root. Defaults to this package's parent.

    Returns:
        The manifest object.

    Raises:
        FileNotFoundError: The manifest is missing.
        json.JSONDecodeError: The manifest is not valid JSON.
    """
    root = repo_root() if root is None else root
    path = root / "evals" / "manifest.json"
    return _read_json(path)


def load_task(task_id: str, root: Path | None = None) -> dict:
    """Load one synthetic task and check its shape.

    Args:
        task_id: File stem under ``evals/tasks``.
        root: Repository root. Defaults to this package's parent.

    Returns:
        The task object.

    Raises:
        FileNotFoundError: The task file does not exist.
        ValueError: The task failed a shape check.
        json.JSONDecodeError: The file is not valid JSON.
    """
    root = repo_root() if root is None else root
    path = root / "evals" / "tasks" / f"{task_id}.json"
    data = _read_json(path)
    _validate_task(data, task_id)
    return data


def load_tasks(root: Path | None = None) -> list[dict]:
    """Load every task named in the manifest, in manifest order.

    Args:
        root: Repository root. Defaults to this package's parent.

    Returns:
        Validated task objects.
    """
    root = repo_root() if root is None else root
    manifest = load_manifest(root)
    task_ids = manifest.get("tasks")
    if not isinstance(task_ids, list) or not task_ids:
        raise ValueError("manifest tasks must be a non-empty list")
    return [load_task(str(task_id), root) for task_id in task_ids]


def task_packet(task: dict) -> dict:
    """Return the packet a fresh sub-agent context is allowed to see.

    The conversation aside is a parent-conversation field and is omitted.

    Args:
        task: A validated task object.

    Returns:
        A new dict limited to ``PACKET_KEYS``.
    """
    return {key: task[key] for key in PACKET_KEYS}


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        logger.error("JSON file missing: %s", path)
        raise
    except json.JSONDecodeError:
        logger.exception("JSON file is not valid: %s", path)
        raise
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} is not a JSON object")
    return data


def _validate_task(data: dict, task_id: str) -> None:
    missing = [key for key in REQUIRED_TASK_KEYS if key not in data]
    if missing:
        raise ValueError(f"{task_id} is missing {missing}")
    if data["id"] != task_id:
        raise ValueError(f"{task_id} file id is {data['id']!r}")
    aside = data["conversation_aside"]
    token = f"PARENT-ASIDE-{task_id}"
    if not isinstance(aside, str) or token not in aside:
        raise ValueError(f"{task_id} aside must contain {token}")
    rows = data["rows"]
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{task_id} has no rows")
    id_field = data["id_field"]
    if not isinstance(id_field, str):
        raise ValueError(f"{task_id} id_field must be a string")
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or id_field not in row:
            raise ValueError(f"{task_id} row {index} has no {id_field}")
    restrictions = data["restrictions"]
    if not isinstance(restrictions, list) or not restrictions:
        raise ValueError(f"{task_id} has no restrictions")
    for rule in restrictions:
        _validate_rule(task_id, rule)


def _validate_rule(task_id: str, rule: object) -> None:
    if not isinstance(rule, dict):
        raise ValueError(f"{task_id} has a restriction that is not an object")
    rule_id = rule.get("id", "<unnamed>")
    if rule.get("kind") not in RULE_KINDS:
        raise ValueError(f"{task_id} rule {rule_id} has an unknown kind")
    if "description" not in rule or "field" not in rule:
        raise ValueError(f"{task_id} rule {rule_id} needs a description and a field")
    if rule["kind"] == "drop_unit_if_any" and "equals" not in rule:
        raise ValueError(f"{task_id} rule {rule_id} needs equals")
    if rule["kind"] == "require_values" and not rule.get("values"):
        raise ValueError(f"{task_id} rule {rule_id} needs values")
