# BUILD.1-V.2 · Tooling candidate reconciliation

**Recommendation — ACCEPT for independent integration review.** The accepted
owner runs in the candidate module without a source adjustment. The combined
capture is deliberately **blocked and unqualified**. The tooling branch still
fails 13 assertions and has 29 changed active contracts. No successor is active.

[Reproduction and checksums](reproduction.md) · [Source delta](bindings.json) ·
[Receipt controls](audit.json) · [Qualification comparison](qualification.json) ·
[Raw evidence](evidence.tar.gz)

## What was integrated

The clean producer is a two-parent merge. The subsequent publication commit
contains the review bundle and two research index links. Its revision cannot
stand in for the producing revision. [Ancestry](ancestry.tsv) records full
commit, tree, ordered parents and subject for the integration and inputs.

| Role | Revision |
| --- | --- |
| Main and unique merge base | `d162439b4e30b2feffe8c388c75e24e6527afcff` |
| First parent, `codex/tool-r2-r3-base` | `555ef3de9486b372d7be9d2ac2e87e8d45042a28` |
| Accepted TOOL.R7 F1 assessment | `be3c2a73f3fc8895766e481a2ad04c04abb5ba20` |
| Standalone v5/v3 producer | `9d714ca5143b59d6401995bb652bb3b427136dd6` |
| Independently reviewed correction | `516efc832c220bebbe49f684df12c36d5f1afda8` |
| Second parent, [PR #127](https://github.com/RecastIR/forge/pull/127) including acceptance text | `18756d4e9f2d261aeaa7f3592bcf92881977cc7e` |
| Combined producer | `935fdc641b03f3afeccabfa1ceb7d7275a1bf589` |
| Combined tree | `fad0c0a4822fe7c660d191db4a084c28ab86b655` |

The live refs matched the requested pins before integration. F1's code is at
`8fe360b`, its assessment at `be3c2a7` and acceptance at `8671c2e`.
The four changes after `516efc8` on #127 are Markdown only. The merge preserves
all seven commits from #127, including both retirement generations.

[Three-way comparison](reconciliation.tsv) covers every path changed against
main, with Git mode, blob and SHA-256 for all four trees. A dash means absent.
Counting both sides of renames, the candidate changed 391 paths and #127
changed 43 (31 added, 12 modified). **No path changed on both sides.** Each
candidate path, including deletions, retains the candidate result. Every #127
path retains the approved bytes and mode. The independent tree comparison also
rejects unaccounted changes elsewhere. The only interaction requiring a decision
was the snapshot's use of the candidate module.

### Main advanced during validation

Before publication [PR #126](https://github.com/RecastIR/forge/pull/126)
advanced main to `827e96d753a96bbbc25a75735c802431c7b38947`. The candidate
and #127 stayed pinned. [Separate comparison](later-main.json) records
all 71 changes. None overlaps a branch edit or a direct observation source.
Twelve existing guarded files changed and nine new paths fall under guarded
roots. Incorporating that runtime and reference work would require a fresh
guard, applicability assessment and producer review. It is excluded here.

The three suites also passed on this later main (59, 66 and 78 methods),
with the original main's normalized diagnostics. Both validators matched its
form counts, validated the retained pilot on historical readback and found
zero changed active observations. All 17 protected hashes still matched.
The comparison below retains the exact original merge base.

## Module and executable identities

[Snapshot collection](../../../../tools/compilation-units/provenance.go) copies
the exact `tools/go.mod`, top-level Go files in `compilation-units` and
`internal/research`, and four LLVM inputs. This includes tests and inactive
platform files. It preserves `go 1.27`, `toolchain go1.27.4` and
`github.com/go-xml-experiment/xml v0.0.0-20261108153755-5b6beafd8ca9`.
Only `go.mod` differs from the 30 standalone inputs. The candidate's full
module, sums, 26 vendor files and separate private launcher module are untouched.

The [cold snapshot build](prepare.sh) used empty build and module caches,
`-buildvcs=false -mod=readonly`, CGO off, local Go and disabled workspaces,
proxy and checksum lookup. The snapshot has neither `go.sum` nor vendor files.
The module cache stayed empty. Independent `go list -deps` output agreed between
standalone, combined and extracted inputs on Darwin and Linux ARM64, including
standard packages. Each selects 14 project Go files, up from ten on the
candidate. Six compiled files changed and four were added, including the
platform-specific observer. The runner links no external module. Explicitly
selecting XML from this snapshot **failed** for a missing sum. The vendored
worker selected XML and retained its single pinned module dependency. This
establishes sufficiency for these selections only. Any new dependency requires
a fresh closure check. No second module definition or network fallback was added.

| SHA-256 | Before | Combined |
| --- | --- | --- |
| Runner input digest, standalone comparison | `f71345b0222ae10de9894439da12da4f3791699c8c0b22e428d881ce7a632089` | `98cb2a8b64747b68969cc94348445b393648cd223dcab7876f8f146705519032` |
| Snapshot runner, standalone comparison | `a352577796e0b430eab90ec078fdec5a9776f005babef78e582e5b5b54b25e42` | `bf167bbc547f53daf5d431a9bf5db88100dc3205b4c58e2595420cf0a611f248` |
| Sealed launcher, candidate comparison | `d8e43597fbb8dd969ff9668d96b2396b1c63076dc168d440259d7d793ca4d5af` | `ccfee0ae6a92eaef862060ee416c7c7a4881215503b83a9e6a40b8f8389d35c8` |
| Darwin ARM64 worker, candidate comparison | `9343dd030b35b89672c36c01c235e1afd2b1f4aae03461d13cc032f692ed0f0e` | Identical |

The authenticated archive, driver and installation identities are in
`checks/{candidate,integrated}.offline.json` in the archive. The Go driver
SHA-256 is `d4f87582b3289f95d5913feeda16a0682e6ec9ac37b48a600b32b00fb58b1b81`.
The 14 staged launcher files, eight selected files and standard library
identities match. The launcher embeds its new revision with `-X main.revision`.
The worker uses `-mod=vendor -trimpath -buildvcs=false`. Independent builds,
cached repeats, sealed jobs and live execution agree on its unchanged bytes.
The four worker target selections cover Darwin and Linux on amd64 and arm64.
Only the host worker was executed in this assessment.

## Source accounting

[Bindings](bindings.json) give both hashes, counts and per-file
`[before, after]` SHA-256 pairs for 28 sets. Empty file hashes in a delta mark
absence. [Full membership](membership.json.gz) gives every combined set.
Reverse the deltas for the candidate maps. Map digests use compact sorted JSON.
Directory keys end in `/` with an empty value. The distinct application and
runner source digests hash sorted `path NUL hex-sha256 LF` records.

| Policy or selector | Candidate → combined | Combined SHA-256 |
| --- | --- | --- |
| F1 reviewed files | 1,919 → 1,929 | `6e29543e2d5a34196efadddff775d31010f907bb165a74979e104634d14a2fa5` |
| Sealed files, plus 264 directories on each side | 1,800 → 1,810 | `ff2adb880a28bf962a80258eead4889095c606ad47f82a2450e3af6c0103803f` |
| Application projection | 1,798 → 1,808 | `d9abd614a55f509d6d501a3aa7e2f25f2f2a0af247ba08c683daf5ba5d4eaae6` |
| Worker including embedded inputs, each target | 54 → 54 | `68b56c8a56050b3fac9e07c2d084e4807757bc7da11962521f539f9bf55ff5c2` |
| Conservative BUILD.1-V inventory, map hash | 20 → 30 | `1565f5750662a71eeb42fed2214175724eb8460ee2d28e0e896d4fe8bd6d9eaa` |
| Ordinary applicability | 1,016 → 1,026 | `ebdfbaa1505b481ca1581a4d960a5d4d6e068b8bd56a5faa0d6769920a320759` |

[Assessment](bindings.go) reapplies the [F1 delta](../../tooling-architecture/tool-r7/f1-bindings.tsv)
to the original guard, checks all F1 owner identities, expands the
[guard roots](../../../../tools/internal/ctestsession/source.go) from Git and
compares both live receipts. The same ten additions and ten edits under
`tools/compilation-units` affect the guard, application, reviewed map and
ordinary applicability. Nineteen are Go files. The README also counts even
though it cannot compile. The application excludes the R2 contract and R6
handoff. The reviewed map adds 119 unchanged files beyond the guard. All five
memory owner lists, pilot, native differential, shared scalar, block recovery
and three build research scopes retain their candidate identities.

The [supplement](review-controls.json) names the four LLVM fixtures, five
retirement review programs and 16 integration scripts and test sources outside
that map. The expanded review has 1,954 files. This separate inventory leaves
the accepted guard and F1 comparison policy intact.

[Prospective producer bindings](prospective.json) reconstruct the narrower
R6.1 projection for each selected contract before applying its selectors to
both modern trees. Its shared inputs grow from 301 to 311. Each of 29
projections gains ten files and changes ten hashes, with the same delta.
[Per-contract records](qualification.json) give old and new identities and
form links. Future review must also cover the full R7 closure, registration,
configuration and run-specific products. These projections grant no authority.

## Receipt boundary

The source-bound build embeds revision, tree, source digest and
`forge-build1-native-mechanism-v5/forge-build1-runner-build-v3`. The five
preparation commands completed cleanly. The sole capture command checked the
revision. With `opt`, `llc` and `llvm-objdump` intentionally unselected,
preconditions blocked and both O0 and O2 stayed `not_run`. All eight experiment
rows remain present. The independent bootstrap returned 2 with
`native_qualified=false`. No archived runner was executed.

| Archived file | SHA-256 |
| --- | --- |
| `capture/producer/build.json` | `bc810b31fef2501f302953b68a6278b57cfb0dccda835467de43c298df369d3f` |
| `capture/producer/receipt.json` | `7a39eadd7f28ed1f5649355b0b9a6c70b123b85aecaa2451257d1b9519242009` |
| `capture/receipt.json` | `5ae5ccbd016c94cadc7b49cc41677ee71baf62441205060a32734f7ed6337dfe` |
| Verifier used for readback, identified in `checks/preparation.log` | `1a35c11244933c56144a0985b78b65991516d62b43027ff4520ec6ebb029340e` |

[Audit](audit.sh) invokes the nested preparation validator directly through
a test overlay. Its command timeout is 120 seconds, while the outer capture
reader expects 20. [Independent reconstruction](receipt_test.go.txt) uses
the unchanged [F1 reviewer](../retirement-f1/review.go) to check both retained
inventories, Git inputs, executable metadata and command traces. The intact
capture stayed blocked. All 25 F1 mutations were rejected as intended, including
rehashed traces and mixed generations. Both cross-checkout substitutions
failed. Replacing the executable with the standalone runner and refreshing both
inventories, output hashes and sizes reached and failed embedded identity
validation. The freshly built runner also refused the standalone manifest.

## Qualification attribution

The main and candidate runs preceded integration. [Comparison](qualification.go)
uses the same main reference for both validator modes on all three revisions.
It checks ordered method identities, cases, subtests, assertions, observed
values and complete verbose output. Only elapsed suite time and traceback
checkout prefixes are normalized. Raw logs and both hashes remain available.
The candidate failures also match the R7 ledger.

| Check | Main | Candidate | Combined |
| --- | --- | --- | --- |
| Coverage, 59 methods | Pass | **9 assertions failed in 8 methods** | Same failures |
| Qualification evidence, 66 methods | Pass | **4 assertions failed in 4 methods** | Same failures |
| Qualification, 78 methods | Pass | Pass | Pass |
| Changed active observations | 0 | 29 | 29, identical rows |
| Structural forms, stale / unqualified / unknown | 0 / 31 / 1 | 29 / 2 / 1 | 29 / 2 / 1 |
| Historical forms, same order | 7 / 24 / 1 | 31 / 0 / 1 | 31 / 0 / 1 |

There were no new or incidentally resolved assertions. For example, the two
coverage subtests for unavailable and missing inputs still see `stale` in
place of `unavailable` and `partial`. The evidence suite still derives zero
claims where it expects 13. [Exact failures](qualification.json) are under
`regression`. The two suites still exit 1. No expectations changed.

The source comparison independently expands the 134 active paths at each
revision and checks each changed identity against both validators. The 19
ordinary observations retain 16 differences from main each. The ten managed
memory observations retain 13 each. The three ordinary-only files are
`differential.py`, `evidence.py` and `test_native_differential.py`. No
imported path is a direct source of any of the 459 retained observations.
No direct contract was added, removed or revised. Broader applicability and
future producer inputs changed as shown above. Neither validator reported
validation errors or pending contract edits. Historical pilot readback
validated its original scope. These results leave current evidence stale.

## Local regression and preservation matrix

| Fresh check | Result and archive location |
| --- | --- |
| Go build, tests, race, vet and formatting | Passed. 213 top-level tests per run, 774 including subtests and seeds, no skips. `checks/{controls,go,race}.log` |
| [C01–C17](../retirement-f1/README.md#regression-coverage) | Passed. Six focused tests, 70 results including subtests. C17 includes nested Git and build contradictions in the receipt audit. `checks/{focused,witness,receipt}.log` |
| Compiled omissions and bounded fuzz | Both intact controls passed. Eight original and eight F1 omissions detected. Two 15-second runs with two workers completed 631,802 retirement and 966,578 sealed receipt executions. `checks/*omissions.json` and `checks/fuzz*.log` |
| Darwin ARM64 and Linux ARM64 | Darwin observer, ABI and lifecycle controls passed. Local network-disabled Linux verification passed 33 top-level tests, 160 including subtests. The Linux reader returned 2 for v3 and v4. `checks/linux.log`, `checks/v*-linux.json` |
| Source and ownership | 97 lifecycle observations, including provisioning and substitution controls. Four additional live substitutions (README, terminal test, inactive Linux observer and owner) each failed with exit 70. Restored execution matched. `tool/lifecycle.json` and `checks/substitution.log` |
| Managed and ordinary callers | Standard and external miniature Dev, Sanitize, Release and serial paths exercised. All 43 competing calls preserved protected trees. Nine guard tests include independent destinations and aliases. `tool/{live,reuse}.json` |
| Independent admission and historical comparison | 100 diagnostics, 40 shared decoding checks, 53 frozen and 87 additional controls, 3 retained reports, 34 inventory and 14 lazy controls. Direct and sealed replay agreed on 128 results, two expected summary failures and 35 stage rows. `checks/tooling.log`, `checks/stage-session.json`, `tool/{bare,protected,stages}.json` |
| Repository checks | Six trial-owner, 74 differential, 14 synthetic workspace, one worker selection and 18 style tests passed. The nine stage orchestration tests passed within the coverage run. actionlint, shell syntax, ShellCheck on the new wrappers, whitespace, `make format-check` and offline `make lint` passed. Existing C++ warnings remain, including an ignored cleanup return in `tests/unit/target.cpp`. `checks/quality.log` |

Before and after, all 45 original R7 entries, nine locally retained F1 files,
six retirement entries and nine correction entries verified. The two 69-entry
logs match. The 17 protected hashes agree on both main revisions, candidate, standalone
acceptance and combined trees. All 459 observation identities, 32 form digests
and 36 links were checked against preserved inputs. The R7, original BUILD
evidence, retirement and correction subtrees are respectively `9824638`,
`6d90ea5`, `02c0de5` and `79c3aa2`.

Verifiers rebuilt from each original producer and the integrated reader
retained the blocked v3, v4/v2 and standalone v5/v3 dispositions. Earlier
preparations remained `not_run`, the failed bootstrap remained failed and
three prior preflights remained blocked. The standalone audit reproduced its
retained report apart from the rebuilt verifier digest. See `checks/history.log`,
`checks/standalone-audit.json` and `checks/v*.json`. This is readback of the
original observations. No historical campaign was relabelled or repeated.

## Memory and Resource Safety

One goroutine owns the direct child and consuming wait. Non-consuming samples
are copied before the observer's storage can be reused. The first terminal
value stays fixed across authority, intermediate settlement, final settlement
and reap. Only the pre-seal owner can stop the group. Reap, absence check and
handle release cannot restore a failed retirement. Repeated calls are inert.
Capture owns the file-backed streams and withholds final hashes on failure.
The timeout witness retained the primary timeout despite authority exit 0 and
settlement/reap exit 7. It recorded one wait, no stop, permanent failure,
partial streams and an empty inventory.

After 12 repetitions, descriptor counts remained 5 on Darwin and 7 on Linux.
Goroutines remained at two on both. Go race instrumentation exercised the
Darwin packages and test helpers. Linux used ordinary instrumentation. The
one-second retirement budget bounds polling, with no kernel preemption
guarantee. Exclusive waits, normal SIGCHLD handling, group-contained helpers
and stable trusted-job paths remain assumptions. Sealed jobs retained their
own checkout locks and session retirement authority. Refusal confers no
cleanup rights. These controls do not settle guest process ownership.

## Decision and open obligations

Criteria 1–6 are supported by the exact import, offline closure comparison,
source and executable records, standalone replay and local controls. Criteria
7–9 are supported by the unchanged failure diagnostics, independent contract
comparison and historical checks. Criterion 10 requires the post-publication
comparison of local, remote and draft PR heads and the hosted run check. Keep
that observation on the PR handoff so this bundle never claims its own commit
as the tested producer.

Keep both PRs unmerged. Python retains production and aggregation authority.
Review the 29 mappings and wider applicability before any successor activation,
resolve the 13 regressions independently and collect fresh evidence under the
reviewed producers. No new production registration, performance or hosted
result is claimed. The [R7 transition prerequisites](../../tooling-architecture/tool-r7/transition.md),
trial cleanup, A1.EXEC.1 Disposition D, guest retirement, TOOL.R8 and BUILD.2
remain separate. All [BUILD1-NATIVE-1–7 and BUILD1-INTEGRATION-1–2](../README.md#explicit-qualification-obligations)
remain open. No full application, LLVM mechanism or translated guest campaign
ran. Strict AOT, macOS ARM64 production scope and Linux verification scope
are unchanged.
