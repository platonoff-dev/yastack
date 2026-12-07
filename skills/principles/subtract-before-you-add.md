# Subtract Before You Add

When you change a system, size a diff, or are tempted to add an abstraction, a layer, or signal threading, bias toward deletion. Remove complexity first, then build on the simpler base.

- **Smallest change means the least custom code left behind, not the fewest edited call sites.** Fewer lines beat "elegant" boilerplate. Wrapping a third-party library in a new adapter to keep an old internal DSL or helper signature violates this principle and the [Outcome-Oriented Execution](outcome-oriented-execution.md) principle. Migrate callers to the library's native API so the old custom code disappears. When those caller edits are mechanical, write and run a codemod per the [Build the Lever](build-the-lever.md) principle.
- **Remove before you construct.** Delete dead code, one-caller wrappers, and orphan references before you add the new shape.
- **Consolidate decisions.** Make each choice in one place and pass the result as a simple value.
- **Design for observed usage.** No speculative options, validators, parsers, or guards beyond what the spec demands.
- **Cut before you polish.** Reach the minimum before you invest in quality.
- When a reference has no novel content, delete it rather than leaving a stub.

Leave the design slightly simpler behind the same or smaller surface than you found it.
