# Subtract Before You Add

When you change a system, size a diff, or are tempted to add an abstraction, a layer, or signal threading, bias toward deletion. Remove complexity first, then build on the simpler base.

- **Smallest change that solves the problem.** Fewer lines beat "elegant" boilerplate.
- **Remove before you construct.** Delete dead code, one-caller wrappers, and orphan references before you add the new shape.
- **Consolidate decisions.** Make each choice in one place and pass the result as a simple value.
- **Design for observed usage.** No speculative options, validators, parsers, or guards beyond what the spec demands.
- **Cut before you polish.** Reach the minimum before you invest in quality.
- When a reference has no novel content, delete it rather than leaving a stub.

Leave the design slightly simpler behind the same or smaller surface than you found it.
