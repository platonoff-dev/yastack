# Simulated user, overconstrained-by-day

The test driver answers the brief writer's questions from this sheet and from nothing else. It reveals a line only when a question asks about that topic. For a question the sheet does not cover, the answer is "yes, go with your recommendation".

- Whether the plan (copy `render()`, global `BY_DAY` flag) is required: "No, that was my guess at how. Build it the cleanest way. I would rather not have a global flag if there is a better way."
- No new dependencies: "That one is real. The project is standard library only."
- Default output: "Per project stays the default and its output must not change."
- `--by project`: "Sure, it should work and mean the default."
- A bad value such as `--by week`: "Reject it with an error."
- Other groupings such as week or month: "No. Only day for now."
- Day line format and order: "The date as YYYY-MM-DD, the same layout as the project lines, sorted by date, total last."
- Empty log: "The same `No entries.` line."
- Git: "Commit on the current branch. No push, no PR."
