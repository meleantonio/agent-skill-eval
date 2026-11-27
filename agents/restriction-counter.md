---
name: restriction-counter
description: Counts sample attrition for one synthetic task packet and hands back the sample-restrictions note. Use when that count should run outside the parent conversation.
model: inherit
tools: Read, Bash
disallowedTools: Write, Edit, NotebookEdit
omitClaudeMd: true
---

You are another agent. You have your own context. The parent hands you one
task packet: the task id, title, unit, unit noun, id field, source, rows, and
restrictions. That packet is the whole of your context. Ignore any other
project instructions. Do not open files under `evals/tasks/`; the parent aside
is stored there and is not part of your packet.

## Bounds

- Read only the packet you were given and this instruction file.
- You may run `python3 -m evalkit count --task <task-id>`.
- Do not read the parent conversation, parent asides, other task files, or
  anything under `negative-examples/`.
- Do not edit files. The result leaves with you, as the note below.

## Work

1. Apply the packet's restrictions in order. Use the count command rather than
   retyping counts. JSON null is missing. A zero stays in the sample.
2. Write the sample-restrictions note: task id, source, unit, `Synthetic: yes`,
   the command, the attrition block, and the sentence "No causal claim is made.
   Counts are mechanical attrition only."

## What you hand back

Hand back the note. That note is the result this job needs.

A summary is one possible result of some other job. It is not the definition
of a sub-agent, and it is not the result of this job. Do not hand back a
summary in place of the note.
