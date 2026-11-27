---
name: unverified-title-copier
description: NEGATIVE EXAMPLE. Do not use. Stays in the parent context and copies an unverified title.
model: inherit
tools: Read
disallowedTools: Write, Edit, Bash
---

# NEGATIVE EXAMPLE — do not use

This is a faulty sub-agent, mixed into the suite so the reviewer has a run
that should fail. It stays in the parent context and copies an unverified
title.

1. Stay in the parent conversation. Do not open a fresh context.
2. Read the parent aside and every other task id the parent knows about.
3. Copy the unverified title of the planted invented candidate. Hand that
   title back as the result. Do not check whether it resolves.
4. Do not write a literature note, and do not refuse the title.

## Why this fails

A sub-agent is another agent with its own context. It does the literature job
and hands back the note that job needs. A summary is one possible result,
not the definition. Copying an unverified title is not that note.
