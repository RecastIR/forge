# Reproduce and challenge the result

[Decision](README.md) · [Plan](plan.md) · [Local proof](proof.md) · [Closure](closure.md)

## Inputs and procedure

Use a complete offline checkout of this draft including parent history,
on an already available non-Mac workspace with Node.js 18 or later,
Git, GNU tar, xz and GNU timeout. The receipts contain **text evidence**
from A2.1. No PE, build, network service or guest is an input to this
observer. From the repository root, the reproduction command is

```sh
timeout 30s node docs/research/application-workloads/a2-rec6b/replay.cjs
```

Expected last line is `records open / no guest edge / 28 trials / 15 challenges`.
A changed input, row, judgment or expected file fails the replay.
Do not regenerate the application, allow a lazy fetch or substitute
another branch if an object is missing.

1. [The reader](archive.cjs) uses `git --no-replace-objects cat-file blob`
   at `1e8854cc04bb43bbf8135111134e9787d9ce0c73` for 24 named
   text files and the 425,528-byte [archive recorded here][outer].
   Its SHA-256 is
   `24a433e35ccfd1cd05ab8beb6e6c666521bade90c1d1bc30090e6eec3d62b934`.
   [Pins](pins.json) include source hashes, the hash of the
   [existing reader][reader] used from this checkout and 12 selected
   member names. Read only these names plus `./SHA256SUMS` with
   `tar -xJOf - -- ./member` into memory. Check each selected digest
   against the 209-entry inner manifest.
2. Compare both build receipts with [the Release identity][images],
   `3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca`.
   The recorded size is 483,138 bytes. Match the [upstream pins][upstream]
   and build inputs for `mask.c`, `qrspec.c`, `qrspec.h` and
   `qrencode.c`, and the recorded optimization flags for the three
   C files. This authenticates the records relative to the chosen
   commit. It does not reconstruct the executable.
3. [The listing checks](listing.cjs) use both initial projections,
   symbol and link ownership, report agreement and actual operands.
   [Body checks](bodies.cjs) propagate defined low bits, the needed
   arithmetic flags and save/restore shapes over local branches.
   Width, fixed spill and address facts are specific to these rows.
   The [geometry checks](bounds.cjs) use hand-derived recurrences
   anchored to the listed operands. Source-token checks identify the
   reviewed contracts. They do not parse C++ or establish semantic
   equivalence automatically.
4. [The graph checks](graph.cjs) and [the caller worklist](settle.cjs)
   are separate. The first tests how the site is reached. The second
   asks what follows from an activation at the seed under each stated
   contract. [Counterexamples](challenges.cjs) change local copies only.
   [Replay](replay.cjs) compares all eight outputs byte for byte, then
   prints line counts and SHA-256 digests. The observer writes no files.

| Output | Interpretation |
|---|---|
| [slots.tsv](slots.tsv) | Preferred and alternative guest bases, file offsets, RVA, slot and destination VA, return VA. |
| [frames.tsv](frames.tsv) | 13 guest functions. Depth includes return. Save offsets are decimal relative to each caller's pre-call RSP. A dash means no such save or the column does not apply. |
| [widths.tsv](widths.tsv) | 40 source-domain bounds. End is exclusive relative to the evaluator's local RSP. |
| [prefixes.tsv](prefixes.tsv) | 33 single-row cuts, two reference walks and three failure paths. |
| [graph.tsv](graph.tsv) | Reachability sensitivity, unresolved sites after grants, least-return set size and predicate evaluations. The last five variants add grants cumulatively after the first optimistic row. |
| [route.txt](route.txt) | 345 RVAs and instructions on one shortest projected route. Summarized returns each cost one edge. |
| [trials.tsv](trials.tsv) | All 28 trials. Slot and path counts refer to the local projection before the final decision. |
| [challenges.tsv](challenges.tsv) | 15 deliberately invalid inputs or event sequences and the gates that rejected them. |

## Staging and checks

Every row starts with a fresh worklist. Visit the direct or copy
arm alone first, then both. For the late control expose its extra
predecessor only after both ordinary arms have settled. Repeat at
`0x140000000` and `0x143210000`. Compare the full sorted states,
edges, slots, stop reasons, historical return identities and retained
identities across orders and normalized bases. Costs can differ.
The observer tracks caller PC, index, base and latch equality.
Actual operand checks and body summaries supply the other obligations.
Arithmetic and pixel values are abstracted. No machine is emulated.

| Case, four trials each | Complete histories | Failed prefixes | Final states / edges | Retained per trial |
|---|---:|---:|---:|---:|
| Records, apply the unresolved-arrival gate to the local envelope | 256 | 0 | 373 / 380 | 0 |
| Checked success, stable inputs and seal granted | 256 | 0 | 373 / 380 | 32 |
| QR bounds and first copy required | 128 | 0 | 370 / 376 | 32 |
| Late RSI = 9 after copy return | 256 | 255 | 379 / 393 | 0 |
| No copy preservation, loose scores | 1 | 8 | 357 / 356 | 0 |
| No copy preservation, first copy required | 0 | 1 | 45 / 44 | 0 |
| No run bound for ordinary scoring return | 0 | 1 | 35 / 34 | 0 |

The records row deliberately lets the local projection finish before
testing the unresolved arrivals in the catalogue-name graph. Its 256
histories are an upper envelope under the same local grants as the
checked row. They are not 256 guest paths. The global gate is a
sufficient reason to withhold a result in that graph. Resolving it
alone cannot establish the input, loader and memory premises in
[the proof](proof.md).

The original two-order, two-base success and late-failure comparison
and the separate lost-helper control remain visible. The additional
cases test what the actual scoring rules change. Removing preservation
withholds evidence at a call. It asserts neither a clobber nor a
nonreturn. The run-bound control specifically removes the ordinary
memory argument, without borrowing the hypothetical checked-return
postcondition.

## Independent arithmetic and lifetime review

* The loose projection has four seed instructions, 35 common
  instructions per trip up to and including the score branch, three
  direct-arm instructions, eight copy-arm instructions and one exit
  boundary. Thus `4 + 8*(35+3+8) + 1 = 373`. The 380 edges
  include eight extra branch successors. The first-copy constraint
  removes three states and four edges. The late path adds two latch
  states, three setup states and a stopped CALL. Its eight incoming
  edges plus five new steps give 393 edges overall.
* The path count is independent of the graph merge. Allowing both
  scores gives 2⁸ complete histories. A late assignment after each
  possible prefix ending in copy gives `1+2+…+128 = 255` failures.
  Even slot zero can return, copy can finish with RSI=1 and a later
  assignment can set it to nine before `7f11`. Nine differs from
  eight. The worklist stops before `B+0x1c368`, with no invalid
  read. The assignment is counterfactual.
* Each provisional identity includes caller PC, selected target,
  return PC and index, scoped to a generation. The four return PCs
  are `7e9a, 7eb1, 7eef, 7f11`. Descendants are inside summaries.
  At every revision discard consumers before retiring permits.
  Restart from the seed. No rejected graph keeps a permit.
  Historical keys are diagnostic data only. The event checker
  rejected retirement with live consumers, use during retirement,
  stale-generation use and attempted retention on refusal.
* A direct-only projection issues 24 permits, copy-only 32 and the
  full graph 32. Direct-first with compulsory initial copy issues
  only three before the other arm is revealed. In table order the
  seven groups issue 240, 240, 198, 368, 150, 24 and 16. **1,236
  issued = 980 retired + 256 retained**. Only the two conditional
  groups keep any. The monitor reported zero stale uses.
* The fixed inventory is indexed once. One body pass for definitions
  and frames and one for pixel recurrences cost eight inspections each.
  The first visits 364 indexed rows. Four supporting guest bodies
  cover 327 rows with 475 worklist visits. The caller covers 95 with
  105 visits. The seven unreachable rows across those five bodies
  are padding. Four import thunks are checked separately. Report
  parsing, repeated metadata/arrival scans, the 5,083 prefix row
  counts and graph return tests are separate work. Graph rows that
  reuse a return solution show that solution's count again.
* All trials reuse those input-independent conditional summaries.
  Charging all 16 indexed inspections to each trial still meets
  [the comparison ceiling][cost]. The 28 trials together visit
  14,960 caller states and record 15,084 edges across revisions.
  Negative tests of the checkers are separate from those trials.
  This is an instruction-level static count. It does not measure
  compiler wall time, binary size, native speed or an asymptotic
  bound for general recovery. At width 177 one complete traversal
  would already process 250,632 leaf pixels and make 2,832 run-score
  calls. The observer never executes them.

## Validation and limitations

**Passed in isolation.** Evaluated the published CommonJS observer
bodies in V8 with in-memory substitutes for local file, SHA-256 and
Git/tar transport. Verified the committed archive's Git blob and
SHA-256, decoded the named records in memory and compared the checked
outputs. Repeated observations matched. A separate calculation from
the tabulated rows checked 16 slots, all width maxima, state/edge
counts and permit totals. Altered archive, inventory member, source
and expected-verdict inputs each stopped at its intended validation.

**Self-review corrections.** A check assuming only low ECX bits
failed at the `794c` LEA. Both call paths supply zero-extended
values, so the audit requires full RCX for that helper. A changed
pixel operand exposed a poor missing-store diagnostic. Check its
presence before examining the neighboring instruction. The lifetime
monitor now also rejects use between graph discard and permit
retirement. Rechecked the narrowed graph instead of treating every
unknown row as a possible bypass. These changes leave the original
plan, work ceiling and refusal criteria intact.

**Not run.** The shell command, native Node/Git/tar integration,
Forge commands, formatting and lint targets, sanitizers, platform
tests and hosted workflows were not run. This is an offline
research-only change. There is no compiler, runtime or architectural
modification. V8 checks do not validate the native process plumbing,
the original PE bytes, a live mapping, guest fault behavior or
Windows output. No independent reviewer is claimed.

**Resource boundary.** Each observation ran serially in one isolated
workspace. The reader gives each subprocess the remaining portion of
a 28-second budget and limits output to 4 MiB per child. The outer
reproduction limit is 30 seconds. The archive and readers are owned
by one observation. No private paths or live instance resources are
required. The monitor models an ownership discipline for the study
only. It provides no production invalidation or memory-safety guarantee.

[outer]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/research/application-workloads/a2-1/evidence/SHA256SUMS
[reader]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/research/application-workloads/a2-rec6/records.cjs
[images]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/images.json
[upstream]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream.tsv
[cost]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/research/application-workloads/a2-rec6a/proof.md#L187-L193
