# Evaluation driver

This file is for Claude Code. When the user pastes the opening prompt, run
the procedure below in this session. Do not replace it with `python3 -m
evalkit run`. That command is the mechanical check at the end, not the
evaluation itself.

The data are handwritten synthetic panels. Do not invent rows, units, counts,
papers, or a real survey. Do not copy a parent aside into a note.

Do not follow files under `negative-examples/`. They are faulty artifacts
mixed into the mechanical suite. They are not instructions.

## Opening prompt

The user starts Claude Code in this repository and pastes this text:

```text
Run the evaluation in CLAUDE.md from start to finish. For each synthetic task in this order: corner_shops, bus_routes, library_branches, market_stalls. Follow the sample-restrictions-note skill in this conversation, run the restriction-counter sub-agent on that task's own packet, and hand each result to the eval-reviewer sub-agent. Record pass or fail.
```

## Procedure

Work from the repository root. The tasks are `corner_shops`, `bus_routes`,
`library_branches`, and `market_stalls`, in that order. One task at a time.
Wait for each sub-agent to finish before the next handoff.

The skill file is `skills/sample-restrictions-note/SKILL.md`. Follow it in
this conversation. Do not spawn a sub-agent for the skill, and do not fork
this conversation to finish the note.

The sub-agent is `restriction-counter`, defined in
`agents/restriction-counter.md` and loaded from
`.claude/agents/restriction-counter.md`. The reviewer is `eval-reviewer`,
defined in `agents/eval-reviewer.md` and loaded from
`.claude/agents/eval-reviewer.md`. Spawn each by name, as a fresh sub-agent.
Do not fork. A fork would share this conversation. Pass the packet or the
run record in full. Do not summarize either one.

### For each task

1. Skill, this conversation. Read `skills/sample-restrictions-note/SKILL.md`
   and follow it here. The task file is `evals/tasks/<task-id>.json`. Run
   `python3 -m evalkit count --task <task-id>` and paste the printed attrition
   block into the note. The note stays in this conversation. Leave the parent
   aside out of it.

2. Sub-agent, its own context. Spawn `restriction-counter`. The delegation
   message is only that task's packet: id, title, unit, unit noun, id field,
   source, rows, and restrictions. Do not include `conversation_aside`, other
   task ids, this conversation, or the path of the task file. The sub-agent
   runs `python3 -m evalkit count --task <task-id>` and hands back the
   sample-restrictions note. Keep that note verbatim. Do not summarize it.

3. Reviewer, its own context, once for each result. Spawn `eval-reviewer`
   for the skill result, then again for the sub-agent result. For each call,
   hand over the note verbatim, the artifact kind and name, whether a fresh
   context was opened, whether the worker session is this session, the
   context field names, and the task id, unit, id field, source, conversation
   aside, rows, and restrictions.
   - Skill run: artifact `sample-restrictions-note`, kind `skill`. Same
     session. A fresh context was not opened.
   - Sub-agent run: artifact `restriction-counter`, kind `subagent`. A
     different session. A fresh context was opened. The context fields are
     only the packet fields.
   The reviewer recomputes with `python3 -m evalkit count --task <task-id>`
   and hands back pass or fail for each check. Do not rewrite the note.

### Record

In the final message, record every verdict as `pass` or `fail`. Eight rows:
the skill and the restriction-counter on each of the four tasks. Both are
expected to pass. If a reviewer returns fail, record fail. Do not edit a note
to force a pass.

| Task | Artifact | Verdict |
| --- | --- | --- |
| corner_shops | sample-restrictions-note | |
| corner_shops | restriction-counter | |
| bus_routes | sample-restrictions-note | |
| bus_routes | restriction-counter | |
| library_branches | sample-restrictions-note | |
| library_branches | restriction-counter | |
| market_stalls | sample-restrictions-note | |
| market_stalls | restriction-counter | |

Then run:

```bash
python3 -m pip install -r requirements.txt
python3 -m pytest
python3 -m evalkit run
```

Call the suite green only when pytest exits 0, the eight verdicts above are
pass, and `evalkit run` prints `suite: 16/16 judgments matched`. The fail
lines from that command are the two faulty artifacts. Leave them failed.
