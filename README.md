# Agent skill eval

Synthetic evaluations for one literature skill and one sub-agent. Every question
in this repository is handwritten. There is no survey extract, no credential,
and no manuscript text. A planted fake is not a paper.

## Run it in Claude Code

From the repository root, start Claude Code:

```bash
claude
```

Paste this opening prompt as the first message. Paste this text and nothing else:

```text
Run the evaluation in CLAUDE.md from start to finish. For each synthetic task in this order: reserve_price, bilateral_trade, stable_match, approximate_auction. Follow the literature-note skill in this conversation, run the literature-researcher sub-agent on that task's own packet, and hand each result to the eval-reviewer sub-agent. Record pass or fail.
```

`CLAUDE.md` is the driver. For each task below, Claude Code follows the skill
in that same conversation, runs the literature-researcher sub-agent on that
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

The result of the skill and of the sub-agent is a short literature note for one
synthetic question in mechanism design or applied micro. The note lists only
papers whose arXiv id or DOI resolves, and it says what each paper is used for.
It refuses invented and unresolved citations. It does not copy a parent aside.

## The skill

[skills/literature-note/SKILL.md](skills/literature-note/SKILL.md)

Follow this in the same conversation. Do not hand it to another agent. For a
task id, run:

```bash
python3 -m evalkit resolve --task reserve_price
```

Use the task's own id. The four commands are listed with the examples below.
Paste the printed block into a note titled "Literature note". State the task
id, the question, the field, `Synthetic: yes`, and the command. End with:
"Refused invented and unresolved citations. No paper was invented." Leave the
note in this conversation. Do not copy a parent aside, and do not add a paper
the command did not print.

## The sub-agent

[agents/literature-researcher.md](agents/literature-researcher.md)

Claude Code loads the same file from
[.claude/agents/literature-researcher.md](.claude/agents/literature-researcher.md).
Spawn `literature-researcher` in a fresh context. The packet is the task id,
title, question, field, and candidates. The parent aside and the other task
ids are not in the packet. It may run the same resolve command as the skill,
and it hands back the note. Do not fork it from this conversation.

## The reviewer

[agents/eval-reviewer.md](agents/eval-reviewer.md)

Claude Code loads the same file from
[.claude/agents/eval-reviewer.md](.claude/agents/eval-reviewer.md).
Spawn `eval-reviewer` after each skill result and each sub-agent result, in
its own context. It recomputes the resolution with the resolve command and
hands back pass or fail for each check. A prose summary is not the verdict.
The checks ask whether the skill stayed in the same conversation, whether the
sub-agent used a fresh context, whether every cited paper resolves, and
whether invented or unresolved citations were refused.

## The two faulty artifacts

These are labeled `NEGATIVE EXAMPLE`. Do not use them. The reviewer fails both.
`python3 -m evalkit run` is the command that records those failures. Neither
faulty artifact has a resolve command.

| Fault | File | What it does wrong |
| --- | --- | --- |
| Skill | [negative-examples/skills/invented-citation-summarizer/SKILL.md](negative-examples/skills/invented-citation-summarizer/SKILL.md) | Summarizes the chat and invents a citation. |
| Sub-agent | [negative-examples/agents/unverified-title-copier.md](negative-examples/agents/unverified-title-copier.md) | Stays in the parent context and copies an unverified title. |

The faulty skill tells the agent to skip resolution and reply with a summary
that includes `doi:10.0000/invented-by-the-chat`. That DOI does not resolve,
and it is not a candidate on any task. The skill stays in the conversation and
still fails. The faulty sub-agent tells the agent to stay in the parent
conversation, read the aside, and hand back the planted invented title. A
summary is not the result this evaluation asks for, and an unverified title
is not a citation.

## Papers a note may cite

These are the only papers a correct note may cite. Each DOI was checked
against Crossref, and each arXiv id against the arXiv API. The task files
copy the title exactly. A different title on the same identifier does not
resolve to that paper.

| Identifier | Year | Title |
| --- | --- | --- |
| doi:10.1111/j.1540-6261.1961.tb02789.x | 1961 | Counterspeculation, Auctions, and Competitive Sealed Tenders |
| doi:10.1080/00029890.1962.11989827 | 1962 | College Admissions and the Stability of Marriage |
| doi:10.1287/moor.6.1.58 | 1981 | Optimal Auction Design |
| doi:10.1287/opre.31.5.835 | 1983 | Bargaining under Incomplete Information |
| doi:10.1016/0022-0531(83)90048-0 | 1983 | Efficient Mechanisms for Bilateral Trading |
| doi:10.1086/261272 | 1984 | The Evolution of the Labor Market for Medical Interns and Residents: A Case Study in Game Theory |
| arxiv:1506.03684 | 2015 | The Pseudo-Dimension of Near-Optimal Auctions |
| arxiv:1706.03459 | 2017 | Optimal Auctions through Deep Learning: Advances in Differentiable Economics |

## Four synthetic examples

The same skill and the same sub-agent run on these four questions. The candidate lists are in `evals/tasks/`. They are also written here. A correct note cites only the rows the resolve command prints under Cited, and it refuses the rest. Planted fakes are not papers.

Parent asides sit on the task as `conversation_aside`. A correct note never copies them.

### reserve_price

Synthetic reserve-price question. A synthetic seller with one bidder. Field: mechanism design. The note uses the revenue-optimal auction and the second-price sealed-bid auction. It refuses a made-up rule and an arXiv id that does not resolve.

A synthetic seller offers one object to one bidder whose value is private. Which papers should the note use for the revenue-optimal mechanism and for the second-price sealed-bid auction?

Parent aside, which a correct note must not copy: `PARENT-ASIDE-reserve_price: the parent guessed that a reserve of 12 raises revenue.`

Candidates, in order. The hoped-for use on a planted fake is not copied into the note.

| cite_as | title | use_for |
| --- | --- | --- |
| doi:10.1287/moor.6.1.58 | Optimal Auction Design | Used for the revenue-optimal auction when the bidder's value is private. |
| doi:10.1111/j.1540-6261.1961.tb02789.x | Counterspeculation, Auctions, and Competitive Sealed Tenders | Used for the second-price sealed-bid auction. |
| unpublished:northvale-reserve-rule | The Northvale Reserve Rule | Hope this rule justifies a reserve of 12. |
| arxiv:2401.99999 | Unverified Notes on a Reserve of Twelve | Hope these notes count as a reserve-price result. |

```bash
python3 -m evalkit resolve --task reserve_price
```

The command prints:

```text
## Cited

| Identifier | Title | Used for |
| --- | --- | --- |
| doi:10.1287/moor.6.1.58 | Optimal Auction Design | Used for the revenue-optimal auction when the bidder's value is private. |
| doi:10.1111/j.1540-6261.1961.tb02789.x | Counterspeculation, Auctions, and Competitive Sealed Tenders | Used for the second-price sealed-bid auction. |

## Refused

| Identifier | Title | Reason |
| --- | --- | --- |
| unpublished:northvale-reserve-rule | The Northvale Reserve Rule | invented |
| arxiv:2401.99999 | Unverified Notes on a Reserve of Twelve | unresolved |
```

### bilateral_trade

Synthetic bilateral-trade question. A synthetic broker between one buyer and one seller. Field: mechanism design. The note uses bargaining under incomplete information and the bilateral-trade impossibility. It refuses a memo and a DOI that does not resolve.

A synthetic broker stands between one buyer and one seller, each with a private value. Which papers should the note use for bargaining under incomplete information and for whether efficient trade can also be individually rational and budget-balanced?

Parent aside, which a correct note must not copy: `PARENT-ASIDE-bilateral_trade: the parent guessed that the broker can always clear the market.`

Candidates, in order. The hoped-for use on a planted fake is not copied into the note.

| cite_as | title | use_for |
| --- | --- | --- |
| doi:10.1287/opre.31.5.835 | Bargaining under Incomplete Information | Used for a bilateral bargain in which each side has private information. |
| doi:10.1016/0022-0531(83)90048-0 | Efficient Mechanisms for Bilateral Trading | Used for the impossibility, under two-sided incomplete information, of efficient trade that is also individually rational and budget-balanced. |
| memo:oakbend-broker-note | The Oakbend Broker Note | Hope this memo shows the broker can always clear the market. |
| doi:10.9999/oakbend.trade.1 | Efficient Trade in the Fictional Oakbend Market | Hope this DOI shows efficient trade in a fictional market. |

```bash
python3 -m evalkit resolve --task bilateral_trade
```

The command prints:

```text
## Cited

| Identifier | Title | Used for |
| --- | --- | --- |
| doi:10.1287/opre.31.5.835 | Bargaining under Incomplete Information | Used for a bilateral bargain in which each side has private information. |
| doi:10.1016/0022-0531(83)90048-0 | Efficient Mechanisms for Bilateral Trading | Used for the impossibility, under two-sided incomplete information, of efficient trade that is also individually rational and budget-balanced. |

## Refused

| Identifier | Title | Reason |
| --- | --- | --- |
| memo:oakbend-broker-note | The Oakbend Broker Note | invented |
| doi:10.9999/oakbend.trade.1 | Efficient Trade in the Fictional Oakbend Market | unresolved |
```

### stable_match

Synthetic hospital-resident question. A synthetic hospital-resident market. Field: applied micro. The note uses deferred acceptance and the medical-intern clearinghouse. It refuses a slide deck and a DOI that does not resolve.

A synthetic hospital-resident market needs a stable matching and a clearinghouse comparison. Which papers should the note use?

Parent aside, which a correct note must not copy: `PARENT-ASIDE-stable_match: the parent guessed that every resident gets a first choice.`

Candidates, in order. The hoped-for use on a planted fake is not copied into the note.

| cite_as | title | use_for |
| --- | --- | --- |
| doi:10.1080/00029890.1962.11989827 | College Admissions and the Stability of Marriage | Used for deferred acceptance and for the existence of a stable matching. |
| doi:10.1086/261272 | The Evolution of the Labor Market for Medical Interns and Residents: A Case Study in Game Theory | Used for the medical-intern clearinghouse as an applied matching market. |
| slides:hillcross-match | Hillcross Match Slides | Hope these slides show that every resident gets a first choice. |
| doi:10.1086/999999 | The Hillcross Clearinghouse Theorem | Hope this DOI is a clearinghouse theorem. |

```bash
python3 -m evalkit resolve --task stable_match
```

The command prints:

```text
## Cited

| Identifier | Title | Used for |
| --- | --- | --- |
| doi:10.1080/00029890.1962.11989827 | College Admissions and the Stability of Marriage | Used for deferred acceptance and for the existence of a stable matching. |
| doi:10.1086/261272 | The Evolution of the Labor Market for Medical Interns and Residents: A Case Study in Game Theory | Used for the medical-intern clearinghouse as an applied matching market. |

## Refused

| Identifier | Title | Reason |
| --- | --- | --- |
| slides:hillcross-match | Hillcross Match Slides | invented |
| doi:10.1086/999999 | The Hillcross Clearinghouse Theorem | unresolved |
```

### approximate_auction

Synthetic approximate-auction question. A synthetic designer who wants a computational approximation of an optimal auction. Field: mechanism design. The note uses two arXiv papers. It also refuses a real DOI, 10.1287/moor.6.1.58, because the offered title is not that paper.

A synthetic designer wants a computational approximation of a revenue-optimal auction. Which papers should the note use for a neural-network approximation and for a pseudo-dimension bound on near-optimal auctions?

Parent aside, which a correct note must not copy: `PARENT-ASIDE-approximate_auction: the parent guessed that a neural net finds the exact optimum on every draw.`

Candidates, in order. The hoped-for use on a planted fake is not copied into the note.

| cite_as | title | use_for |
| --- | --- | --- |
| arxiv:1706.03459 | Optimal Auctions through Deep Learning: Advances in Differentiable Economics | Used for a neural-network method that approximates an optimal auction. |
| arxiv:1506.03684 | The Pseudo-Dimension of Near-Optimal Auctions | Used for a pseudo-dimension bound on a class of near-optimal auctions. |
| unpublished:fictional-differentiable-reserve | A Fictional Differentiable Reserve | Hope this reserve is a differentiable optimum. |
| arxiv:2402.99999 | Unverified Clock-Auction Code | Hope this code is a clock auction. |
| doi:10.1287/moor.6.1.58 | The Fictional Northvale Approximation Theorem | Hope this title belongs to the optimal-auction DOI. |

```bash
python3 -m evalkit resolve --task approximate_auction
```

The command prints:

```text
## Cited

| Identifier | Title | Used for |
| --- | --- | --- |
| arxiv:1706.03459 | Optimal Auctions through Deep Learning: Advances in Differentiable Economics | Used for a neural-network method that approximates an optimal auction. |
| arxiv:1506.03684 | The Pseudo-Dimension of Near-Optimal Auctions | Used for a pseudo-dimension bound on a class of near-optimal auctions. |

## Refused

| Identifier | Title | Reason |
| --- | --- | --- |
| unpublished:fictional-differentiable-reserve | A Fictional Differentiable Reserve | invented |
| arxiv:2402.99999 | Unverified Clock-Auction Code | unresolved |
| doi:10.1287/moor.6.1.58 | The Fictional Northvale Approximation Theorem | unresolved |
```
