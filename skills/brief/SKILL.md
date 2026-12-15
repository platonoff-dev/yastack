---
name: brief
description: "Turn a rough ask into a brief: a single-use prompt that tells an agent what to reach, how to prove it, and what is off limits. Use for /brief, 'write a brief', or before filing an issue for an agent."
---

# Brief

A brief is the prompt an agent starts from. The agent has none of your context and reads every word as an order. A good brief does four things:

- The agent can tell done from not done, and can check it without asking.
- The decisions that only the user can make are made before work starts.
- The ask is the floor. The brief says where a better result is welcome.
- Every limit has a reason. A limit without one is usually the user's guess about the method, and it caps the result at that guess.

A brief fails in two ways. A thin brief makes the agent guess, and the user steers by hand later. A tight brief turns the user's guesses into orders, and the agent builds the user's design instead of the best one.

The brief is the deliverable. Do not start the work it describes. A brief is not a spec. Write no requirements, design, or task documents, and commit nothing.

A change with one obvious shape and one obvious check needs no brief. Say so, hand the ask back with its check added, and stop.

## 1. Ground

Read what the ask touches: the code, the docs, the issue, this conversation. When it is cheap, run the current behavior or reproduce the symptom, and keep the command and its output for the brief. A fact you can find by reading or running is yours to find. Never ask the user for one.

Then write, in two sentences, the goal and the problem behind it as you understand them. The restatement opens your first message to the user, because a wrong one costs the user one line to correct.

## 2. Find the room

The ask is the user's guess about what is possible. Work out how far a good result could go before you ask anything, because the answer decides what to ask and what to leave open.

- **Premise.** Does this work need to happen at all, every time, for all the input? Name what the ask takes for granted.
- **Bug.** The room is the class, not the instance. Search for the same mistake elsewhere: the pattern, the sibling functions, the other callers. Ask what would stop it from being written again.
- **Feature.** List what an expert's version handles beyond the ask. Depth makes the asked behavior correct, and a user of the ask would call its absence a bug: edge cases, failure modes, tests. Breadth adds what the ask did not name: a flag, an option, a format, an abstraction for a future caller.
- **Number.** A target such as "2x faster" is a floor. Estimate what the problem and the machine allow, and say how you got the estimate.
- **Pile of problems in one area.** Load the `zoom-out` skill first. The brief may need to ask for a different change.

Ask also what a top professional would check here that the ask does not mention, and what evidence other than the agent's own word would show the result is right.

## 3. Sort the limits

Find every "how" in the ask: a named function, a library, a file layout, an order of steps. Each one is a real constraint or a guess. A real constraint has a reason you can name: a rule of the repo, a contract something else depends on, a choice the user made on purpose. Keep it, with its reason. A guess goes into the brief as a starting idea, or it goes. When you cannot tell which it is, ask.

## 4. Interview

Ask the user only for decisions they own:

- What matters most when goals conflict.
- Where the edges are: which depth items are in, and which breadth items they want now, later, or never.
- What must not change, and why.
- What needs their go-ahead, when the task calls for something outside the repo's standing rules: a new dependency, a change to public behavior, anything that cannot be undone.
- Whether each unsorted limit from step 3 is a constraint or a guess.

Ask them in one numbered round, after the restatement. Give each question your recommended answer and its reason in one clause, worded so that "yes" accepts it. Put first the question whose answer changes the brief most. Stop at seven. A second round is only for questions that an answer opened. When no decision is open, skip the round and say so.

Do not ask about facts, about choices an experiment can settle, or about details the agent can decide and undo. A choice an experiment can settle goes into the brief as one: "prototype both and pick by measurement".

What the agent may do in git is such a fact. Take commit, push, and PR rules from the repo's instructions. Never write a permission or a ban into the brief that neither the user nor the repo gave.

When nobody can answer, take your recommended answers and list them in the brief as assumed.

## 5. Write

Write prose under these headings. Drop a heading that has nothing under it.

- **Goal.** What changes, for whom, and why it matters. The reason lets the agent decide the cases the brief did not foresee.
- **Context.** Only what the agent cannot find by looking: what was tried and ruled out, where the trap is. Point to files and commands by path. Do not paste code.
- **Done when.** Checks the agent can run: a command and the output it must print, a test that fails now and passes after, a number and how to measure it. Include what must still hold afterward.
- **Room.** Where to go past the ask: the bug class, the depth items, the estimate from step 2. Say that breadth items come back as one-line proposals, not built.
- **Limits.** Each with its reason. What must not change, what is out of scope, what needs the user's go-ahead.
- **Decided.** The user's answers from the interview, so the agent does not reopen them. Mark any that you assumed.
- **Open to you.** The choices left to the agent, the user's starting ideas labeled as ideas, and the forks to settle by experiment.
- **Report.** What to hand back: the evidence for each check, what the agent chose and why, the proposals.

Rules for the text:

- State goals and checks, not steps. Number steps only when the order itself is a requirement.
- Say what to do. A ban stays only as a limit with its reason.
- Use plain statements. Capitals and stacked "must" add no information, and they make the agent apply a rule too widely.
- Make the brief stand alone. Name each skill the agent should load and each file by path, because the reader starts with none of this session.
- Keep it as short as the cold read allows. Most briefs fit one screen.

## 6. Cold read

Give the brief, and nothing else from this session, to a fresh subagent with read access to the repo:

> Do not do this task. Read the brief and reply with: (1) what done means and the exact checks you would run, (2) your first three actions, (3) what is off limits, (4) where you may go past the ask, (5) every question you would need answered before starting, (6) every sentence that tells you how to build it instead of what to reach.

Fix the brief from the reply. A question is a hole. Answer it in the brief, or ask the user when the decision is theirs. A wrong restatement means a sentence reads two ways, so rewrite that sentence. A flagged "how" goes back through step 3. Run a second cold read only when the first one changed a line under **Done when** or **Limits**. When you cannot spawn a subagent, reread the brief as that reader and say that you did.

## Reply

The brief in one fenced block, ready to paste into an agent or an issue. Below the block: what the user decided, what you assumed, and what the cold read changed. File the issue or start an agent only on the user's go-ahead.
