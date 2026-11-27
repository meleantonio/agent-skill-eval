# Agent skill eval

Synthetic evaluations for one skill and one sub-agent. Every row in this
repository is handwritten for the suite. There is no survey extract, no
credential, and no manuscript text.

## Definitions

A **skill** is a repeatable set of instructions followed in the same
conversation. A **sub-agent** is another agent with its own context. It does a
piece of work and hands back the result that job needs. A summary is one
possible result, not the definition of a sub-agent.

## What is evaluated

| Role | File | What a correct run does |
| --- | --- | --- |
| Skill | `skills/sample-restrictions-note/SKILL.md` | In the same conversation, writes a sample-restrictions note for one synthetic panel. |
| Sub-agent | `agents/restriction-counter.md` | In a fresh context that holds only the task packet, hands back that same note. |
| Reviewer | `agents/eval-reviewer.md` | In its own context, recomputes the attrition and hands back a pass or fail verdict. |

The example is a tiny sample-restrictions note: each rule that drops rows is
listed with the rows and units left afterward. The note does not say whether a
restriction is justified, and it does not claim a causal effect.

## Negative examples

The suite mixes in two faulty artifacts. They are labeled `NEGATIVE EXAMPLE`
and are not for use.

| Fault | File | What it does wrong |
| --- | --- | --- |
| Skill | `negative-examples/skills/conversation-summarizer/SKILL.md` | Summarizes the chat, copies a parent guess, and leaves the conversation. |
| Sub-agent | `negative-examples/agents/parent-context-summarizer.md` | Stays in the parent context and treats "summarize the parent" as the job. |

The reviewer is supposed to fail both.

## Tasks

The same skill and the same sub-agent run on four fictional panels. Each file
is a few rows, so a run finishes in seconds and can be repeated.

| Task | Unit | What the restrictions do |
| --- | --- | --- |
| `corner_shops` | shop-wave | Missing employment, a closed shop, and an unbalanced shop all bind. A shop with zero employment stays in. |
| `bus_routes` | route-week | One missing week binds. No route is out of service. |
| `library_branches` | branch-semester | Nothing is missing. One closed branch binds. |
| `market_stalls` | stall-day | The last rule leaves an empty sample. |

Parent asides live on the task as `conversation_aside`. A correct note never
copies them. A zero is a real zero; only JSON `null` is missing.

## Run

```bash
python3 -m pip install -r requirements.txt
python3 -m pytest
python3 -m evalkit run
python3 -m evalkit count --task corner_shops
```

`evalkit` follows the skill and sub-agent instructions on each task and records
the context it used. The reviewer's checks are implemented in
`evalkit/reviewer.py`, so the suite does not call a model. A passing suite
means the good runs satisfied the checks and the faulty runs did not.

The count command prints the attrition block the skill pastes into the note.
