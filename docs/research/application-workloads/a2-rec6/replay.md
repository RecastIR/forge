# A2.REC.6 · Inputs, replay and review

[Findings](README.md) · [Prior criteria](plan.md) · [Exact revisions and SHA-256 values](pins.json)

## What is pinned

The plan commit is `5a73fac5681013fa1cd0865083f640a696e66244`. It
precedes all evaluation on this branch. The base is
`31ee52a3ab5435cd0833cc8ba72d7efca48f7332` on
`codex/qrencode-argv-lifetime`, tree
`d1ea807f5152240c56dda8f72e56f3d846e6132a`. The baseline
[agent instructions](https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/AGENTS.md) apply. All additions belong to this
directory. No other draft needs to merge.

| Source | Revision | Use |
|---|---|---|
| [Base inventory](https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/application-workloads/a2-1/inventory.md) and [receipts](https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/application-workloads/a2-1/evidence/receipts.tar.xz) | `31ee52a3ab5435cd0833cc8ba72d7efca48f7332` | Listing, records, source and architectural contracts |
| [Site ledger](https://github.com/RecastIR/forge/blob/9d8e0d56012e747710d8d4a0a5078494d270cb84/docs/research/application-workloads/a2-rec4-independent/sites.tsv) | `9d8e0d56012e747710d8d4a0a5078494d270cb84` | Check ordered targets and caller claims |
| [Caller study](https://github.com/RecastIR/forge/blob/d08cbaaaf8612e62864a84b5d9fb4985a2457dd6/docs/research/application-workloads/a2-rec5-callers/README.md) | `d08cbaaaf8612e62864a84b5d9fb4985a2457dd6` | Challenge entry and return compatibility |
| [Load-only guard](https://github.com/RecastIR/forge/blob/c906f759b32bd573fe02e5bc39a8bbdb063e5d12/docs/research/application-workloads/a2-rec5-load-only/README.md) | `c906f759b32bd573fe02e5bc39a8bbdb063e5d12` | Challenge the meaning of a guarded miss |
| [Release checkpoint](https://github.com/RecastIR/forge/blob/2884f0da361943aca0b51c1004eddfbb39d00ee7/docs/research/application-workloads/a2-rec5-release/ledger.txt) | `2884f0da361943aca0b51c1004eddfbb39d00ee7` | Count revalidated and published calls separately |
| [Later limit on the observation](https://github.com/RecastIR/forge/blob/554f38bb9b7cf0e53107b781e3d4ddbbb1dfb761/docs/research/application-workloads/a2-rec5-release/README.md#L14-L29) | `554f38bb9b7cf0e53107b781e3d4ddbbb1dfb761` | Retained observer lacks proof of both partitioned JA edges |
| [Replacement study](https://github.com/RecastIR/forge/blob/65b2edda5abfeded3a5740a3edbf8ebd5064d439/docs/research/application-workloads/release-call-1749c/README.md) | `65b2edda5abfeded3a5740a3edbf8ebd5064d439` | Challenge the singleton and compare prefix costs |

The additional #157 record appeared after the plan. It restricts
the interpretation of the checkpoint. It does not replace the pinned
ledger. The heads of #155 and #156 matched their supplied revisions
when checked during review. All primary data are existing committed
records. References to a compiler observation in a different study
always mean its archived account.

## Reproduce without a build

Use one isolated offline non-Mac checkout of this draft. All seven
commits and the blobs in [pins.json](pins.json) must already be present
in the local Git object store. This includes the documentary pins on
other branches. Use Node.js 18 or later, Git, GNU tar with xz and GNU
timeout. There are no package dependencies. Run serially at the
repository root.

```sh
timeout -k 1s 29s node docs/research/application-workloads/a2-rec6/replay.cjs
```

Expected exit is zero, with one line for each projection and then
`41 pinned blobs, 14 receipt members and 10 projections OK`.
Treat a timeout, absent object, subprocess failure, digest mismatch,
unrecognized shape, unexpected rejection or changed projection as
an incomplete or failed check. Do not fetch inputs or refresh expected
outputs on a failing replay.

[The driver](replay.cjs) uses `git --no-replace-objects cat-file blob`
with a pinned commit and path. It disables lazy fetching and transport,
checks SHA-256 and streams selected archive members with
`tar -xJOf - -- ./member`. It never extracts a directory or runs a
receipt. The 425,528-byte archive has SHA-256
`24a433e35ccfd1cd05ab8beb6e6c666521bade90c1d1bc30090e6eec3d62b934`.
The driver checks the internal manifest count and verifies the 14
members it consumes. In each build these are `analysis/<build>/`
files `inspect.out`, `analyze.out`, `gnu-image.txt`, `llvm-image.txt`,
`symbols.txt` and `inventory.tsv`, plus `build/<build>-1/qr.map`.

Each child has a 4 MiB output limit and the remainder of a 28-second
internal deadline. The outer timeout also covers JavaScript computation.
The largest selected member is 2,328,853 bytes. The limit applies per child.
Total heap use is unmeasured. Reads, mutations and comparisons
stay in process memory. The process owns the buffers, the synchronous
calls borrow them, and exit releases them on success or failure.

## What each comparison means

Each TSV has one header row. Addresses and file offsets have a `0x`
prefix except for the compact arrival pairs. Inventory line numbers
are one-based and include the header. Slots and exception record
indices start at zero.

| Output | Rows | Check |
|---|---:|---|
| [Slots](slots.tsv) | 32 | [Fields and records](records.cjs) and [cross-checks](evidence.cjs) join slot order, exact DIR64s, ownership, two callers and two bases. |
| [Entries](entries.tsv) | 16 | [Leaf audit](entries.cjs) checks local paths, definitions, byte sites, saves, result source, unwind and returns in two traversal orders. |
| [Cells](cells.tsv) | 4 | Two builds at two bases. Resolve the wrapper and the true nested import. Repeat the local caller counts. |
| [Graphs](graphs.tsv) | 2 | [Survey and loop](trace.cjs) check candidate flags, cut both users, list incoming edges and enumerate conditional loop states. |
| [Storage](storage.tsv) | 2 | Count RIP operands and writes. Compare caller slices ending at the load and CALL with and without the latter’s continuation. |
| [Timed events](events.tsv) | 152 | [Synthetic traces](controls.cjs) compare two coverage sets under the same 19 cases for each base, permission and operand form. Also assert 512 slot/peer transpositions. |
| [Bounds](bounds.tsv) | 18 | Separate mathematical index and effective address. Use signed and unsigned fixed-width BigInt operations, including wrap. |
| [Orders](orders.tsv) | 10 | [Permutations](orders.cjs) compare the running meet and union against a separate reduction. Check expected first-only errors and a two-node cycle with and without a seed. |
| [Costs](costs.tsv) | 12 | Enumerate visits, directory bytes, bitmap bytes, switch cases and search comparisons for six widths and two site counts. |
| [Mutations](challenges.tsv) | 18 | [Negative checks](challenges.cjs) change a field, ledger, entry, result or predecessor in memory after digest validation. Each must fail for its specified reason. |

The scripts are observers for these pins. They rely on the recorded
x64 instruction text, control edges and metadata. They do not decode
arbitrary bytes. The survey follows initial edges, both branch arms
and assumed returns. The leaf audit treats nonvolatile saves as opaque
and tracks local definitions. Value equivalence requires separate
reasoning. The event oracle
uses explicit expected sequences. The order oracle starts with supplied
facts. No model computes a general recovery policy.

## Validation and critical self-review

**Passed in the research workspace.** The JavaScript driver and all
seven supporting modules ran serially in one isolated V8 workspace
with in-memory readers for Git objects, archive members, hashes and
local projections. The driver compared all ten outputs byte for byte.
The checks rejected separately altered copies of `AGENTS.md`,
the Debug inventory member and a slot projection. A separate pass
checked Git blob identities, SHA-256 pins, the archive checksum and
all 209 members against its manifest. Each observer finished within
30 seconds. Repository transport and draft publication are separate
from these offline checks.

**Findings from review.** A defined EAX can hold the wrong value.
Require the count producer and reject a branch around it. The map
contribution can differ from final exception-record order. Use the
final index and two tool listings. A new predecessor can preserve
every candidate flag. Check arrivals separately. The Debug prefix
counts depend on the endpoint. Reproduce the earlier parser slice
before extending it to the cell. An earlier draft cited the instruction
after the Debug divide. The replay now checks both actual division
RVAs. The second #157 pin limits the historical guard claim.

**Not run.** The native Node/Git/tar process boundary and shell timeout
above were not exercised. The workspace supplied their input and
output interfaces in memory. No private input, PE reopening, Forge
build, formatter, lint, sanitizer, integration test, guest execution,
Windows comparison, qualification or hosted workflow was part of
this offline investigation. No product path or policy changed. The
review here is the author’s own.
