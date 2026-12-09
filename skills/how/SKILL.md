---
name: how
description: "Explain how code works: walkthroughs, runtime flow, where code should live. Use for 'how does X work' or 'where should this live' (use why for motivation)."
---

# How

Explore the codebase to answer "how does X work?" questions.

If the scope is ambiguous, state your interpretation and explore. The user can redirect.

## 1. Explain

For a question about one file or function, read it and answer directly. Otherwise spawn one general-purpose subagent that explores and explains in one pass. Give it the user's question and this brief:

> You are writing an architectural explanation for a senior engineer. Explore the codebase and write an explanation that a senior engineer unfamiliar with this area could read and walk away with a solid mental model. They should understand the architecture well enough to start working in it confidently. Cite the file and function behind each claim as `path:line`. Treat this as a read-only investigation. Do not edit files or run state-changing commands.

## 2. Present

Present the subagent's output. Light edits for clarity or context from the conversation are fine. Do not substantially rewrite it.
