# INT.2a evidence preservation

## Result and authority

The ten original artifacts required by F1 were available, unexpired and matched
their published byte sizes and SHA-256 values before selection. All eight
original INT.2 retirement comparison JSON results are retained without rewriting.
All eight historical comparisons reproduce offline, with **40 matches each and
byte-identical original/replayed results**. The existing v3 owner functions also
validate all 36 records, 18 scenario contracts and 196 input occurrences in each
of the four native runs.

This report is provenance and navigation. The original owner manifests,
`tests/differential/reference/execution_retirement.py`, the historical
`execution_observation.py` and existing CPU/MEM qualification reports retain
authority. No acceptance predicate, registry, workflow, ABI or production
behavior changes. Architectural acceptance and PR integration are separate
pending steps in the [decision register](decision-register.md) and
[baseline readiness record](baseline.md#int2a-integration-readiness).

The [preservation inventory](../../managed-fault-retirement-qualification/int2a-preservation.json)
records all original metadata, selection paths, individual retained-file digests,
source blob identities and limits. The
[validation record](../../managed-fault-retirement-qualification/int2a-validation.json)
contains exact executed commands, original/replayed identities, owner replays,
negative controls and measured resources. The
[checksums](../../managed-fault-retirement-qualification/int2a-SHA256SUMS)
pin the four retained ZIPs and both provenance/validation JSON files.

## Original artifact inventory and verification

Availability was checked through the connected GitHub artifact API on
2026-12-09/10 UTC (December 9 EST), before selection. All entries below had
`expired: false`. The complete `created_at`, `updated_at`, `expires_at`, API
association, original archive download URL and size remain in the inventory.
The first ten files are the **original INT.2 downloads**, recovered from its
workspace and independently rehashed against fresh API metadata; they were not
downloaded again. The last three were newly downloaded for the subsequent-main
addendum. No missing artifact was reconstructed from a summary.

| Original archive | Run / attempt | Artifact ID / name | ZIP bytes | Verified original ZIP SHA-256 | Expiration UTC |
| --- | --- | --- | ---: | --- | --- |
| baseline-regression | 48412475259 / 1 | `16342042098` / `regression-coverage` | 983,803 | `f8979186158dc20c4b3f4758860d29039aa4624b164aea8cd8b38a69ee4b8931` | 2026-12-16T22:29:17Z |
| ci4c-regression | 48413697546 / 1 | `16343672812` / `regression-coverage` | 981,738 | `5b91290b1cae495a0286ebbaacf45f87978b5a3bf71240993e4b6c23c15c022b` | 2026-12-16T22:40:45Z |
| baseline-dev | 48412475259 / 1 | `16341258787` / `native-timings-dev-a1` | 11,066,744 | `feb10a3429de1ae85c68375dac933807e3df43be61230963849c0ca894868428` | 2026-12-16T22:19:24Z |
| ci4c-dev | 48413697546 / 1 | `16342497321` / `native-timings-dev-a1` | 11,069,299 | `7d7b8066f1ff4abc879e08af89a6e96081c7e7ca4a638d7c1c13ff97b1dc0a52` | 2026-12-16T22:23:47Z |
| baseline-sanitize | 48412475259 / 1 | `16342236066` / `native-timings-sanitize-a1` | 32,881,469 | `d17cd707cff7a749054b83001880a8982d57dda8fd0a334fb6e8a14439a93b79` | 2026-12-16T22:24:57Z |
| ci4c-sanitize | 48413697546 / 1 | `16342442353` / `native-timings-sanitize-a1` | 32,883,451 | `80c5cd7e54ea3196907d97792422ca7ad4fc656315af088201ee31332070f293` | 2026-12-16T22:38:53Z |
| baseline-exec | 48412475259 / 1 | `16342845004` / `execution-retirement-windows-a1` | 1,927 | `88491d5a123750ebdf9cd88611db6ca7a4a557fb2808c5a87725784fe6149e02` | 2026-12-16T22:24:23Z |
| ci4c-exec | 48413697546 / 1 | `16343625555` / `execution-retirement-windows-a1` | 1,929 | `550dc03fdcf9501c8f2392e08dcbb7de4de65079eb297055765d3e552c264ec9` | 2026-12-16T22:29:45Z |
| baseline-wine | 48412475259 / 1 | `16341957058` / `wine-crt-stream-observations-a1` | 55,900 | `16fb3e73b1bbd6e3c67125678e403280118176265b5e032343634e6bd700ea78` | 2027-03-09T21:44:13Z |
| ci4c-wine | 48413697546 / 1 | `16340824445` / `wine-crt-stream-observations-a1` | 55,903 | `50f5d596b2e189bc838cfd52d915c69b4a96c2fde65ec8f5f16ebcf493dfe288` | 2027-03-09T21:50:51Z |
| main-regression | 48426558754 / 1 | `16348013329` / `regression-coverage` | 982,316 | `17768364c83a3ce7faabaa26e0fd5fcc8b894b4860faf87d3e648d25105068f0` | 2026-12-16T23:54:42Z |
| main-dev | 48426558754 / 1 | `16345589654` / `native-timings-dev-a1` | 11,067,992 | `8d2cd5e11b76468765012cb687e623c583a8d82cca2e48e4b3a1b78e63c40d68` | 2026-12-16T23:28:13Z |
| main-sanitize | 48426558754 / 1 | `16348302669` / `native-timings-sanitize-a1` | 32,882,560 | `bc4fb6e23dba0ddf7fe93470f4dc87eb796269e527b2a892590b5bd4d6fb50bc` | 2026-12-16T23:52:26Z |

The actual producer identities are:

| Producer | Tested revision | Source interpretation |
| --- | --- | --- |
| Shared baseline, run 48412475259 attempt 1 | `9f292d082051d93e8e5ef4d34335fce8ecc363fc` | Its own historical source and observation contracts |
| CI.4c, run 48413697546 attempt 1 | `39dd33d1e32ea6fbf4d25c3a33ba5f219325f858` | Actual synthetic tested merge; the API-associated PR head `2412343fa01da3f052721af02fcefd1df05ff212` is not substituted |
| Main, run 48426558754 attempt 1 | `cc591629aa864ebe3d7fdba9ea71fc079ccfc401` | Its own subsequently completed ordinary CI; never substituted into the original eight cells |

Both reference JSON environments independently record their run, attempt and
actual commit. Native manifests record run/attempt, revision/tree, preset/job,
Debug configuration, source and product identities, host inventory and sanitizer
configuration. These original records are preserved, not rebound to this PR.

## Retained packages and extraction method

| Package role | Existing owner location | Members | Retained ZIP bytes | Derived package SHA-256 |
| --- | --- | ---: | ---: | --- |
| retirement | [int2a-retirement-evidence.zip](../../managed-fault-retirement-qualification/int2a-retirement-evidence.zip) | 677 | 1,876,747 | `a7323f4dc8b86a7f891da9ecc00628d4644e49c38cb337a313fb516b20a6ba3f` |
| sources | [int2a-historical-sources.zip](../../managed-fault-retirement-qualification/int2a-historical-sources.zip) | 26 | 153,848 | `472d63fc830f8419bce1d37c20046b75c323d32cdf29b295823414291a3fd848` |
| supporting | [int2a-supporting-evidence.zip](../../guest-instruction-qualification/evidence/int2a-supporting-evidence.zip) | 60 | 4,151,036 | `1b9f0d60a1d9835fb081f94a85059115179d45fa89f0532631ce72edca3e8261` |
| replay | [int2a-replay-results.zip](../../managed-fault-retirement-qualification/int2a-replay-results.zip) | 52 | 73,446 | `a3c9da8e22f46d2d95fb5e4bab03abe73025371bc3aa446e580fefc5dca6725e` |

Total retained evidence, provenance, validation and checksums:
**6,787,075 bytes (6.473 MiB)**. This excludes the
Markdown report itself. The four ZIPs contain **815 inventoried members**;
the three embedded original regression ZIPs additionally preserve all five
original report members apiece, with each inner member's digest recorded.

Selection verifies each original ZIP's complete bytes against the fresh API
digest and size before reading members. Selected member bytes are copied
unchanged into deterministic derived ZIPs, grouped by original producer/artifact
label. The inventory maps each retained member to its exact original archive
member path, byte length and SHA-256. All original regression ZIPs are retained
byte-identically; their five-report inventories are not reduced to passing forms.

For native retirement, selection takes the **entire** `exec-retirement/RUN/`
directory from each native artifact. Each contains 166 files: its manifest plus
all 165 declared files, including the fixture bytes/metadata, producer, selected
and instrumented IR, scenario contracts, 36 records and every required stdout
and stderr (including empty files). Selection does not keep only the successful
reference-compatible paths. All nine native roots and both IR variants remain.

| Original native artifact label | Original member directory | Files retained | Native records |
| --- | --- | ---: | ---: |
| baseline-dev | `exec-retirement/run-00kbv93c/` | 166 | 36 |
| baseline-sanitize | `exec-retirement/run-oa3g0ql1/` | 166 | 36 |
| ci4c-dev | `exec-retirement/run-pt0qyvin/` | 166 | 36 |
| ci4c-sanitize | `exec-retirement/run-ldj0j5ok/` | 166 | 36 |

The retirement ZIP also contains both producers' original Windows and Wine
capture JSON, eight original comparison outputs under `original-results/`, and
the original INT.2 command/result log. Reference JSON embeds the complete raw
stdout/stderr, input observations, fixture/reference PE and source/tool identities
needed by the comparator. Original facts and stream digests remain intact.

Supporting retention keeps the three complete regression ZIPs; the original
`producer.json`, `inventory.json`, `required-tests.xml`, `stages.tsv` and
`memory-events.json` from all six applicable native artifacts; original gate
logs and source-applicability results; and subsequent API/job-log snapshots.
Main's retirement producer and manifest are retained for identity/inventory
inspection only, explicitly without claiming an additional comparison or a
complete main retirement replay closure.

### Four distinct identity claims

1. **Original downloaded archive identity:** the API's artifact ID/name, run
   association, original ZIP SHA-256 and retention metadata identify the input.
2. **Verification at selection time:** complete available ZIP bytes were hashed
   and matched before unchanged member bytes were selected. An independent
   review rechecked all 13 archive digests and all 705 selected artifact members.
3. **Retained derived package identity:** its own SHA-256 and member inventory
   identify the selected package. It is not represented as the original ZIP.
4. **Historical replay:** pinned retained bytes and historical source inputs
   produce exactly the pinned original comparison output, with original identity
   fields preserved. This is no new native execution or current qualification.

The existing v3 comparator requires the complete native run directory, not its
containing native-timings archive. The existing historical-evidence contract
allows retained receipts without unconsumed binaries. Accordingly the unrelated
memory executable/object payloads and unrelated Wine stream observations are
omitted. The old EXEC.2b.2 v2 replay path, which explicitly pins its original
full archive, remains unchanged with all of its existing retained archives.

After original native/Wine ZIP expiration, this package alone cannot independently
recreate or recheck the original whole-archive-to-subset relationship. That
relationship is a recorded, reviewed extraction observation. The original digest
plus subset **cannot reconstruct the original archive**. All selected bytes and
the required complete retirement inventory remain independently verifiable.

## Historical source prerequisites

The retained historical-source ZIP follows the existing EXEC owner source-snapshot
pattern. It includes each producer's original raw Git commit object and twelve
source files: six native-owner/fixture identities, the independent reference
assembly, the comparator, and its four import dependencies (`crt_streams`,
`provider_pair`, `lifecycle`, `protocol`). Every file has its source revision,
Git blob identity and SHA-256 in the preservation inventory. No source check is
removed, patched or redirected to current main.

Both comparator versions have SHA-256
`6fac7c337f750ac2154274f0d45f82031aeecfe35beeb2127486c794cf4ecbb9`.
The original CI.4c comparisons ran from `cc59162`'s checkout; all twelve retained
source files are byte-identical at its actual producer `39dd33d`. Offline replay
uses that actual producer snapshot. Baseline uses its own `9f292d0` snapshot,
including the older generator. No applicability waiver is involved.

This is the exact source-file closure required by this data comparison, not a
complete buildable checkout or Git-history bundle. The original commit bytes
hash to their exact Git commit IDs, and selected source blobs retain their exact
identities. Full source/applicability operations outside this closure still need
the existing repository history or owner bundles. They are not simulated by
this package. Replay requires Python 3, ZIP extraction, `sha256sum`, `cmp` and
Git only for optional commit-object identity inspection; no network, macOS,
Windows, Wine, compiler or native executable is required.

## Exact offline replay commands

Run from a complete checkout containing this PR. Only committed retained files
are copied into the temporary replay directory; no original workflow ZIP is
downloaded. The initial checksums are mandatory. The retained validation record
has the absolute commands actually executed in the clean Linux temporary tree.
The commands below reproduce the same eight cells at a caller-chosen temporary
path, preserving source checks and full input inventory.

```sh
set -eu
int2a_repo="$PWD"
int2a_owner="$int2a_repo/docs/research/managed-fault-retirement-qualification"
sha256sum -c "$int2a_owner/int2a-SHA256SUMS"
int2a_work="$(mktemp -d)"
python3 -m zipfile -e "$int2a_owner/int2a-retirement-evidence.zip" "$int2a_work/retirement"
python3 -m zipfile -e "$int2a_owner/int2a-historical-sources.zip" "$int2a_work/sources"

compare_cell() {
  producer="$1"
  preset="$2"
  reference="$3"
  native_run="$4"
  reference_artifact="$5"
  cell="$producer-$preset-$reference"
  python3 -B "$int2a_work/sources/$producer/tests/differential/reference/execution_retirement.py" \
    "$int2a_work/retirement/$producer-$reference_artifact/execution-retirement-$reference.json" \
    "$int2a_work/replayed/$cell" --compare-native \
    "$int2a_work/retirement/$producer-$preset/exec-retirement/$native_run"
  cmp "$int2a_work/retirement/original-results/$cell.json" \
    "$int2a_work/replayed/$cell/execution-retirement-comparison.json"
}

compare_cell baseline dev windows run-00kbv93c exec
compare_cell baseline dev wine run-00kbv93c wine
compare_cell baseline sanitize windows run-oa3g0ql1 exec
compare_cell baseline sanitize wine run-oa3g0ql1 wine
compare_cell ci4c dev windows run-pt0qyvin exec
compare_cell ci4c dev wine run-pt0qyvin wine
compare_cell ci4c sanitize windows run-ldj0j5ok exec
compare_cell ci4c sanitize wine run-ldj0j5ok wine
```

All eight explicit invocations are required. Successful execution of one cell
does not cover a missing configuration. `cmp` is mandatory, including for the
independent reference association: a numerically successful comparison alone
does not identify the historical matrix cell. The clean replay also checked all
703 individual retirement/source member hashes before and after its controls.
No `FORGE_*` or `GITHUB_*` context was injected; the validation subprocesses had
those variables removed. No retained binary was executed.

## Original and reproduced comparisons

Original comparison files are in `original-results/` of the retirement ZIP.
New outputs and stdout/stderr are separately in `results/` of the replay ZIP.
All original scope, producer, reference and comparator fields match exactly.
There are no incidental path/timestamp differences in these eight comparison
JSON files, so no normalization was needed. New command logs and timing records
have their own paths/timestamps and are not substituted for original outputs.

| Matrix cell | Original result | Reproduced result | Byte-identical | SHA-256 of each original and reproduced JSON |
| --- | --- | --- | --- | --- |
| baseline-dev-windows | 40 / passed | 40 / passed | Yes | `cbc895f3ea4051993c2aca0b44746d0806573ca15ed6809f3e1af293bec36448` |
| baseline-dev-wine | 40 / passed | 40 / passed | Yes | `b161241ac151074d1797854561a9c2f8702ed9de0f4740d175f600e000166174` |
| baseline-sanitize-windows | 40 / passed | 40 / passed | Yes | `079ba8f519e08f28a57f874025900724163b71749f8bb1c11cde18169da715c7` |
| baseline-sanitize-wine | 40 / passed | 40 / passed | Yes | `9e329b6b92c07e5875e6811e9f72976d77a25ed71bc34893187d89ca8b548929` |
| ci4c-dev-windows | 40 / passed | 40 / passed | Yes | `3640326c6df86478a2cc16e6a681ef6c17a8c6b0349e4980a0f976a83154e06e` |
| ci4c-dev-wine | 40 / passed | 40 / passed | Yes | `f261c4cd37101c77e91923bdfeea5f4122cb457b548c0c0caa7e9ca589867d7a` |
| ci4c-sanitize-windows | 40 / passed | 40 / passed | Yes | `6992988d9abc7018d682edb703820f87f4d094be4c48072606db59f54556f05e` |
| ci4c-sanitize-wine | 40 / passed | 40 / passed | Yes | `45a3aa7c8cf853d7bf5d64fce69aa9c521bce7982150486ec28e266e08450201` |

The successful comparisons concern direct/indirect/runtime/initializer
result/effects/last-error observations. They do not independently establish
Windows terminal-fault internals, complete cleanup-failure policy or application
compatibility. The additional owner replay validates all original scenarios
under their original v3 contracts; it creates no new native observation.

## Bounded negative controls and enforcement boundary

Eleven controls were run on disposable copies, then the original retained
member hashes were rechecked. **Seven were rejected by the unchanged comparator;
four were accepted by the comparator but rejected by mandatory `cmp` against
the pinned original cell result.** None passed the complete documented historical
replay procedure. Complete commands, mutations and diagnostics are retained.

| Control | Comparator exit | Pinned original-result `cmp` exit | Complete historical replay outcome |
| --- | ---: | --- | --- |
| missing-record | 1 | Not needed | rejected; existing comparator |
| missing-configuration | 1 | Not needed | rejected; existing comparator |
| substituted-producer | 1 | Not needed | rejected; existing comparator |
| coherent-substituted-producer | 0 | 1 | rejected; pinned original result comparison |
| changed-reference-identity | 0 | 1 | rejected; pinned original result comparison |
| mixed-producer-observations | 1 | Not needed | rejected; existing comparator |
| altered-reference-output | 1 | Not needed | rejected; existing comparator |
| truncated-reference-record | 1 | Not needed | rejected; existing comparator |
| incomplete-scenario-inventory | 1 | Not needed | rejected; existing comparator |
| wrong-native-configuration | 0 | 1 | rejected; pinned original result comparison |
| wrong-reference-association | 0 | 1 | rejected; pinned original result comparison |

The altered-output control changes the reference return from 42 to 43 while
updating its stream digest and decoded observation; it reaches the semantic
comparison and fails. The truncated-record control recomputes its byte digest
after truncation and still fails the required 120-byte record contract. The
coherent producer substitution recomputes all internal manifest/record hashes;
the exact original-result identity check rejects it. Wrong-preset and wrong-
reference controls supply complete, internally valid alternative captures.

**Existing-interface deficiency:** the standalone comparator checks internal
native/reference integrity, source compatibility and observations, but does not
pin the caller's expected historical run/revision/preset/reference selection.
It accepts those four coherent substitutions as different successful comparisons.
This task records that limit instead of claiming eleven comparator rejections or
weakening a predicate. Pinned package/member identities plus exact original-result
comparison enforce this fixed historical matrix using existing integrity tools.
If a single-command historical interface is required later, the smallest
owner-specific correction is reviewed expected producer/run/attempt/preset and
reference identity arguments in the existing EXEC interface. No such code or
acceptance change is made here.

## Supporting qualification and applicability

| Conclusion | Durable evidence retained or reused | Capability of this retention |
| --- | --- | --- |
| Thirteen ordinary named claims | All five original reports in each complete regression ZIP, ordinary acceptance lists, producer/stage/environment bindings and gate logs | Original result inspection and pinned byte integrity. Complete ordinary executable/reference stage replay is not supplied. |
| Five managed-memory named claims | Original `cpu3e-memory-events.json`, both native `memory-events.json` receipts and producer/test inventories for each run | Original result/receipt inspection and integrity. No hosted-context impersonation or full binary-dependent owner requalification. |
| MEM.G10 bounded immutable execution | Complete original native JUnit/inventory and successful `lift`, runtime/admission/guest tests, original ordinary gates, existing durable G10 owner report | Historical test/acceptance inspection. No executable-mutation expansion or hostile embedding-host guarantee. |
| Native environment and instrumentation | Original nested/top-level producers, host inventories, presets, compiler/linker/tool identities and instrumentation flags | Exact historical environment inspection; matching source alone never substitutes for environment applicability. |
| Integrated EXEC.2b.2 observations | Four complete v3 native inventories, four independent reference captures, original eight comparisons and source closure | Full historical comparison replay plus owner trace revalidation; no new native run. |
| Source applicability | Original machine-readable applicability outputs and existing source-bound owner evidence/bundles | Original conclusion inspection and unchanged provenance. Wider historical applicability replay still requires existing Git history. |
| Resource/IO/FS earlier observations | Existing durable owner evidence, plus original INT.2 validator/applicability output retained for navigation | Original failed observations stay failed; source-changed records do not become current qualification. No duplicate underlying owner store. |

Native Dev and Sanitize both used Debug. The sanitizer producers explicitly
record `generated_objects_sanitized: false`; compiler/runtime/harness sanitizer
configuration does not imply instrumented generated guest objects. Windows
references record Windows Server 2022 AMD64. Wine records its separate Linux,
Wine 8.0 and container identities. Those roles remain distinct.

## Subsequent CI, limitations and resources

The [chronological addendum](qualification-reconciliation.md#int2a-chronological-addendum)
records completed main run 48426558754, its actual producer and bounded selected
claims, and PR #96's independent publication failure. CI.4c's existing archive
validator still reports zero experiments, environments, interpretations and
runner minutes. C02–C04 stay provisional. No research workflow or rerun was
requested. Earlier incomplete observations remain historical facts.

Measured final selection pass: 1.254399 seconds wall, 1.156161 seconds process
CPU and 94,164 KiB peak RSS. Clean replay/control session: 2.594771 seconds
wall; eight comparator calls: 0.925223 seconds wall / 0.921177 seconds child
CPU; four owner trace replays: 0.194280 seconds wall; eleven comparator control
calls: 0.989053 seconds wall; replay coordinator: 0.699462 seconds process CPU,
16,720 KiB peak RSS. These are identified measured intervals, not a fabricated
total session-time estimate, and the coordinator/child figures must not be
mistaken for one exclusive clock.

The ten original ZIPs account for 89,982,163 bytes reverified without a second
download. Three subsequent-main downloads account for 44,932,868 bytes; total
original ZIP bytes verified are 134,915,031. Four compact retained ZIPs plus
provenance/replay/checksum records use the size above. New dedicated hosted
experiments, hosted reruns, local native executions, application builds and broad
campaigns are all **zero**. Ordinary PR publication, when performed, is tracked
separately in [coverage](coverage.md#int2a-validation-and-publication), with actual
workflow state and runner usage; it is not a research experiment or implied pass.
