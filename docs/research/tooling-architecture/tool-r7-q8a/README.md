# TOOL.R7-Q8a · Which offline results survived the Q5 merges?

**No new blocker from #140 or #141.** All three offline results survive
at `065524b`. Q5b's publication scope excludes the wider branch, but its
consumed inputs match. **Next action** — obtain the authoritative reservation
record or approved read-only interface required by Q3b. Keep Q3b parked
and the Darwin observation unissued.

## Landed candidate

December 16, 2026 · C = `codex/tool-r2-r3-base` at
`065524b6a6b26992f14b436b981ce2d1e7f24587`, tree
`517b9594503333002c548fd46d6ddd8d65b108ca`. Git IDs are abbreviated
below. File and map digests use SHA-256 prefixes.

| Step | Ordered parents | Tree | Change from first parent |
| --- | --- | --- | --- |
| #136 `482f269` | `ffecb4d`, `368cba2` | `0164e52` | Seven hostreservation files, 44 Q4a files and four discovery or decision edits |
| #138 `9fb0316` | `482f269`, `ff32140` | `6f5947d` | Two ci-local pages |
| #140 `7179ade` | `9fb0316`, `c3960bd` | `aad9da6` | 128 Q5a files and the tooling index |
| #141 C | `7179ade`, `8caa8ed` | `517b959` | 54 Q5b files |

No merge-only paths, modes or blobs. None of the 185 paths after #136
enters the 28 selections, direct contracts, common inputs, campaign roots
or capture filters.

### Reusable within original scope

Each published subtree matches C. These retained claims need no new proof.

| Owner and evidence | Revisions and shared subtree at publication and C | Claim retained |
| --- | --- | --- |
| TOOL and Python · [Q4a.1](../tool-r7-q4a/README.md) | Measured `ffc1f66`, omission controls `e6b27a1`, publication `368cba2` · `75ea20e6bf7a` | 2,737 synthetic verdicts (`b12110f459e8` expanded) and 24 adverse checks. Publication added omission mode. Writer package, model and reader match the measurement. |
| Test owners and Python · [Q5a.2](../tool-r7-q5a/evidence/README.md) | Reader `e23cc99` → `c3960bd` · `6e234729c6e8` | Ordered receipts and 132 controls (`dcbac62a3bb2` verdict). The separate [failed watchdog witness](../tool-r7-q5a/evidence/watchdog.json) accounts for 730 obligations, zero launches among 72 blocked. Parent and jump successes are simulations. |
| TOOL and budget reader · [Q5b.3](../tool-r7-q5b/README.md#review-pins-and-result-identity) | Claims `196b901`, measured `e5a72ae` → `8caa8ed` · `08b19ace51bb` | 37 decisions, 34 enqueues across 46 cases, seven claim controls, 1,765 ledger lines (`273a073f4257` expanded). A 2 ms wait exhausts 1 ms slack. Three stress watchdog misses stand. No live admission credit. |

| Verified source map | Roles / references / unique blobs | Inputs matching C |
| --- | --- | --- |
| [Q5a](../tool-r7-q5a/sources.json) | 31 / 2,485 / 1,200 | 465 at #136 and 67 measured Python files |
| [Q5b](../tool-r7-q5b/sources.json) | 12 / 70 / 68 | 24 at #138, 15 at Q5a publication, 16 measured Python and six Go files |

Other roles retain their own pins. #137 and #139 stay external.

**Static refusal prediction.** The ten changes from `e5a72ae` to publication
fit [publication scope](../tool-r7-q5b/publication.py#L107-L124). C adds
111 disallowed paths and two merge subjects without `[skip ci]`.
From #138, 129 of 183 paths fall outside [Q5b](../tool-r7-q5b/bindings.py#L69-L73).
Neither guard was run on C. A wider publication claim needs fresh TOOL
review of its scope and pins. Preserve both guards.

For example, [applicability.json](../tool-r7-q5a/applicability.json) is
absent from `8caa8ed` but identical at C and `c3960bd` (`32a7ee115abc`).
[Audit](../tool-r7-q5b/audit.py#L98) calls [contradictory](../tool-r7-q5b/inventory.py#L357-L365),
which reads the [separate checkout](../tool-r7-q5b/bindings.py#L20-L40)
to check the original watchdog ZIP (`931314f42c3b`). Its 47 launches
contradict the block at `release/inputs#0`. All four stream commitments and
both upstream verdict hashes match.

### Source and contract reconciliation

Apply [Q2a.1 deltas](../tool-r7-q2a1/evidence/sources.json) to [Q2a](../tool-r7-q2a/evidence/membership.json.gz),
then add [Q4a's seven package files](../tool-r7-q4a/evidence/impact.json)
and their guarded directory. All 28 final counts and digests match C.

| Selection | Q2a.1 → #136 = C | Digest at #136 and C |
| --- | --- | --- |
| Reviewed | 1,942 → 1,949 | `ae7934e08a02` |
| Application | 1,821 → 1,828 | `7454c7062583` (map), `59b7a567cedf` (launcher encoding) |
| Guard files + directories | 1,823 + 264 → 1,830 + 265 | `0230706f40e2` |
| Ordinary applicability | 1,039 → 1,046 | `d2265009ecd0` |
| Common prospective | 339 → 346 | `db28221dceea` |

The common map is separate. The other 24 selections match Q2a.1.
The tools tree is `a258701eba86`
from `ffc1f66` through C. [Sealed bootstrap](../../../../tools/sealed-ctest.sh#L63-L81)
uses 13 archived paths plus a generated module (`00dce77c503c`), distinct
from the worker module (`935f29e8b4af`). Eight bootstrap inputs and 54
worker inputs per Darwin/Linux amd64/arm64 target match. The launcher
embeds its revision. Product equivalence remains unresolved.

The [459 catalogue records](../../../../tests/differential/qualification-associations.json)
name 134 paths. Recorded maps hash to `5dc99388cac1`, current bytes to
`c475f0ac9c37`. All 459 already differ at `tests/CMakeLists.txt`.
None of the 134 paths changed after #136 or on the main side. All 52
differences predate Q5.
The 29 linked contracts have 36 links to 29 distinct forms. All 29
prospective identities changed at Q4a and still match its projections.
**Zero successors activated.**

## Main side only

A = `d162439b4e30b2feffe8c388c75e24e6527afcff` is the unique merge base
with M = `827e96d753a96bbbc25a75735c802431c7b38947`. A → C adds 791,
edits 77, deletes `policy.go` and `xml_compat.go` from `tools/ctest-junit`,
and moves `lift.go` and `lift_test.go` from there to
`tools/internal/ctestadmission`. The 874 paths including both rename ends
are disjoint from A → M's 56 additions and 15 edits. No mode changes.

All 71 old/new digest pairs match the [main delta](../../compilation-units/integration/later-main.json).
Twelve guard edits and nine additions affect nine selections. The other
three documentation edits and 47 CRT research additions include indirect inputs.
Counts below apply each current selector separately to A and M.

| Owner | A → M dependency change | Fresh proof required on integration |
| --- | --- | --- |
| TOOL and qualification | [Application](../../../../tools/internal/ctestsession/source.go) 1,712 → 1,721, ordinary 930 → 939, pilot 839 → 848. All three, guard and reviewed see the same 12 edits and nine additions. Guard adds `tests/differential/reference/stricmp/`. | Re-enumerate files and directories, bind the new launcher and independently reassess ordinary and pilot receipts. |
| BUILD | `runtime.h` and `service_signature.h` change the nine-input [ABI](../../../../cmake/native_target.cmake) digest `c5674f92738a` → `17d25699d5e6` and 39-input [archive header](../../../../cmake/native_archive.cmake#L15-L35) digest `eea53c390e4c` → `2fa744197e5f`. `msvcrt.cpp` changes its member too. | Reconfigure the target and `native_abi.c` probe. Check generated IR, both runtime and startup inventories and archives, CLI linkage and the runtime contract and memory qualification tests. |
| BUILD and differential owners | [Native shared sources](../../../../tests/differential/native.py#L481-L489) see both headers and `msvcrt.cpp` (3/102). Lifetime capture sees probe and headers (3/147). Native follow-up and benchmark also see `msvcrt.cpp` and `runtime/README.md` (5/222 and 5/195). | Rebind native products and reassess each affected capture. [Campaign](../../../../tests/differential/campaign_evidence.py#L27-L49) inherits probe and headers via CPU3d (3/129). Revalidate probe and reference inputs. |
| Test owners and TOOL | [Driver discovery](../tool-r7-q5a/drivers.py) adds `test_legacy_stricmp` in native executable (46 → 47) and service ABI (5 → 6). Imports adds `test_legacy_comparison_requires_managed_entry` (20 → 21). Console stays 53. | Re-expand ordered calls, subtests and effects, reconcile receipts and recompute affected queues and margins. Keep main's 100 executable/console methods separate from #129's 101. |
| Python reference owner | [WindowsMathErr and WindowsDynamicTLS](../../../../tests/differential/reference/reliability_expectations.py#L167-L193) still use the default `(42, b"", b"")`. Adding a method to `Native` changes the whole-file hash of `test_executable.py` from `fa47d2a78190` to `d95d841c760b`. | Keep the expectation. [Rebind](../../../../tests/differential/reference/reliability_expectations.py#L261-L274) `crt-matherr-direct.exe` and `executable-dynamic-tls.exe` to the new owner hash and PE manifest. Neither the direct catalogue nor the reliability workflow filter lists the file. |

**CRT chain.** `stricmp_fixture.py` assembles `executable-stricmp.s` and
uses verified variants. `stricmp_comparison.py` imports
[Stage 1 verification](https://github.com/RecastIR/forge/blob/827e96d753a96bbbc25a75735c802431c7b38947/docs/research/application-workloads/a2-crt1/stage1/verify.py),
reads the Windows ZIP (`27af7b0dc7e8`) and result, then checks generated
`corpus.h` against the producer before compiling `stricmp-observer.cpp`.
The 13-entry ledger (`3f724191fba3`) binds all five new reference files
and five unchanged helpers. Preserve run `49121648299`, attempt 1 as
reference-only. Recheck the chain and observe the new comparison separately.

**Workflow owners.** On M the [24/30 filters](../../../../.github/workflows/ci.yml#L271-L298)
select the service header for compatibility and both headers for query.
C selects the packaging script for both and `coverage_report.py` for query.
Only C hits shared-scalar's eight pathspecs (`tools/go.mod`). M's headers
select full macOS lint. Two integration helpers change include inventory.
Recheck filters, guarded PE packaging, the Release graph and differential
uploads on the true diff. C adds `baseline/*.ll` and `o2/*.ll` under the
evidence root. Neither glob selects repository sources.
Q5a's candidate roots see seven additions and four edits on M. Review
the design guide binding shared with Q5b separately from workload changes.

**Unresolved.** Combined membership, products, timings and observations
require a future tree. Q8 still needs prior proofs through Q7 and independent
review. Python retains qualification authority. CTest owns scheduling and watchdogs.

## Holds and reproduction

Preserve the [inherited failures and holds](../tool-r7-q3/integration.md#contract-and-dependency-impact)
and [custody exclusions](../tool-r7-q3-0a-acceptance/README.md), including
both quarantines, claims, aliases and former scratch. #132 (`398bf64`)
remains **failed, incomplete, UNCONFIRMED**. Its diagnostic producer
`6929490` measured #129 (`7f29434`). #133's development subject `8da7ece`
precedes its acceptance record `828095c`. Keep both application drafts
frozen and #112 suspended. The [20 historical roles](../tool-r7-q5a/historical.json)
retain their own runs, attempts and gaps. The absent `58cb82a` test merge
remains metadata-only. Preserve application F2, Disposition D, nine coverage
and four evidence failures, A1.2's native-action mismatch, BUILD obligations
and the 81/82 Release failure. Keep the 57-name filter distinct from the
89-name application graph.

<details>
<summary>Reproduce the static comparison and check its limits</summary>

Use a clean detached C with the named objects. Resolve the abbreviations
above with `git show -s --format='%H %T %P'`. Use each merge's parents
and their merge base to compare path, mode and blob in `git ls-tree -r`.
No merge operation is needed.

```sh
D=docs/research/tooling-architecture
git merge-base --all 065524b 827e96d
for pair in d162439..065524b d162439..827e96d ffecb4d..482f269 482f269..9fb0316 9fb0316..7179ade 7179ade..065524b e5a72ae..8caa8ed 8caa8ed..065524b
do
  git diff --name-status -M "$pair"
  git diff --name-only --no-renames "$pair" | wc -l
done
for dir in tool-r7-q4a tool-r7-q5a/evidence tool-r7-q5b/evidence
do
  (cd "$D/$dir" && shasum -a 256 -c SHA256SUMS) || exit 1
done
```

- All 43/28/16 entries passed. Use `git cat-file --batch` to hash each
  role's blobs at its own pin. Q5a maps path → blob → SHA-256, Q5b maps
  path → SHA-256. Check Q5a freeze digests and indexes, Q5b comparison
  files and expanded gzip hashes, including the preserved Q5b.2 streams.
- With `python3.12 -I -B -S`, use [impact.py](../tool-r7-q4a/impact.py)'s
  `restore`, `files`, `sha` and `summary` on tracked data. Replay the
  [original selections](../../compilation-units/integration/bindings.go#L345-L372)
  by path, retaining directory markers. Hash the ID → source-map hash
  dictionary twice, once recorded and once from disk. For each linked
  contract overlay actual direct files on the common map, preserving
  catalogue form order. Use [Q5b's selectors](../tool-r7-q5b/bindings.py#L69-L115)
  on each separate diff. Parse driver classes and defaults with `ast`.
  For CMake, concatenate `path:sha256\n` in ABI list order or sorted archive
  order, then SHA-256. Include recursive `runtime/include/*.h`, `runtime/src/*.h`
  and `runtime/src/*.def` plus the seven fixed archive inputs.
- Outside C, the index and this report miss both candidate maps. Their
  shared roadmap input changes from `d85782475820` to `0da6a0817877`
  solely for the Q5b link. Retain the old pin and review that binding
  separately before citing a new revision.

Both branch tips and PR heads matched before and after review
(`git ls-remote`). Visible sessions and processes showed no competing
Forge work. One of two development slots, zero heavy allocations.
[Darwin sampling](../tool-r7-q4a/validate.py) peaked at 1,366,540,288 bytes
combined RSS (self plus child high-water 1,465,516,032). Incremental scratch
including checkout, Git metadata and object growth stayed below 700 MiB.
Neither 1.5 GiB alarm nor 2 GiB ceiling was reached. Sampling can miss
short peaks. No regeneration, synthetic run, reservation inquiry, enrollment,
native or guest execution, CI, qualification or merge.

</details>
