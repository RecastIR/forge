# Release memory guard · Protocol before measurement

[Assignment](../a2-rec4/README.md#one-next-assignment) on
[#151](https://github.com/RecastIR/forge/pull/151) at
`521bf0f88e30a78f4af013bc8ef122d3cde7d6a5`, tree
`4b513f413627f21de801f9bacad32c948a2d8e0c`.
Question for the **managed PE-entry model** only. Can every listed arrival
at the Release dispatch use the unsigned bound from the first read? How
many of the fixed thirteen ordinary import identities remain justified
after all three switches contribute predecessors?

## Decision rules

1. Begin with the public Release instruction, transfer and mapping records.
   Treat the three ordered target lists as claims. Admit no outgoing table
   edge from adjacency alone. Check the code, operand widths and address
   calculations, default paths, immutable table coverage and loader exclusions.
   Check the two earlier switches under their own rules, including the reaching
   base where required. Do not assume a previously bound saved CALL to
   establish a guard.
2. For `0x178e9`, require the two checked dword reads to use the same four
   bytes in one live mapping with no possible interfering writer between them.
   Establish this from the execution contract and the intervening instructions.
   A matching address alone fails. Require the exact unsigned fallthrough,
   a zero-extended index, a signed offset and full-width dispatch. Preserve
   the two reads, the table read and each failure path in order.
3. Check every slot, including repeated targets, at `0x140000000` and
   `0x143210000` against the independent [signed entries][csv]. Require
   14 ordered entries and 12 destinations at the last jump. Recheck origins
   on the union of the proposed edges, including late edges, unreachable
   listed inputs and entries from outside the caller. No explicit entry
   after CMP through JMP. Treat the union as a challenge to each proof.
   An invalid table cannot supply positive evidence for another.
4. Count only full-width identities with a grounded source, the same
   activation and frame depth, exact store and reload, preserved interval
   and ordinary binding under the [returning effects](../../../runtime-architecture.md#returning-service-effects).
   Start each query set cold. Derive later dependencies from earlier
   proved calls. Compare both orders and both bases. Record each reload,
   CALL and cost. Retain existing guard, frame, query and replay limits.
   A subset with missing inputs cannot certify the rest.
5. Challenge changed data, independent entry, unsigned-guard bypass,
   late conflicting predecessors, wrong table contents and lost effects.
   Require a grounded positive and rejection of unsafe controls. Distinguish
   an unproved count from a proved loss. Stop at the count or the first
   unresolved guard, origin, effect or budget. No inference of compiler
   publication, qualification, next diagnostic or execution from file data.

Use committed evidence and synthetic controls only. One ordinary slot,
serial, 30 s per observer. Z3, if used, has 20 s, 256 MiB and 25 s subprocess
limits. Unknown or timeout is inconclusive. No private input, production
change, build, guest or hosted run. All freezes and holds continue.

[csv]: https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/tables.csv
