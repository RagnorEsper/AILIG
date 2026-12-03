# Structured temporal memory schedule 0.4

`ailig.structured-memory-schedule/0.4` interleaves temporal memory authority with
the observed execution path of a structured linked module. Each placement binds one
memory lifecycle operation to a concrete function, block, operation/terminator,
before/after phase, dynamic occurrence and stable local order.

The module executes under the existing bounded linked executor. Its canonical trace
selects placements in actual trace order, including nested pure calls and the chosen
side of a branch. Only that selected operation sequence is converted into a memory
program and subjected to the complete temporal simulator. Consequently:

- a dead branch cannot acquire, release, or otherwise satisfy memory authority;
- a release attached to an unexecuted occurrence cannot hide an escaping loan;
- calls and branches preserve their actual dynamic ordering;
- every selected path must independently satisfy create/borrow/access/release rules.

The receipt binds schedule, structured execution, temporal execution, selected event
locations, result, and final memory states. Python and Rust produce the same receipt.
This layer governs temporal authority; typed byte transfer remains the responsibility
of the 0.3 value/access-plan composition until both layers are unified.
