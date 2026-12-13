# Source identities and integration order

[Experimental context](context.json) · [Frozen plan](plan.json) ·
[Application PR](https://github.com/RecastIR/forge/pull/129)

| Role | Commit | Tree |
|---|---|---|
| Integrated main and infrastructure base | `827e96d753a96bbbc25a75735c802431c7b38947` | `1a8e011a2ca33e5c1f74166d0cd1848b9e563124` |
| Pre-F1 reviewed comparison | `3e6105148dd437e97d2b4304b1b361899e0b2557` | `73e421acb94fa5d71f8e0b2ff0661c76566c9071` |
| F1 product revision | `fd30bef63792dcf47bac99bc71c45b9edc634d2d` | `2f30355dde05fbf598daf13397f07d9edb88ea80` |
| A2.REC.2b.1b publication | `729656860676ddc6c75814702d81cbc95a3cef77` | `591803530123784bdac7a32a5b59e503363b77f9` |
| Exact #129 baseline | `7f29434e5780cad7e36ef69deb12dcde00f3ceba` | `ac930a5602dbf746ff027a82fde52b8256f9fc37` |
| GitHub #129 test merge | `58cb82a6ef83806f4605e01aff624c53b8fa6950` | `ac930a5602dbf746ff027a82fde52b8256f9fc37` |
| Frozen design and first method | `bc379034dca8ce6e45dbbe01b93f5bc7ba9d69a1` | `3262f6d157c933936db067a77d1237191714c99f` |
| Prefix correction and remaining diagnostics | `692949060ef95684ef43ea135b6b54df1bd62ab6` | `f07c913ccf9503d5d049cc166e56411d0925b0e8` |

The remote application branch, head, base and test merge were checked
before execution and again after the stop. GitHub's test merge parents
were main then #129. Its tree equals the application tree. The test
merge contains no experimental infrastructure. F1 to head is confined
to docs, including the performance publication, differential failure,
investigation and acceptance. The application diff from main has 12 paths
outside docs. Seven compiler paths under compiler/src/lift cover cfg,
guarded_call, import_preservation and recovery. The others are the saved
assembly fixture, saved_import.py, test_executable.py, test_imports.py
and tests/unit/recovery.cpp. The [exact application diff](https://github.com/RecastIR/forge/compare/827e96d753a96bbbc25a75735c802431c7b38947...7f29434e5780cad7e36ef69deb12dcde00f3ceba)
also contains the separate documentation and evidence.

## This publication

`codex/a2-rec2b1c-native-scalability` descends directly from main.
The only changes are this research directory and its index link.
The draft PR records the final evidence commit and tree. The two measured
commits above own the research adapters. No shared implementation
candidate, integration commit or combined experimental tree exists.
There is no production, CTest, scheduling, process, application, receipt,
workflow, association or historical evidence delta. No program, private
PE, workload listing or original build directory is distributed.
[PR #127](https://github.com/RecastIR/forge/pull/127) stays held. #129
was read only. The Go tooling candidate stays separate.

## Review boundaries

The production [association catalogue](../../../../tests/differential/qualification-associations.json)
contains 459 observation contracts. Their source sets include
tests/CMakeLists.txt in 459, the native action in 237, native_oracles.py,
test-forge.sh and host_evidence.py in 182 each, and process_inventory.py
in 58. Counts overlap. None directly lists test_executable.py, which is
also read by [reference reliability](../../../../tests/differential/reference/reliability_expectations.py).
A successor must inspect consumers beyond the catalogue. Preserve the
old identities, review each changed observation contract and record its
replacement and rationale before using new evidence.

The separate [TOOL.R7-Q2 record](https://github.com/RecastIR/forge/tree/87512e6b51cfef37b411faffb41148d443f8e1ff/docs/research/tooling-architecture/tool-r7-q2)
is at `87512e6b51cfef37b411faffb41148d443f8e1ff`, tree
`fa3359f6770ff54e980a7351561e14ac317a494a`. This publication has no path
intersection with the 1,937 reviewed paths or the 60 supplemental paths
in its frozen membership and review records. All seven shared paths
discussed above, including the driver, require renewed closure analysis
for a future implementation. A zero path intersection does not establish
a new discovery result, validate another tree or resolve Q2's separate
29 stale contracts. Its differential retirement work and authority remain
outside this investigation.

## Proposed order, subject to approval

1. Review the interruption, manifest, owner and capacity decisions. Keep
   this evidence PR unmerged pending independent review. Resolve any
   simultaneous docs index additions while preserving both entries.
2. Develop any approved shared implementation on an independently pinned
   main-based infrastructure branch. Record exact base, head, tree, diff,
   reviewed successor contracts and new discovery. Recompute compatibility
   and query path selectors on the actual diff.
3. Before any authorized comparisons, form an isolated two-parent
   integration with the unchanged #129 head and the pinned implementation.
   Record both parents, commit, tree, conflict resolutions, product and
   evidence deltas. Refuse drift. Compare with #129 in the frozen order,
   preserving complete semantics and companion conditions. No production
   merge or silent replacement with main.
4. Only after independent review, adequate comparisons and separate
   permission, qualify and integrate shared infrastructure first. Reconcile
   the application against the exact landed tree, refresh every affected
   producer and repeat required qualification before considering #129.
   Keep the tooling consolidation independent. Recompute Q2 membership,
   supplemental inputs, command ownership, observation deltas and
   prospective successor bindings on its eventual integration base.
   Re-review overlaps and requalify changed producers. Never transfer an
   acceptance, allocation or receipt across those trees.
