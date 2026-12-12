# A1.2 · Upstream zlib Adler-32

**A1.2a qualification and the A1 milestone are accepted.** The accepted claim
is bounded selected-root native equivalence of upstream zlib 1.3.1 Adler-32.
It covers `a1_adler32_case` at RVA `0x1530`, the ten frozen corpus cases,
and the macOS ARM64 baseline and LLVM `default<O2>` products for the exact
Debug and Release Windows x64 PEs. It covers the observed checksum, status and
workspace effects with confirmed process settlement. General zlib compatibility
and whole-executable support are outside this qualification.

[Run 49004487761, attempt 1](fresh-campaign/README.md) admitted 20 Windows
reference records and matched all 40 same-PE native comparisons. Both jobs were
within their assigned ceilings. The approved source revision was
`348e36bd2489130092e0b1287e8cd8d23864ad46`, the execution producer was
`cc1416f44c92030be9462cae783b0302219727fa`, and the accepted evidence was
published at `9e7857b03f88cc1860142f95f367b26fe82e6bb0`. The complete
matrix was independently reopened from that campaign alone. CI.6 remains the
prerequisite, with all 459 retained qualification contracts and 134 source
bindings preserved.

[Original run 49000183321, attempt 1](attempt-1/README.md) captured
all 20 Windows records. Debug baseline and LLVM default&lt;O2&gt; matched the Debug
Windows reference and frozen expectations in **20 of 40 required comparisons**.
The Windows Release receipt recorded zero elapsed seconds. The approved gate
rejected it before the native Release lift, leaving 20 comparisons unrun.
The original allocation is consumed.

[Accepted evidence and replay](fresh-campaign/README.md) · [Original failed campaign](attempt-1/README.md) · [Local validation](validation.md) · [Allocation record](campaign.md) · [Local identities](evidence/preparation.json) · [Local checksums](evidence/SHA256SUMS)

## Provenance

Inspected main and local compiler/runtime sources were `8ad875fa00ec1c9030191f0a828325993e09a683` after PR #106.
The clean local preparation, supplemental execution and adverse controls used
`f49afd461c0dfc5c7c7c534b1b2975b706fc1495`, tree `7001a0aa3dcbd184479ad87289dd79258d3c3a6c`.
Hosted execution used `ea26179c76d35920ccb9a9a9a366bdcfcf223830`, the workflow-only
child of approved PR #113 head `1e8f2e2e89cce9c417be0751856dc3f819fb3bfe`.

[CI.6 run 48956426210, attempt 2](../../compilation-validation/ci6c3/attempt-2/README.md)
tested `4229677841f8036888e3594e48a7541e592ee59c`, tree `41d735b66dd9d28c2e242dfd32341422ffd52e62`.
The 15 intervening paths to main contain documentation and retained evidence only. The 23 paths from
closure publication `29d097d75e3da70b30627c7160179e7858717b09` to main are TOOL documentation and research.
All 134 bound sources matched. The entire qualification baseline matches the tested Git blob,
including 430 predecessors, 29 active successors and approved form and observation transitions.
The [EXEC fixture closure](../a1-exec1/qualification-closure.md) remains separate from this application.

## Frozen workload

The five retained upstream Git objects match madler/zlib at `51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf`.
The unchanged [driver and recipe](../../../../tests/differential/workloads/zlib-adler32/README.md)
produced byte-identical pairs. The regenerated corpus SHA-256 is `36d3dbc9397752b857d2b61dfca6a391bbaa3ff79c1200fda5ab7727cefc8bf6`.

| PE | Bytes | SHA-256 | Blocks / sites | Direct call → adler32_z RVA |
|---|---:|---|---:|---|
| Debug | 128017 | `bf6fa937c65483cd2a78ecd7b4fd194438131a6d47ecf7dbb8f5f2a486337a4f` | 35 / 415 | 15c4 → 19a0 |
| Release | 120037 | `cc9524715f5bab0ed80e934021e57b7124c99072dd88d7cdf620d9f4b431147f` | 31 / 309 | 157b → 15b0 |

Fresh recovery at exported RVA `0x1530` and independent traversal matched all 724 linked sites,
bytes, owners, successors and call continuations. Zero reachable imports, unresolved targets or
unrecognized steps. The [CPU2 ledgers](../a1-cpu2/README.md) include all ten CPU1 IMUL sites and
the nine Debug memory sites. Whole-image CRT and TLS remain outside the lifted closure.

## Original execution matrix

| PE | Product | Static ARM64 object SHA-256 prefix | Linux x64 checks / elapsed seconds | Windows | macOS vs Windows |
|---|---|---|---|---|---|
| Debug | baseline | `9e5680a380da` | 10/10 · 0.01471 | 10/10 admitted | 10/10 matched |
| Debug | default&lt;O2&gt; | `a88c562ca575` | 10/10 · 0.01905 | same Debug reference | 10/10 matched |
| Release | baseline | `2ef0dbec5016` | 10/10 · 0.01313 | 10/10 raw, receipt rejected | unrun |
| Release | default&lt;O2&gt; | `e6ebdd9b5aac` | 10/10 · 0.01425 | same rejected receipt | unrun |

Each supplemental stream contained 111,950 bytes, SHA-256 `84c2aa4158e003ddab13febee007b7de9add7f5dc9f543460cce66379556cd00`.
Cases 8 and 9 each returned checksum 835101582. All four processes exited zero with empty stderr
and confirmed retirement. All four were rejected by the macOS host check. No substitute reference
enters the matrix.

## Memory and resource safety

The generated descriptor at `0x140000000` has 12 rows in both modules. The read-only row at
RVA `0x5000` contains the 160-byte case table. The writable interval `[0x8000,0xac4c)`
contains the aligned workspace `[0x8040,0xabf0)`. The observer uses checked copies and
the descriptor-relative guest address. Generated storage stays module-owned.

Each Linux product retained one registration for ten full initializations. The observer left each
initialization activation before checked entry, kept the actual full64 return, and used a fresh
activation for readback. The raw WSV1 snapshots preserve the reserved byte, which is checked
outside A1V1. Detach, thread destruction, instance destruction, direct reap and empty group
were confirmed. Both Windows Job owners and both executed Darwin process groups also
settled. See the [hosted lifecycle evidence](attempt-1/README.md#memory-and-resource-safety).

The original native results cover the Debug PE, ten inputs and selected computation.
The fresh evidence covers both frozen PEs for that same computation.
