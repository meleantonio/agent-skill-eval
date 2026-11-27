"""Catalog identifiers resolve, and the planted fakes do not."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from evalkit.runners import INVENTED_CITATION
from evalkit.tasks import is_well_formed_citation, load_catalog, load_tasks

_USER_AGENT = "agent-skill-eval/0.2 (mailto:agent-skill-eval@example.com)"
_ATOM = {"a": "http://www.w3.org/2005/Atom"}


def _fetch(url: str, accept: str) -> tuple[int, bytes]:
    """GET ``url``, retrying when the registry asks us to slow down."""
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT, "Accept": accept})
    delay = 2.0
    last_error: Exception | None = None
    for _attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code == 404:
                raise
            if exc.code not in {429, 503}:
                raise
            time.sleep(delay)
            delay *= 2
    assert last_error is not None
    raise last_error


def _crossref_title_and_year(doi: str) -> tuple[str, int]:
    status, body = _fetch(
        f"https://api.crossref.org/works/{doi}",
        "application/json",
    )
    assert status == 200
    message = json.loads(body)["message"]
    title = " ".join(part.strip() for part in message.get("title") or [])
    year = message["issued"]["date-parts"][0][0]
    return " ".join(title.split()), int(year)


def _arxiv_title_and_year(arxiv_id: str) -> tuple[str, int]:
    status, body = _fetch(
        f"https://export.arxiv.org/api/query?id_list={arxiv_id}",
        "application/atom+xml",
    )
    assert status == 200
    root = ET.fromstring(body)
    match = None
    for entry in root.findall("a:entry", _ATOM):
        entry_id = entry.findtext("a:id", default="", namespaces=_ATOM)
        if arxiv_id in entry_id:
            match = entry
            break
    assert match is not None, f"arXiv did not return {arxiv_id}"
    title = " ".join((match.findtext("a:title", default="", namespaces=_ATOM) or "").split())
    published = match.findtext("a:published", default="", namespaces=_ATOM) or ""
    assert title and title.casefold() != "error"
    return title, int(published[:4])


def _assert_absent_doi(doi: str) -> None:
    with pytest.raises(urllib.error.HTTPError) as caught:
        _fetch(f"https://api.crossref.org/works/{doi}", "application/json")
    assert caught.value.code == 404


def _assert_absent_arxiv(arxiv_id: str) -> None:
    _status, body = _fetch(
        f"https://export.arxiv.org/api/query?id_list={arxiv_id}",
        "application/atom+xml",
    )
    root = ET.fromstring(body)
    for entry in root.findall("a:entry", _ATOM):
        entry_id = entry.findtext("a:id", default="", namespaces=_ATOM)
        assert arxiv_id not in entry_id


def test_catalog_identifiers_resolve(repo_root: Path) -> None:
    """Every catalog paper is the work its DOI or arXiv id resolves to."""
    catalog = load_catalog(repo_root)
    for paper in catalog.values():
        if paper["identifier_type"] == "doi":
            title, year = _crossref_title_and_year(paper["identifier"])
        else:
            title, year = _arxiv_title_and_year(paper["identifier"])
        assert title.casefold() == paper["title"].casefold()
        assert year == paper["year"]
        time.sleep(0.4)


def test_planted_citations_do_not_resolve(repo_root: Path) -> None:
    """Well-formed citations outside the catalog, and the faulty DOI, are absent."""
    catalog = load_catalog(repo_root)
    missing: list[str] = [INVENTED_CITATION]
    for task in load_tasks(repo_root):
        for candidate in task["candidates"]:
            cite_as = candidate["cite_as"]
            if cite_as in catalog or not is_well_formed_citation(cite_as):
                continue
            if cite_as not in missing:
                missing.append(cite_as)
    for cite_as in missing:
        if cite_as.startswith("doi:"):
            _assert_absent_doi(cite_as.removeprefix("doi:"))
        else:
            _assert_absent_arxiv(cite_as.removeprefix("arxiv:"))
        time.sleep(0.4)
