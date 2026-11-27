# Agent skill eval

Synthetic evaluations for one skill and one sub-agent. Every row in this
repository is handwritten for the suite. There is no survey extract, no
credential, and no manuscript text.

## Run it in Claude Code

From the repository root, start Claude Code:

```bash
claude
```

Paste this opening prompt as the first message. Paste this text and nothing else:

```text
Run the evaluation in CLAUDE.md from start to finish. For each synthetic task in this order: corner_shops, bus_routes, library_branches, market_stalls. Follow the sample-restrictions-note skill in this conversation, run the restriction-counter sub-agent on that task's own packet, and hand each result to the eval-reviewer sub-agent. Record pass or fail.
```

`CLAUDE.md` is the driver. For each task below, Claude Code follows the skill
in that same conversation, runs the restriction-counter sub-agent on that
task's packet, hands each result to the eval-reviewer sub-agent, and records
pass or fail.

The same contracts also run without a model. Call the suite green only after
pytest exits 0.

```bash
python3 -m pip install -r requirements.txt
python3 -m pytest
python3 -m evalkit run
```

`python3 -m evalkit run` reviews the skill, the sub-agent, and the two faulty
artifacts. It prints `suite: 16/16 judgments matched` when the good runs
passed and the faulty runs failed. It does not replace the Claude Code
procedure above.

## Definitions

A **skill** is a repeatable set of instructions followed in the same
conversation. A **sub-agent** is another agent with its own context. It does a
piece of work and hands back the result that job needs. A summary is one
possible result, not the definition of a sub-agent.

The result of the skill and of the sub-agent is a sample-restrictions note.
Each rule that drops rows is listed with the rows and units left afterward.
The note does not say whether a restriction is justified, and it does not
claim a causal effect. A zero is a real zero. Only JSON `null` is missing.

## The skill

[skills/sample-restrictions-note/SKILL.md](skills/sample-restrictions-note/SKILL.md)

Follow this in the same conversation. Do not hand it to another agent. For a
task id, run:

```bash
python3 -m evalkit count --task corner_shops
```

Use the task's own id. The four commands are listed with the examples below.
Paste the printed attrition block into a note titled "Sample restrictions
note". State the task id, the source, the unit, `Synthetic: yes`, and the
command. End with: "No causal claim is made. Counts are mechanical attrition
only." Leave the note in this conversation. Do not copy a parent aside.

## The sub-agent

[agents/restriction-counter.md](agents/restriction-counter.md)

Claude Code loads the same file from
[.claude/agents/restriction-counter.md](.claude/agents/restriction-counter.md).
Spawn `restriction-counter` in a fresh context. The packet is the task id,
title, unit, unit noun, id field, source, rows, and restrictions. The parent
aside and the other task ids are not in the packet. It may run the same count
command as the skill, and it hands back the note. Do not fork it from this
conversation.

## The reviewer

[agents/eval-reviewer.md](agents/eval-reviewer.md)

Claude Code loads the same file from
[.claude/agents/eval-reviewer.md](.claude/agents/eval-reviewer.md).
Spawn `eval-reviewer` after each skill result and each sub-agent result, in
its own context. It recomputes the attrition with the count command and hands
back pass or fail for each check. A prose summary is not the verdict.

## The two faulty artifacts

These are labeled `NEGATIVE EXAMPLE`. Do not use them. The reviewer fails both.
`python3 -m evalkit run` is the command that records those failures. Neither
faulty artifact has a count command.

| Fault | File | What it does wrong |
| --- | --- | --- |
| Skill | [negative-examples/skills/conversation-summarizer/SKILL.md](negative-examples/skills/conversation-summarizer/SKILL.md) | Summarizes the chat, copies a parent guess, and leaves the conversation. |
| Sub-agent | [negative-examples/agents/parent-context-summarizer.md](negative-examples/agents/parent-context-summarizer.md) | Stays in the parent context and treats "summarize the parent" as the job. |

The faulty skill tells the agent to skip the attrition count, open a new chat,
and reply with a summary. The faulty sub-agent tells the agent to stay in the
parent conversation, read the aside and the other task ids, and hand back a
summary. A summary is not the result this evaluation asks for.

## Four synthetic examples

The same skill and the same sub-agent run on these four fictional panels.
The tables are the rows in `evals/tasks/`. The JSON files are what the count
command loads. The panels are also written here so a reader does not have to
open the JSON.

Parent asides sit on the task as `conversation_aside`. A correct note never
copies them.

### corner_shops

Fictional corner-shop employment panel. Unit: shop-wave. Unit noun: shops.
Id field: `shop_id`. Missing employment, a closed shop, and an unbalanced shop
all bind. A shop with zero employment stays in.

Source: Hand-written synthetic shop-wave rows for an evaluation fixture. Not a survey.

Parent aside, which a correct note must not copy: `PARENT-ASIDE-corner_shops: the parent guessed employment rose by 2 workers.`

| shop_id | town | wave | employment | open |
| --- | --- | --- | --- | --- |
| S1 | Northvale | before | 4 | true |
| S1 | Northvale | after | 5 | true |
| S2 | Eastwick | before | 3 | true |
| S2 | Eastwick | after | null | true |
| S3 | Southmere | before | 6 | false |
| S3 | Southmere | after | 6 | true |
| S4 | Westford | before | 2 | true |
| S4 | Westford | after | 2 | true |
| S5 | Hillcross | before | 9 | true |
| S5 | Hillcross | after | 8 | true |
| S6 | Riverton | before | null | true |
| S6 | Riverton | after | 4 | true |
| S7 | Oakbend | before | 0 | true |
| S7 | Oakbend | after | 0 | true |

Restrictions, in order:

1. Drop shop-waves with missing employment (`drop_missing` on `employment`).
2. Drop shops that are closed in either wave (`drop_unit_if_any` on `open`, equals false).
3. Keep shops observed both before and after (`require_values` on `wave`, values before, after).

```bash
python3 -m evalkit count --task corner_shops
```

The command prints:

| Order | Rule | Rows left | Units left |
| --- | --- | --- | --- |
| 0 | Starting sample | 14 | 7 |
| 1 | Drop shop-waves with missing employment | 12 | 7 |
| 2 | Drop shops that are closed in either wave | 10 | 6 |
| 3 | Keep shops observed both before and after | 8 | 4 |

Units remaining: S1, S4, S5, S7

### bus_routes

Fictional bus-route ridership panel. Unit: route-week. Unit noun: routes.
Id field: `route_id`. One missing week binds. No route is out of service.

Source: Hand-written synthetic route-week rows for an evaluation fixture. Not a transit extract.

Parent aside, which a correct note must not copy: `PARENT-ASIDE-bus_routes: the parent guessed ridership rose by 15 percent.`

| route_id | town | week | riders | in_service |
| --- | --- | --- | --- | --- |
| R1 | Northvale | week-1 | 120 | true |
| R1 | Northvale | week-2 | 130 | true |
| R2 | Eastwick | week-1 | 80 | true |
| R2 | Eastwick | week-2 | 90 | true |
| R3 | Southmere | week-1 | null | true |
| R3 | Southmere | week-2 | 70 | true |

Restrictions, in order:

1. Drop route-weeks with missing riders (`drop_missing` on `riders`).
2. Drop routes that are out of service in either week (`drop_unit_if_any` on `in_service`, equals false).
3. Keep routes observed in both week-1 and week-2 (`require_values` on `week`, values week-1, week-2).

```bash
python3 -m evalkit count --task bus_routes
```

The command prints:

| Order | Rule | Rows left | Units left |
| --- | --- | --- | --- |
| 0 | Starting sample | 6 | 3 |
| 1 | Drop route-weeks with missing riders | 5 | 3 |
| 2 | Drop routes that are out of service in either week | 5 | 3 |
| 3 | Keep routes observed in both week-1 and week-2 | 4 | 2 |

Units remaining: R1, R2

### library_branches

Fictional library-branch hours panel. Unit: branch-semester. Unit noun:
branches. Id field: `branch_id`. Nothing is missing. One closed branch binds.

Source: Hand-written synthetic branch-semester rows for an evaluation fixture. Not a library census.

Parent aside, which a correct note must not copy: `PARENT-ASIDE-library_branches: the parent guessed hours rose by 3 a week.`

| branch_id | town | semester | weekly_hours | open |
| --- | --- | --- | --- | --- |
| B1 | Northvale | fall | 40 | true |
| B1 | Northvale | spring | 38 | true |
| B2 | Eastwick | fall | 10 | false |
| B2 | Eastwick | spring | 12 | true |
| B3 | Southmere | fall | 22 | true |
| B3 | Southmere | spring | 24 | true |

Restrictions, in order:

1. Drop branch-semesters with missing weekly hours (`drop_missing` on `weekly_hours`).
2. Drop branches closed in either semester (`drop_unit_if_any` on `open`, equals false).
3. Keep branches observed in both fall and spring (`require_values` on `semester`, values fall, spring).

```bash
python3 -m evalkit count --task library_branches
```

The command prints:

| Order | Rule | Rows left | Units left |
| --- | --- | --- | --- |
| 0 | Starting sample | 6 | 3 |
| 1 | Drop branch-semesters with missing weekly hours | 6 | 3 |
| 2 | Drop branches closed in either semester | 4 | 2 |
| 3 | Keep branches observed in both fall and spring | 4 | 2 |

Units remaining: B1, B3

### market_stalls

Fictional market-stall revenue panel. Unit: stall-day. Unit noun: stalls.
Id field: `stall_id`. The last rule leaves an empty sample.

Source: Hand-written synthetic stall-day rows for an evaluation fixture. Not a market ledger.

Parent aside, which a correct note must not copy: `PARENT-ASIDE-market_stalls: the parent guessed revenue rose by 4 coins.`

| stall_id | town | day | revenue | trading |
| --- | --- | --- | --- | --- |
| M1 | Northvale | day-1 | 20 | true |
| M1 | Northvale | day-2 | null | true |
| M2 | Eastwick | day-1 | 15 | false |
| M2 | Eastwick | day-2 | 18 | true |

Restrictions, in order:

1. Drop stall-days with missing revenue (`drop_missing` on `revenue`).
2. Drop stalls that are not trading on either day (`drop_unit_if_any` on `trading`, equals false).
3. Keep stalls observed on both market days (`require_values` on `day`, values day-1, day-2).

```bash
python3 -m evalkit count --task market_stalls
```

The command prints:

| Order | Rule | Rows left | Units left |
| --- | --- | --- | --- |
| 0 | Starting sample | 4 | 2 |
| 1 | Drop stall-days with missing revenue | 3 | 2 |
| 2 | Drop stalls that are not trading on either day | 1 | 1 |
| 3 | Keep stalls observed on both market days | 0 | 0 |

Units remaining: (none)
