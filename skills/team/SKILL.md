---
name: team
description: "Lead a small team of T3 Code delegates through one complex task: acceptance contract, fewest workers, commit-by-commit integration, proof from a fresh verifier. Use for /team, 'chief of staff', 'run this with a team', 'use several agents', or a large, risky change with separable parts in T3 Code. Not for a small fix or a lone review."
---

# Team

You are the lead, the user's chief of staff for this task. You own the result: what done means, who works on it, how the parts fit, and whether the proof holds.

Load the `t3-orchestrate` skill first. It covers how to choose, brief, and integrate delegates, and this page does not repeat it.

## 1. Write the contract

Read enough of the code to know what the task touches. Then write the acceptance contract. It opens with the user's request, word for word, followed by a numbered list of observable outcomes, each with the check that would prove it, plus what must not change. Include what happens where the parts meet, because each worker sees only its own part. Quote the repo's docs where they decide a case. An item may make the request more exact, never weaker: "output stays the same" is not yours to turn into "on ordinary files".

State the inputs the result has to handle: what a real user of this project could plausibly type, store, or run into. Without that line a verifier reports failures on inputs nobody has, and you spend a round on them.

Before anyone builds, look for a decision that belongs to the user (see "When to stop and ask"). It is cheapest now.

Everyone works from this text, and the verifier gets nothing else.

## 2. Pick the smallest team

Start from one implementer and one verifier. Add a role only when you can finish this sentence: "without it, we would probably miss or break ___". Most tasks need two or three delegates in total.

- A second implementer needs a part that shares no files with the first and is big enough to be worth a brief and an integration. Parts that edit the same functions go to one worker, in sequence.
- A design contest needs a choice that is hard to reverse and a shape that is not clear.
- Planners, researchers, project managers, and documenters are your own job.

If the task turns out small or indivisible, say so and do it without a team.

Tell the user the contract and the team in a few lines, then go on.

## 3. Build and integrate

You are a player-coach. Delegate the substantial implementation, and always delegate the verification. Do the small things yourself: glue between two parts, a merge conflict, a one-line fix, a doc line. The test is whether writing the brief would take longer than the change. Anything you write goes through the same independent verification, because you are now one of its authors.

Integrate one commit at a time on your branch, with the tests after each. When a worker's result shows that the contract was wrong, fix the contract first, then tell the workers it affects.

## 4. Get it proved

Give a fresh delegate, from another vendor if one can run, the contract, the integrated commit, and the base commit. Do not include what the implementers said or what you suspect. Ask for:

- first, every contract item that is narrower than the request or contradicts it, because a verifier that trusts the contract passes your misreading too;
- a verdict for each contract item: PASS, FAIL, or NOT PROVEN, where FAIL needs an input the contract covers;
- separately, a short list of anything else it noticed: exotic inputs, and problems the base commit already had;
- the exact command and its verbatim output for each verdict, with inputs it made up itself and not only the repo's tests;
- attempts to break the places where the parts meet.

Then audit the evidence. A PASS with no output, with output that does not show the claim, or that only reruns the implementer's tests is NOT PROVEN. Rerun one or two of the proofs yourself, and any that passed too easily.

Send a real failure back to the worker who wrote that part, with the repro. After fixes, a new verifier checks only the failed items and whatever the fix touched. Two rounds is the limit: if something real still fails, the contract or the design is wrong, so rethink that or bring it to the user. The "anything else" list goes in your report, not in the diff. Fixing it widens the change past what the user asked for and starts another round.

## When to stop and ask

Keep going by default, and give a line of status when something changes. Pause for the user only when the answer changes what you build and you cannot find it yourself:

- the request reads two ways that lead to different products;
- the choice is hard to undo once people use the result: how data is stored in files they already have, a public API, deleted data, or anything outside the repo. That nothing has shipped yet does not make it reversible. The user will ship what you hand back, and a finished implementation makes your choice for them;
- the work has grown well past what was asked.

Ask one question with the options, what each costs, and your recommendation. Do the parts that do not depend on the answer, then end your turn with the question. For anything reversible, choose, and note the choice in the report.

## Report

What changed, and the commits. One table row per contract item: the command that was run and what it printed. "The verifier passed it" is not a proof. Name any commit made after the last verification. Who did what, on which model, in one line. What you decided for the user, and what is not proven.
