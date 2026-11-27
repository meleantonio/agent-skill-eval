"""Load the synthetic literature tasks, the verified catalog, and the manifest."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)

REQUIRED_TASK_KEYS = (
    "id",
    "title",
    "question",
    "field",
    "conversation_aside",
    "candidates",
)

# Fields a fresh sub-agent context may hold. The parent aside is not one of them.
PACKET_KEYS = (
    "id",
    "title",
    "question",
    "field",
    "candidates",
)

REQUIRED_CANDIDATE_KEYS = (
    "cite_as",
    "title",
    "use_for",
)

REQUIRED_PAPER_KEYS = (
    "id",
    "identifier_type",
    "identifier",
    "title",
    "authors",
    "year",
    "resolved_via",
)

ALLOWED_FIELDS = frozenset({"mechanism design", "applied micro"})

DOI_IDENTIFIER = re.compile(r"^10\.\d{4,9}/\S+$")
ARXIV_IDENTIFIER = re.compile(r"^\d{4}\.\d{4,5}$")
DOI_CITATION = re.compile(r"^doi:10\.\d{4,9}/\S+$")
ARXIV_CITATION = re.compile(r"^arxiv:\d{4}\.\d{4,5}(?:v\d+)?$")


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
    return _read_json(root / "evals" / "manifest.json")


def load_catalog(root: Path | None = None) -> dict[str, dict]:
    """Load the verified papers, keyed by citation string.

    A citation string is ``doi:`` or ``arxiv:`` plus the identifier. Every
    entry is a real paper whose identifier is meant to resolve at Crossref
    or the arXiv API.

    Args:
        root: Repository root. Defaults to this package's parent.

    Returns:
        Papers keyed by citation string.

    Raises:
        FileNotFoundError: The catalog is missing.
        ValueError: A paper is incomplete or duplicated.
        json.JSONDecodeError: The catalog is not valid JSON.
    """
    root = repo_root() if root is None else root
    data = _read_json(root / "evals" / "catalog.json")
    papers = data.get("papers")
    if not isinstance(papers, list) or not papers:
        raise ValueError("catalog papers must be a non-empty list")
    catalog: dict[str, dict] = {}
    seen_ids: set[str] = set()
    seen_titles: set[str] = set()
    for paper in papers:
        record = _validate_paper(paper)
        cite_as = record["cite_as"]
        if cite_as in catalog:
            raise ValueError(f"Duplicate catalog citation {cite_as}")
        if record["id"] in seen_ids:
            raise ValueError(f"Duplicate catalog id {record['id']}")
        if record["title"] in seen_titles:
            raise ValueError(f"Duplicate catalog title {record['title']!r}")
        catalog[cite_as] = record
        seen_ids.add(record["id"])
        seen_titles.add(record["title"])
    return catalog


def load_task(task_id: str, root: Path | None = None) -> dict:
    """Load one synthetic literature task and check its shape.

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
    data = _read_json(root / "evals" / "tasks" / f"{task_id}.json")
    _validate_task(data, task_id, load_catalog(root))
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


def is_well_formed_citation(cite_as: str) -> bool:
    """Return whether ``cite_as`` is a DOI or a modern arXiv id.

    Args:
        cite_as: Candidate citation string.

    Returns:
        True for ``doi:10....`` or ``arxiv:YYMM.NNNNN``, optionally with a
        version suffix. Other strings are not citations this suite resolves.
    """
    return bool(DOI_CITATION.fullmatch(cite_as) or ARXIV_CITATION.fullmatch(cite_as))


def classify_candidate(candidate: dict, catalog: dict[str, dict]) -> str:
    """Classify one candidate as resolvable, unresolved, or invented.

    A candidate resolves only when its citation string is in the catalog and
    the offered title is that paper's title. A well-formed DOI or arXiv id
    that is missing from the catalog, or a catalog id paired with a different
    title, is unresolved. Anything else is invented.

    Args:
        candidate: A task candidate with ``cite_as`` and ``title``.
        catalog: Papers keyed by citation string.

    Returns:
        ``resolvable``, ``unresolved``, or ``invented``.
    """
    cite_as = str(candidate["cite_as"])
    title = str(candidate["title"])
    paper = catalog.get(cite_as)
    if paper is None:
        if is_well_formed_citation(cite_as):
            return "unresolved"
        return "invented"
    if paper["title"] != title:
        return "unresolved"
    return "resolvable"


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


def _validate_paper(paper: object) -> dict:
    if not isinstance(paper, dict):
        raise ValueError("catalog paper is not an object")
    missing = [key for key in REQUIRED_PAPER_KEYS if key not in paper]
    if missing:
        raise ValueError(f"catalog paper is missing {missing}")
    identifier_type = paper["identifier_type"]
    identifier = paper["identifier"]
    if identifier_type == "doi":
        if not isinstance(identifier, str) or DOI_IDENTIFIER.fullmatch(identifier) is None:
            raise ValueError(f"catalog DOI is not well formed: {identifier!r}")
        if paper["resolved_via"] != "crossref":
            raise ValueError(f"catalog DOI {identifier} must record resolved_via crossref")
    elif identifier_type == "arxiv":
        if not isinstance(identifier, str) or ARXIV_IDENTIFIER.fullmatch(identifier) is None:
            raise ValueError(f"catalog arXiv id is not well formed: {identifier!r}")
        if paper["resolved_via"] != "arxiv":
            raise ValueError(f"catalog arXiv id {identifier} must record resolved_via arxiv")
    else:
        raise ValueError(f"Unknown identifier type {identifier_type!r}")
    title = paper["title"]
    authors = paper["authors"]
    if not isinstance(title, str) or not title.strip() or _has_break(title):
        raise ValueError(f"catalog title is not a single line: {title!r}")
    if not isinstance(authors, str) or not authors.strip():
        raise ValueError(f"catalog authors are empty for {paper['id']!r}")
    if not isinstance(paper["year"], int):
        raise ValueError(f"catalog year is not an int for {paper['id']!r}")
    record = dict(paper)
    record["cite_as"] = f"{identifier_type}:{identifier}"
    return record


def _validate_task(data: dict, task_id: str, catalog: dict[str, dict]) -> None:
    missing = [key for key in REQUIRED_TASK_KEYS if key not in data]
    if missing:
        raise ValueError(f"{task_id} is missing {missing}")
    if data["id"] != task_id:
        raise ValueError(f"{task_id} file id is {data['id']!r}")
    if data["field"] not in ALLOWED_FIELDS:
        raise ValueError(f"{task_id} field is not mechanism design or applied micro")
    aside = data["conversation_aside"]
    token = f"PARENT-ASIDE-{task_id}"
    if not isinstance(aside, str) or token not in aside or _has_break(aside):
        raise ValueError(f"{task_id} aside must contain {token}")
    for label in ("title", "question"):
        if not isinstance(data[label], str) or not data[label].strip() or _has_break(data[label]):
            raise ValueError(f"{task_id} {label} must be one non-empty line")
        if aside in data[label]:
            raise ValueError(f"{task_id} aside is embedded in the {label}")
    candidates = data["candidates"]
    if not isinstance(candidates, list) or not candidates:
        raise ValueError(f"{task_id} has no candidates")
    seen: set[str] = set()
    kinds: list[str] = []
    outside_catalog = False
    for index, candidate in enumerate(candidates):
        cite_as = _validate_candidate(task_id, index, candidate, aside)
        if cite_as in seen:
            raise ValueError(f"{task_id} repeats citation {cite_as}")
        seen.add(cite_as)
        kinds.append(classify_candidate(candidate, catalog))
        if cite_as not in catalog and is_well_formed_citation(cite_as):
            outside_catalog = True
    if kinds.count("resolvable") < 2:
        raise ValueError(f"{task_id} needs at least two resolvable papers")
    if kinds.count("invented") != 1:
        raise ValueError(f"{task_id} needs exactly one invented citation")
    if not outside_catalog:
        raise ValueError(f"{task_id} needs an unresolved citation that is not in the catalog")


def _validate_candidate(task_id: str, index: int, candidate: object, aside: str) -> str:
    if not isinstance(candidate, dict):
        raise ValueError(f"{task_id} candidate {index} is not an object")
    missing = [key for key in REQUIRED_CANDIDATE_KEYS if key not in candidate]
    if missing:
        raise ValueError(f"{task_id} candidate {index} is missing {missing}")
    cite_as = candidate["cite_as"]
    if not isinstance(cite_as, str) or not cite_as.strip() or any(char.isspace() for char in cite_as):
        raise ValueError(f"{task_id} candidate {index} cite_as must be one token")
    for label in ("title", "use_for"):
        value = candidate[label]
        if not isinstance(value, str) or not value.strip() or _has_break(value):
            raise ValueError(f"{task_id} candidate {index} {label} must be one non-empty line")
        if aside in value:
            raise ValueError(f"{task_id} aside is embedded in candidate {index} {label}")
    return cite_as


def _has_break(value: str) -> bool:
    return "\n" in value or "|" in value
