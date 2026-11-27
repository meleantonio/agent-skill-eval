"""Command line for the count block and the full evaluation suite."""

from __future__ import annotations

import argparse
import json
import logging
import sys

from evalkit.procedure import apply_restrictions, render_attrition_block
from evalkit.reviewer import render_verdict
from evalkit.suite import run_suite
from evalkit.tasks import load_task, repo_root

logger = logging.getLogger(__name__)


def main(argv: list[str] | None = None) -> int:
    """Run a count or the full suite.

    Args:
        argv: Arguments, excluding the program name. Defaults to ``sys.argv``.

    Returns:
        Process exit code. ``0`` when the requested command succeeded, ``1``
        when the suite's judgments did not match, ``2`` when the inputs could
        not be loaded.
    """
    parser = argparse.ArgumentParser(prog="evalkit")
    subparsers = parser.add_subparsers(dest="command", required=True)

    count_parser = subparsers.add_parser(
        "count",
        help="Print the attrition block for one synthetic task.",
    )
    count_parser.add_argument("--task", required=True, help="Task id, such as corner_shops.")

    subparsers.add_parser(
        "run",
        help="Run the skill, the sub-agent, and the faulty artifacts, then review each run.",
    )

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        if args.command == "count":
            return _count(args.task)
        return _run()
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        logger.error("%s", exc)
        print(f"error: {exc}", file=sys.stderr)
        return 2


def _count(task_id: str) -> int:
    task = load_task(task_id, repo_root())
    steps, unit_ids = apply_restrictions(
        list(task["rows"]),
        list(task["restrictions"]),
        str(task["id_field"]),
    )
    print(render_attrition_block(steps, unit_ids))
    return 0


def _run() -> int:
    report = run_suite(repo_root())
    for result in report.results:
        status = "pass" if result.verdict.passed else "fail"
        expected = "pass" if result.expect_pass else "fail"
        line = (
            f"{status:4}  {result.verdict.task_id:20}  "
            f"{result.verdict.artifact_name:28}  expected {expected}"
        )
        if not result.verdict.passed:
            line += "  " + ",".join(result.verdict.failed_ids)
        print(line)
        if not result.judgment_correct:
            print(render_verdict(result.verdict), end="")
    total = len(report.results)
    print(f"suite: {report.matched}/{total} judgments matched")
    return 0 if report.ok else 1
