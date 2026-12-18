# Reproduction and critical review

[Decision](README.md) · [Pre-evaluation plan](plan.md) ·
[Input derivation](inputs.md) · [Memory proof and counterexamples](memory.md)

## Reproduce from a complete offline checkout

Use one already available, isolated non-Mac workspace containing the
draft and its parent history. The read-only observer uses Node.js
18 or later, Git, GNU tar with xz and GNU timeout. From the root run

```sh
timeout 30s node docs/research/application-workloads/a2-rec6c/replay.cjs
```

The [driver](replay.cjs) checks ten tables byte for byte and prints
their data-row counts and SHA-256 digests. The last line must be

```text
six entries open / 12 baselines / 36 withdrawals / zero stale uses
```

Stop on any error or mismatch. No downloads, rebuilt image, extracted
tree, additional package or execution of the workload is needed.

### Evidence boundary

[The reader](archive.cjs) adapts the [earlier archive adapter][adapter]
to the [new pins](pins.json). It reads local blobs using
`git --no-replace-objects cat-file blob` at
`d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a`, with lazy fetching and
transport disabled. It bounds each subprocess by the remaining
28-second reader budget and 4 MiB of output. It verifies 16 text
blobs and the 425,528-byte [receipt archive][outer] with SHA-256
`24a433e35ccfd1cd05ab8beb6e6c666521bade90c1d1bc30090e6eec3d62b934`.
It reads the inner `SHA256SUMS` and twelve named text members with
`tar -xJOf - -- ./member`. The inner manifest has 209 entries.

The two build receipts match [the pinned Release identity][image],
483,138 bytes and SHA-256
`3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca`.
The nine [upstream sources and headers][upstream] also match build
inputs. Each of the six C files has an optimization record with
`-O2 -DNDEBUG`. This authenticates the recorded inputs relative to
the chosen revision. No image read or reconstruction is implied.

The hash-checked [record parser][records] joins the 24,556 instruction
rows to the inspect, analyze, symbol, map, GNU and LLVM reports.
[The graph reader](graph.cjs) uses recorded instruction sizes and
edge kinds. It treats calls as potentially returning. It intersects
forward reachability with reverse reachability to the first `35cd`.
The separate suffix pass classifies cleanup only.
The [input slice](entries.cjs) admits preceding iterations. It searches demanded
pointer definitions, including both predecessors of `4070`.
The initial table projections, [candidate walk][walk] and absence
of an explicit edge cannot certify the dynamic graph.

## Reading the evidence

| Output | Meaning |
|---|---|
| [entries.tsv](entries.tsv) | Six transfers, outer arrivals, return kind, frame adjustments, zero tests, origins and missing producer conditions. `?` denotes a load without a constructor on the slice. |
| [helpers.tsv](helpers.tsv) | [Audit](audit.cjs) of 44 selected ranges, 3,525 rows including failure paths, nominal unwind depth and write/call sites. External exits include the structured cold rejoin. |
| [services.tsv](services.tsv) | Calls in that helper inventory plus the goal prefix, resolved by thunk and IAT position. A name match is weaker than a returning-effect contract. |
| [loads.tsv](loads.tsv) | [Backward search](loads.cjs) by byte and opcode width. Assumes nominal home, spec and filler writes. Lists calls and other stores crossed before the fixed write. |
| [frees.tsv](frees.tsv) | All 19 direct free sites in `3160`. Pre-goal reachability can include failing branches. Reaching the goal and being necessary for it are tested separately. |
| [bounds.tsv](bounds.tsv) | [Source arithmetic](bounds.cjs) for 40 versions × four levels, including reserved cells, traversal, block partition, storage and growth. |
| [trials.tsv](trials.tsv) | Six entrances × two orders × four evidence settings. Each row records visits, discards, lost facts and outstanding premises. |
| [joins.tsv](joins.tsv) | Twelve join points per evidence setting. Both orders and all callers have identical join diagnostics. `@68/4` means four bytes at decimal 68, i.e. P+44 hex. |
| [challenges.tsv](challenges.tsv) | [Twenty-five separate checks](challenges.cjs), including modified observations and isolated tests of the decision rule. |
| [work.tsv](work.tsv) | Operation counts by observer. Counts with different units are intentionally separate. |

The helper inventory starts from prefix calls and the ordinary and
Micro constructors, input cleanup, append, splitter and structured
producer. It includes recursive sites, tail exits and failure arms.
The alternate encoder `3640` and prior calls through `3160` are
opaque when reasoning about subsequent iterations. The inventory
bounds the review. It is not an interprocedural effect proof. Reading
the inventory for metadata and incoming edges never schedules an
analysis of the indexed bodies.

A [second calculation](crosscheck.cjs) rebuilds branches from printed
operands and intersects dominator sets. It finds 130 mandatory prefix
rows including both endpoints and checks the free-site cuts. The area
cross-check counts 225 fixed corner cells and two timing spans of
w−17 each. For v ≥ 2 let n = floor(v/7) + 2. Add 25(n²−3) marker
cells less 10(n−2) timing overlaps, then 36 version cells for v ≥ 7.
The complement agrees with the explicit traversal in every row.

## What the solver assumes

[Version analysis](version.cjs) splits zero from positive under the
QR header and helper contract. It checks reaching low-EAX definitions
at comparisons and updates. The [forward observer](facts.cjs) then
tracks selected full-pointer and scalar definitions, fixed stack
slots, live identities, cursor families and obligations on the
retained caller graph. A missing key means unknown. A register write
invalidates the tracked family. A stack write invalidates any overlapping
slot before an exact copy may establish a new value. A call drops
volatiles and its home area. Only named conditional summaries supply
return facts.

The analysis takes the intersection of equal incoming facts and the
union of all required premises. It tracks this Q and outer return
separately for each transfer. Conditional success requires the version
link, width, pointer, lifetime, initialized extent, level, four releases
and call frame. An outstanding premise withholds the records-only
conclusion. This is a case-specific argument. The observer checks
selected operands and effects against the hand derivation. It does
not parse C semantics, derive arbitrary alias summaries or verify
all instructions of an untrusted replacement listing.

| Outstanding premise | Required evidence |
|---|---|
| One producer label per row | See [the six entry-specific conditions](inputs.md). |
| `closed-arrivals`, `stack-mapping`, `live-input` | Valid activation, linkage, usable stack, object and initialized fields, with no alternative unaccounted entry or reentry. |
| `normal-effects`, `no-alias` | Matching control return and status, preserved registers, spills and saved returns, and every indirect write confined to its intended live object. |
| `allocation-identities`, `conversion` | Successful disjoint ownership, list and temporary lifetimes, valid recursive arguments and lengths, conversion and cleanup effects. |
| `image-values`, `ecc-spec`, `rs-effects` | Stable loaded bytes matching source, correct descriptor output, bounded generator and block effects, including required services. |
| `raw-reads`, `frame-writes`, `filler-state` | Initialized inputs at each read, successful constructor effects, correct filler initialization and bounded traversal. |
| `level-preserved` | Input lifetime and unchanged level through the last load. A new bound alone cannot prove an unchanged QR result. |

These are conjunctive requirements. Some are supported in part by
the source, graph cuts or service definitions. They are recorded
conservatively. The repeated labels are not counts of independent
defects. The isolated all-premises-granted challenge tests that the
decision rule can succeed. It supplies no evidence about the guest.

## Discovery, invalidation and cost

[The worklist](settle.cjs) uses four stages. Order is ascending or
descending predecessor RVA. Reverse trials also reverse the caller
order, predecessor iteration and successor insertion. At `332e, 338a,
343c, 3498, 35bb` expose only the first incoming edge initially.
Then add the second at the first four joins. Add the third at `338a`.
Finally add the second at `35bb`, from `34e8` in forward discovery and
`34d1` in reverse discovery. Backedges still require a reachable
entry. Each prefix of discovery is provisional. Early routes may be
infeasible for source counts.

In the last stage, independently suppress the spill at `3239`, lose
F's live identity after `34b9`, or withhold level preservation on
`34f1`. These interventions remove justification without deleting
guest edges. A new edge invalidates the destination and all consumers.
Changed evidence also invalidates its producer and all consumers.
The observer discards the affected cache entries before reading new
state. A read of a dirty entry from an older revision fails the test.
The trials check the fact vector, the precise new missing premise and
the absence of an admission. The level loss first causes disagreement
at `34ee` and `35bb`. Both can otherwise carry a valid level.

A visit is one invocation of the instruction transfer. The first
three stages take 277/281, 184 and 157 visits per trial. They discard
221 outputs per trial. Last-stage costs are

| Evidence | Discarded | Visits | Lost support |
|---|---:|---:|---|
| Unchanged | 5 | 5 | None |
| Spill | 189 | 411 | `withdraw-spill` |
| Lifetime | 21 | 32 | `withdraw-lifetime` |
| Level | 13 | 23 | `withdraw-level` |

All stages together take 35,412 visits including 2,148 multi-input
evaluations. Each run has 12 joins under external premises, hence
576 open join observations. The missing-fact count instead tests Q's
spill, V's spill and level, adding width, F, extent and lifetime after
construction. It counts 192 observations across the withdrawals.
A common absence and conflicting incoming values are different columns.

The cold check starts empty with all edges and the final evidence,
sweeping in opposite address order to stability. Descending sweeps
take 18,161 transfers in 161 scans per forward trial. Ascending sweeps
take 956 in four scans per reverse trial. The checks compare every
retained row including its complete outstanding set. They share the
same transfer rules, so agreement checks scheduling and invalidation.
It cannot validate those rules in isolation.

Outside the matrix, each direction takes 240 backward pointer-state
visits over the callers and 291 positivity visits. The independent
stack check takes 13,544 byte/instruction visits. Source arithmetic
covers 978,560 possible in-range bit counts, 220,728 interleave
positions and 472,640 scan positions. [Work counts](work.tsv) also
give the sizes of the selected slices. Parsing, range verification,
cut traversals, graph construction, challenge reruns and digest
comparison are separate costs. No compiler throughput or guest
timing was measured.

## Validation and limitations

The offline validation used the CommonJS observer bodies in a V8
isolate, serially, with in-memory readers for the pinned Git objects
and local files, a separate XZ/tar reader and SHA-256. Two clean
replays produced byte-identical tables. Modified archive bytes,
inventory bytes, capacity source and expected trial text were each
rejected by the appropriate check. The shell command above is for
reproduction. The native Node/Git/GNU tar subprocess path was not
run. Neither an in-memory replay nor a source hash authenticates
live guest memory.

Critical review separated the direct frame free shared by two paths,
the conditional Micro QR exclusions, the cold split rejoin, byte
overlaps and cursor versus allocation identity. Changes to a receiver,
return byte, raw restore, level path or live owner must still fail
their corresponding check. The byte check uses a separate opcode
width map. The mock stale entry must be detected even when its saved
value looks valid. The original [caller discussion][prior] labels
`3421` as a write. It tests the bit. The actual one-byte write at
`3424` is counted in this investigation. Remaining risks include incomplete indirect
targets, width or layout drift, nonlocal transfers, unstated aliases
and effect summaries. This is self-review only.

All holds remain. Offline committed evidence only, no private input,
Mac allocation, Forge build, native workload, guest execution,
Windows comparison, sanitizer, hosted CI, production edits,
qualification or adoption. No application optimization, changed
baseline or merge is authorized by this record.

[prior]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/docs/research/application-workloads/a2-rec6b/closure.md#L23
[adapter]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/docs/research/application-workloads/a2-rec6b/archive.cjs#L1-L69
[outer]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/docs/research/application-workloads/a2-1/evidence/SHA256SUMS
[image]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/images.json
[upstream]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream.tsv
[records]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/docs/research/application-workloads/a2-rec6/records.cjs
[walk]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tools/qr-inventory/main.go#L224-L241
