# Outcome-Oriented Execution

In a planned rewrite or migration, converge on the target end state instead of preserving smooth intermediate states.

**Why:** Keeping every intermediate step fully stable creates compatibility code that becomes long-lived debt.

- **Migrate callers, then delete.** When a new internal API replaces an old one, migrate every caller and delete the old API in the same wave. No shims, no parallel old and new paths. Update tests to assert the new contract, and delete tests that only pinned the old implementation.
- **Breakage only inside a phase.** Declare the phase boundaries up front. Code may be broken between them, never at them. Each phase still ends green, per the [Sequence Work into Verifiable Units](sequence-verifiable-units.md) principle.
- Keep high-signal checks on the areas you touch while migrating, and run full static and runtime verification at the end.

**Applies when** no external user depends on backward compatibility and the project can absorb a coordinated breaking change. A public API needs a deprecation path instead.
