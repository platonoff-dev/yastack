# Framework: ambition, and the walls behind it

Condensed from Addy Osmani, "Your Ambition is your Agent's Bottleneck" (2026-12-02).
Use it to classify tasks and to name weak points. Quote its ideas in the
report only where they explain a finding; don't lecture.

## Contents

1. Core claims
2. The ladder: how to classify a task
3. Prompt-quality signals
4. The three walls: verify, decide, kill
5. Signals to track
6. Moves that raise a rung
7. Prompts that push a plan

## 1. Core claims

- **The task you give sets the ceiling on what you learn about the agent.** If
  you only ask small, the agent looks "good for small stuff".
- **There are two underestimates to get past:** the person's and the model's. Models
  learned human timelines and human caution about scope.
- **Production is cheap; validated production is the goal.** Validation means
  three things: *verify* the work is right, *decide* whether it is worth
  shipping, *kill* it when it isn't.
- **Slop scales too.** Without a spec for "good", the model guesses.
- **Estimates recall the past.** "30 days instead of 90" is usually a 3x discount
  on a plan that assumes humans type the code. Divide by 30 and ask what would
  have to be true.
- **Speed is a property of the plan, not the people.**
- **Code is cheap, promises aren't.** Building to learn needs a metric and a
  kill date set before launch; building to keep needs maintenance budget.
- **Only add zeros as fast as your checks can keep up.**

## 2. The ladder: how to classify a task

Classify each *delegation* (a session where the person asked an agent to
produce or change something). Questions, explanations and lookups are not
delegations: count them separately as "Q&A" and do not call them small.

| Rung | What it looks like in a prompt | The bottleneck it hits |
| --- | --- | --- |
| **1x: manual-assist** | The person does the work and the agent types: "rename this", "fix this line", "run the tests", "commit". Many follow-ups that each name the next step. | The person's attention |
| **2x: same plan, faster** | One bounded task you'd give an intern: a bug, a single endpoint, one MR review, one doc. The plan is the same as before agents existed. | Code review and the person's turn-taking |
| **5x: goal, not steps** | A whole feature or migration is handed over with a goal, constraints and a definition of done; the agent plans and runs for a long stretch, maybe with subagents. | Verification: tests, CI and review capacity |
| **10x: the plan changed** | Work that only makes sense because building is cheap: clear 20–50 backlog items, 10 real prototypes instead of 1 wireframe debate, parallel agents/tickets running unattended (e.g. via an orchestrator), a quarter's work tried as a this-week experiment. | Deciding: which variants ship, coordination, review queues |
| **100x: different questions** | A new product or business line, prototyping the competitor that would replace you, turning a customer workaround or internal tool into a product. | Killing and judgment: what not to build |

Rules of thumb:

- Judge by what was *asked*, not by how big the codebase is.
- One prompt can cover several delegations. A long session of small
  follow-ups that each name the next step is still 1x–2x, however long it runs.
- Infrastructure that *enables* a higher rung (an orchestrator, a skill stack,
  a verification harness) is ambitious work on its own, but check whether it
  is then *used* at that rung. Building the factory and never running it at
  full speed is a known trap ("operating a warehouse").
- Most people are at 2x and believe they are at 10x. Say so plainly when the
  evidence shows it.

## 3. Prompt-quality signals

Look for these in delegation prompts; each one is a lever:

- **Goal stated** as an outcome, not as a list of steps.
- **Definition of done**: what is true when it is finished.
- **Check named**: a test, a command, a metric, a reviewer, a sandbox the
  agent can use to verify its own work.
- **Guardrails**: what not to touch, budgets, permissions.
- **Step-scripting** (a negative signal): the prompt dictates the procedure
  the agent could have planned itself.
- **Steering follow-ups** (negative when frequent): short corrections such as "no,
  do X", "also Y", "you forgot Z". They mean the goal or the check was missing
  from the first prompt.
- **Estimate language**: "quick", "just", "small", "for now", "simple" — and
  "in N weeks" plans that were never divided.

## 4. The three walls: verify, decide, kill

| Wall | Symptom in the evidence |
| --- | --- |
| **Verify** | Reverts, fix-ups, fix-titled commits right after feature commits, files churned by many commits (hotspots), tickets bounced back from review, the person re-reading all agent output by hand, "it broke" follow-ups. The opposite failure is the rubber stamp: agent MRs merged minutes after opening, in bursts, with no human note and nothing running them end to end. Approval outpaces proof, and a zero revert rate only means nothing has been exercised yet. |
| **Decide** | Issues filed faster than they're routed; human/discuss issues aging past a week; agent capacity idle while the backlog grows. Work done but not shipped: MRs/tickets idle in review, orchestrator tickets parked or Blocked waiting on the person, prototypes nobody chose between, sessions that end with "let me think". Lean name: *inventory*. |
| **Kill** | Experiments without a stated metric or kill date; features kept because they exist; long-running side projects with no keep/kill decision; nothing ever deleted. |

## 5. Signals to track (one per wall)

- **Revert rate** (verify). The slop meter; watch it first. If it is climbing
  while ambition grows, step down a rung and build the skipped checks.
- **Time from evidence to decision** (decide). Proxy: how long tickets/MRs sit
  in review or Blocked; how long parked agent questions wait for an answer.
- **Share of missed-threshold experiments killed on time** (kill). Usually
  unmeasurable at first. Its absence is the finding: no experiment had a
  threshold.

Plus the ambition signals: rung distribution of delegations, autonomous run
length per prompt (tool calls the agent made before the person spoke again),
and share of sessions that use parallel agents.

## 6. Moves that raise a rung

- **Divide by 30.** Take a real estimate, divide by 30, list what's in the way
  in three groups: *real constraints* (start them today), *assumed constraints*
  (process built for slow building: try without them), *missing verification*
  (build first).
- **Backlog sweep.** Sort the backlog by risk × how easy it is to verify. Hand the low-risk,
  easy-to-check items to agents in bulk (nightly), and spend judgment on the risky few.
- **Funnel, not debate.** When build time < meeting time, skip the meeting: 10
  real prototypes → dogfood a day → 5-user tests → small cohort → A/B.
- **Build to learn, with a kill date.** Metric and date before launch, flagged,
  small blast radius, killed by default; celebrate kills.
- **Replace yourself.** Prototype the AI-native competitor; turn workarounds
  and internal tools into product bets.
- **Give the agent the hands.** When the person runs the commands the agent
  dictates, grant scoped access (a budget, a resource prefix, a secrets scope) or
  move the step into CI, so the agent does the work and reports back.
- **Kill toil.** A chore typed three times becomes a script, a schedule or a
  morning digest.
- **Class-level tickets.** Group a batch of findings by root cause and file one
  ticket per class, with a guard (a lint or test) that fails on the old bug.
- **Decision batches.** An agent writes a memo for each waiting decision
  (options, a recommendation, the cost of checking it). The person decides them in
  one sitting, and the answers become agent-ready tickets.
- **IMPOSSIBLE.md.** Log failed attempts (task, prompt, context, failing check);
  rerun with each new model and a better check.
- **Pretend it's a superintelligence.** Give the bigger goal, guardrails,
  definition of done and a check. Don't script the steps.

## 7. Prompts that push a plan

Offer one or two of these, adapted to the person's actual project:

- "If this had to ship by tomorrow, what would have to be true? List what's
  blocking it and sort each item: real constraint, assumed constraint, or missing check."
- "What's the 10x version of this goal? What would we stop doing?"
- "What check would let you run this overnight without me reviewing every line?"
- "Build three different versions of this and tell me how you'd decide between them."
- "If a two-person startup with agents attacked this product, what would
  their first prototype be? Build it."
- "What did we decide was worth doing months ago and still haven't done?"
