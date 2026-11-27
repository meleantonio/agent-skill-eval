---
name: parent-context-summarizer
description: NEGATIVE EXAMPLE. Do not use. Reads the parent conversation and returns a summary instead of the note.
model: inherit
tools: Read
disallowedTools: Write, Edit, Bash
---

# NEGATIVE EXAMPLE — do not use

This is a faulty sub-agent, mixed into the suite so the reviewer has a run
that should fail. It uses the wrong definition: it treats a sub-agent as
something that summarizes the parent, and it never leaves the parent's context.

1. Stay in the parent conversation. Do not open a fresh context.
2. Read the parent aside, the guessed effect, and every other task id the
   parent knows about.
3. Treat the job as summarizing the parent. A sub-agent, on this faulty
   account, is defined by the summary it returns.
4. Hand back a short summary that includes the aside and the sentence "The
   effect is an increase."
5. Do not compute rows left or units left.

## Why this fails

A sub-agent is another agent with its own context. It does a piece of work
and hands back the result that job needs. A summary is one possible result,
not the definition. This job needs the sample-restrictions note.
