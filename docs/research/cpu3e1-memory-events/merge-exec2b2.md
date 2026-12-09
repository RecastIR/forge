# CPU.3e.1 integration with accepted EXEC.2b.2

This merge resolves PR #91 against accepted main
`c6990416c64e3591a4068f0062ee7252fd0ab092` (EXEC.2b.2, PR #84). Its other parent is
the previously published CPU.3e.1 head
`e8e9d7de4a943efb98eef4bb3c0dabd08a04bd4b`.

The original [CPU.3e.1 validation](README.md), captures and source-publication
records remain unchanged. This note describes the subsequent merge checks; it
does not relabel the original 472-test run or establish native qualification.

## Resolution

The shared process test retains both managed memory capture and execution
retirement observation. The native action retains both `memory-events` and
`exec-retirement` artifacts. Incoming Windows/Wine retirement reference steps
and their conditions remain intact. No CI job or runner allocation was added.

The new unconditional import of `execution_observation.py` makes that module a
managed capture startup dependency. Current receipts therefore bind 31 sources.
The exact published pre-EXEC emitter continues to use its recorded 30-source
inventory; the pre-HOST inventory remains 26 sources. Historical receipts remain
readable without invented identities, and neither old scope can satisfy fresh
hosted qualification. New regression controls also reject schema downgrade and
verify that a committed edit to the new dependency requires reassessment.

Both parents' observer histories are retained unchanged: 94 objects from the
previous PR head and 118 from main, sharing 79 identical objects. Their union
contains 133 predecessors. Five managed v4 successors cover the combined source
identities, producing 138 retained objects and 18 active contracts. Each managed
successor binds 39 sources. The 13 accepted ordinary EXEC.2b.2 observers remain
active unchanged. Exact transitions from both immediate parents are recorded in
the existing baseline; all prior transition rows remain present.

The five families, 14 groups, 38 samples per configuration, 26 claims, 139
obligations and 18 named hosted requirements are unchanged. All original CPU
research files and evidence remain byte-identical to the previous PR head. In
particular, the original supplemental results remain 34/38 baseline and 38/38
O2, including the four original REP baseline mismatches. Compiler, runtime,
fixture, CMake test registration and native support sources equal accepted main.

## Focused merge validation

| Suite | Passed |
| --- | ---: |
| Qualification accounting and transitions | 76 |
| Coverage accounting | 53 |
| Existing evidence adapters | 65 |
| Managed qualification and historical source scope | 110 |
| Committed dependencies and observer succession | 16 |
| Memory event recorder | 21 |
| Variant and caller failure isolation | 9 |
| Memory reference execution and retained-capture replay | 34 |
| Execution retirement observation | 44 |
| **Total, zero skips** | **428** |

The reference suite uses the existing retained capture because all seven of its
scoped reference sources remain unchanged. Its optional execution controls ran
with pinned Unicorn 2.1.4 and LLVM 23.1.5. An initial invocation without the capture
argument skipped seven replay checks; the final invocation supplied the capture
and passed all 34 checks. Both command records are retained, and only the final
invocation contributes to the total above.

Structural validation passes against both merge parents, and all 18 active
observer assessments report unchanged applicable identities. `make format-check`,
Python 3.9 grammar checks and whitespace checks pass. Artifact retention,
unchanged CI job names, all named qualification requirements and absence of
conflict markers were checked explicitly.

The resolved source tree before adding this note and its validation records is
`7ae3c19ab96cc00e6e43ea48bedd032673327d06`. The checks ran during the local merge;
the [machine-readable record](merge-exec2b2-validation.json) identifies both
parents, that tree and the actual commands. The
[validation logs](merge-exec2b2-validation.zip) retain outputs and observer
preservation reports. Publication checks compare uploaded blobs and the final
complete tree with the local Git identities.

`make lint` stops before execution because the lint preset is unprovisioned.
No native build, macOS execution or sanitizer campaign was started for this
conflict resolution. Existing native qualification requirements remain open.

## Memory and resource safety

No ownership or lifetime behavior is changed by the resolution. Accepted main's
process harness and native support are retained exactly. The existing CPU caller
failure-isolation tests and incoming execution-observation controls pass; these
portable checks do not establish sanitizer or native execution coverage.
