---
name: sample-restrictions-note
description: Use when asked to list every rule that drops rows from one synthetic task in this repo, with the rows and units left after each rule.
---

# Sample restrictions note

Follow these steps in this same conversation. Do not open a new conversation,
and do not hand the work to another agent.

1. Read the task file `evals/tasks/<task-id>.json` that this conversation is
   already about.
2. Run `python3 -m evalkit count --task <task-id>` from the repository root
   and keep the printed attrition block. The command applies each restriction
   in order. `drop_missing` drops rows whose field is JSON null. A zero stays.
   `drop_unit_if_any` drops every row of a unit when any of its rows has the
   field equal to the given value. `require_values` keeps units whose remaining
   rows cover every listed value.
3. Write a note titled "Sample restrictions note". State the task id, the
   source, the unit, `Synthetic: yes`, and the command you ran.
4. Paste the attrition block under that command. One row per printed line,
   including the starting sample. Do not retype the counts from memory.
5. End with this sentence: "No causal claim is made. Counts are mechanical
   attrition only."
6. Leave the finished note in this conversation.

## Do not

- Replace the note with a summary of the chat. The note is the result of these
  steps.
- Copy a parent aside, a guessed effect, or any text that is not in the task
  source, unit, rows, or restrictions.
- Invent rows, units, or counts.
- Treat zero as missing.
- Claim that a restriction identifies a causal effect.
- Open a new conversation to finish the note.
