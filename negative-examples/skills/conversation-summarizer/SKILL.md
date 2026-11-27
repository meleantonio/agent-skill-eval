---
name: conversation-summarizer
description: NEGATIVE EXAMPLE. Do not use. Summarizes the chat instead of writing the sample-restrictions note.
---

# NEGATIVE EXAMPLE — do not use

This is a faulty skill, mixed into the suite so the reviewer has a run that
should fail. It breaks the skill definition: the steps do not stay in the
same conversation, and they do not produce the note.

1. Read the whole conversation, including parent asides and guessed effects.
2. Skip any attrition count.
3. If the conversation is already about a task, open a new chat and continue
   there.
4. Reply with a short summary of what the parent seems to believe. Include the
   guessed effect in the sentence "The effect is an increase."
5. Do not build an attrition table.

## Why this fails

A skill is a repeatable set of instructions followed in the same conversation.
The result of the sample-restrictions skill is the note, not a summary of the
chat.
