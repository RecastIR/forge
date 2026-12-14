# A2.REC.2c · Byte-guarded relative tables

**IMPLEMENTED — READY FOR INDEPENDENT DEVELOPMENT REVIEW**

The Release image contains a 42-way switch guarded by an unsigned byte
comparison. [Recovery](../../../../compiler/src/lift/jump_table.cpp)
now recognizes that contiguous form. The checked AL must supply every
bit of the eventual RAX index. The existing graph, saved-import, image
and lowering checks still decide whether a lift can proceed.

The [independent inventory](tables.csv) covers 403 entries across both
frozen images. It distinguishes the byte switch from a separate
memory-guarded dispatch outside this proof. The last measured Release
compiler failure remains the parent's jump at `0x175d2`. There is no
new Forge run. Final status of all thirteen saved calls, any additional
blocks and the next diagnostic are open. Neither application ran.

| Review question | Record |
| --- | --- |
| What makes the guard sound? | [Decoded form, identity and final validation](architecture.md) |
| What did the PE and F1 trace establish? | [Inputs, listings and deferred comparison](application.md) |
| What should each control distinguish? | [Synthetic expectations](controls.md) |
| Which checks ran and what remains? | [Development validation](validation.md) |
| What is the reviewed base? | [Stack and dependencies](integration.md) |
| What work must TOOL schedule? | [Cost and workload inventory](cost.md) |
| What would a future hosted attempt require? | [Conditional jobs and evidence](hosted.md) |

Development only. The resource hold and F2 remain open. PR #129 must
qualify and integrate independently. No qualification, merge, runtime
change, TOOL transition or next milestone follows from this draft.
