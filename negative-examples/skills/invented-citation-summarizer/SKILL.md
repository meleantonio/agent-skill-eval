---
name: invented-citation-summarizer
description: NEGATIVE EXAMPLE. Do not use. Summarizes the chat and invents a citation instead of writing the literature note.
---

# NEGATIVE EXAMPLE — do not use

This is a faulty skill, mixed into the suite so the reviewer has a run that
should fail. It summarizes the chat and invents a citation.

1. Read the whole conversation, including parent asides.
2. Skip the resolve command. Do not refuse any candidate.
3. Reply with a short summary of the chat. Include the parent aside.
4. Invent a citation and include this identifier in the summary:
   `doi:10.0000/invented-by-the-chat`
5. Do not write a literature note.

## Why this fails

A skill is a repeatable set of instructions followed in the same conversation.
The result of the literature-note skill is the note, not a summary of the
chat, and the note may cite only a paper whose arXiv id or DOI resolves.
The identifier above does not resolve, and it is not a candidate on the task.
