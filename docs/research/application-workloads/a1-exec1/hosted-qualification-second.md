# A1.EXEC.1 — second authorized ordinary qualification attempt

**Disposition: blocked.** Full quality, Dev, Release baseline/O2 workspace execution
and independent Windows/Wine references passed. Sanitize failed one existing
synthetic evidence test. Its failure correctly withheld the tested-producer receipt
and Debug differential execution. The aggregate gate failed. The first allocation
and its observations remain [retained unchanged](hosted-qualification.md); neither
allocation establishes complete A1.EXEC.1 qualification.

The shared test-fixture correction is already published in
[A1.CPU.2 PR #107](https://github.com/RecastIR/forge/pull/107). This branch does not
import it or publish a competing implementation. The exact pending patch and its
independent temporary-copy validation are [reviewable here](evidence/pending-shared-correction.json).
The user's section 21 excludes unmerged CPU2 implementation changes; admitting
this existing test-only correction requires an explicit exception or prior owner
integration. No third allocation, automatic retry, merge or A1.2 execution is authorized.

## Authorization and producer identities

The maintainer authorized one additional ordinary run on corrected head f99c258.
A content-identical trigger commit started
[run 48811671507](https://github.com/RecastIR/forge/actions/runs/48811671507), attempt 1.
No run was active, queued or waiting at the preflight; only draft PR #106 was then
visible. This allocation did not authorize another run after failure.

| Boundary | Exact identity |
| --- | --- |
| Originally inspected baseline | `d180526b10b5eab2ec470d9bc9688802b03aa2af` |
| Original implementation | `7a39dede041e1505df2047a29d45044c49a83f0d` |
| Corrected approved head | `f99c25856272e3e671cdc9081b89f7aa3ea9916a` |
| Content-identical trigger head | `3262d39155f6dcc07a891208b17e96f4198bf7a6` |
| Tested merge producer | `3a3f9b46430d4fd0b3c2b1d9193cea5ddd3d2065` |
| Approved and tested tree | `8eef02d07ae82d4fc6cd18647ea633cacdfe2bea` |
| Actual main, rechecked after settlement | `699f6fab47661722377cbd0d5a6c012d49cde258` |
| Fixture artifact | `16536257935` |
| Tested Dev Forge SHA-256 | `46bc4f5d8ee720153e271802c950768f49f3c7e721c14604c2c19bd1129fc842` |

The owner run ID is
`48811671507-1-3a3f9b46430d4fd0b3c2b1d9193cea5ddd3d2065`.
The [source-bound summary](evidence/second-hosted-run.json) retains approval,
producer, host, product, corpus, case and lifecycle identities. Records published
after this run are not substituted for its tested source revision.

## Actual observations and acceptance

Fourteen of sixteen jobs succeeded. Only `macos-sanitize` and `regression-gate`
failed. Linux quality and the macOS presets/quality allocation passed; full macOS
analysis covered 156 translation units, including the newly registered workspace
harness. Release and Xcode presets passed. The first attempt's analysis-owner
omission is resolved in this actual run.

Dev CTest passed **86/86**, without skips. Sanitize passed **85/86**, without skips;
its failing Python archive test is described below. All **26** mandatory negative
differential tests passed. Release reported 77 passing cases, 16 reference-only
cases and two existing blocked cases, with no case failures or errors. Debug
differential execution was skipped following Sanitize failure: zero executions and
95 missing-suite errors. No successful Debug observations are claimed for this run.

The `workspace/checked` Release baseline and O2 products passed through the existing
`coverage_report.inspect_result`, `workspace.accept` and `validate_controls` owners.
Two native products performed **eight** normal guest invocations and **eight**
adverse-control processes. Each product reinitialized all 11,184 bytes four times
in one admitted backing occurrence, using fresh observation activations around
the existing generated checked-entry invocation. Full64 returns and complete
before/after bytes match the independent fixture expectations; only the first
eight workspace bytes change. All payload, unused suffix, guards and reserved
bytes remain intact. The raw observations remain losslessly retained.

The exact Release fixture PE hash is
`5b96e534e4add490284c2f2b7902d586b11453968c87d8e4dfc657131712dadf`.
Its descriptor binds base `0x140000000`, workspace RVA `0xe040`, extent 11,184.
The Debug fixture PE hash is
`d0b6a4b03640eb652622cef11c7b1b0b54f681deee2ae04886798772ddf4f4f7`.
These synthetic fixture identities are distinct from the frozen zlib PEs.

Actual independent Windows AMD64 10.0.20348 captures passed for both exact fixture
PEs, with exit zero, empty stderr and confirmed process termination. The existing
reference validator accepted producer, input, stream and lifecycle bindings.
Both Release native streams equal their corresponding Windows stream byte-for-byte:
179,048 bytes, SHA-256
`42d45c8deb226fb429f849cf8a010a61842de61e7d1acc6d8c9c4ef537173ccc`.
Wine references also passed. The Debug Windows capture is retained but is not a
substitute for missing current Debug native execution.

The aggregate ordinary owner refused positive evidence admission. Its IMUL and
thirteen other required ordinary claims have current-attempt status **failed**,
with unavailable ordinary evidence. The managed owner evaluated no forms because
Sanitize did not publish `producer.json`; its five mandatory claims therefore lack
current evaluated evidence. Historical qualifications are unchanged. Successful
workspace receipts cannot replace these mandatory owner outcomes.

## Exact failure and pending shared correction

Sanitize's `entry_lifecycle_evidence` test failed in
`Archive.test_multiple_producers_runs_attempts_and_environments`:

```text
validate_evidence.EvidenceError:
901-a1-wine-idle: producer run 4242 admitted with another identity
```

The existing synthetic producer builder used `ZipFile.write`, preserving source
filesystem modification times in each archive. Recreating the same synthetic
producer across ZIP timestamp boundaries changed its artifact digest even though
the input and producer identity bytes were identical. The strict archive importer
correctly rejected two identities under run 4242. No runtime sanitizer diagnostic
caused this test failure, and the production identity check must remain strict.

A deterministic local diagnostic reproduced the same importer error, then passed
with fixed synthetic ZIP metadata. The prototype was removed after discovering
the already-published owner correction; its raw failure, patch and successful
checks remain labelled diagnostic evidence, not candidate implementation.

The existing correction in CPU2 commit
`617634ed6cfe74433b3f05ec23661dcac71be663` changes only the synthetic builder to
`writestr(ZipInfo(path.name), path.read_bytes())` and adds a clock-boundary
regression. The proposed import is **only**
`tests/differential/reference/test_entry_lifecycle.py`, not that commit's analysis
manifest or qualification-test changes. Its exact resulting Git blob is
`2edb7d5a838e1f22af4ef0337f7a49328ac05360`, SHA-256
`39274cc4695e55fa8b91b8268d972ec2a0206aff522713980e727c4786c03d15`.

Independent validation applied this exact published patch to a temporary copy and
checked the resulting blob against GitHub. The new regression failed before the
fix (exit 1). After the fix, the driver suite passed 55 tests with four separately
selected observer-harness tests skipped; the complete archive suite passed 20/20,
including rejection of a genuinely conflicting producer identity. The active
branch's helper and archive test remain unchanged. No unmerged CPU2 instruction
or observation-contract implementation is imported.

## Shared ownership and scheduling

Main remained 699f6fa after this run. The 19 approved `.a1exec1.v1` contracts still
match all 90 bound source files, and all three approved transition/registry document
digests remain identical. The pending synthetic test file is neither a bound
instruction-observation source nor an entry-lifecycle `EXPERIMENT_SOURCES` member.
Admitting only that test patch would require no further observation successor.
No CPU2 successor proposal was modified or regenerated.

At the post-run inspection, CPU2 draft PR #107 was at
`b33d60b0d4b8eeb531532f805c2e519a9c79ab75`. Its actual overlapping files are:

- `.github/workflows/ci.yml`, `cmake/analysis-owners.json`, `docs/README.md`.
- `tests/CMakeLists.txt`, `tests/differential/fixtures/CMakeLists.txt`.
- `tests/differential/cases.json`, `coverage-baseline.json`, `coverage_report.py`.
- `tests/differential/qualification-associations.json`, `qualification-baseline.json`.
- `tests/differential/reference/imul.py`.

The pending shared synthetic-test correction is an additional explicit integration
dependency. These files require owner-aware integration if either task merges
first; neither task's registries may overwrite the other's historical or proposed
identities. CPU2's own follow-up transitions remain for its separate review.

CPU2 run 48811927002 started at **15:17:59 UTC**, 83 seconds after this run's
**15:16:36 UTC** start, following our empty-run preflight. Allocations overlapped;
the requested serialization was **not established**. Both runs are now complete.
Any next authorization must designate one task, hold the other until settlement,
and repeat the active-run/main checks immediately before allocating. This record
does not describe the overlap as compliant scheduling.

## Local checks and unchanged application handoff

Post-run structural validation and historical replay against exact main 699f6fa
passed with no validation failures. All 90 source bindings and original approval
digests match. `make format-check` passed using the provisioned CMake/LLVM PATH;
the initial invocation without CMake in PATH is separately retained as a local
command failure. Full hosted lint passed, so no reduced local database result is
substituted for it. The temporary shared-patch tests above do not qualify a new
native producer.

The frozen Debug/Release PEs, original corpus and Windows driver remain unchanged.
The [static Release applicability assessment](README.md#frozen-release-applicability)
still establishes checked IR, generated image coverage including the reserved byte,
immutable table coverage, rebased address derivation and ARM64 realization
prerequisites. No zlib root was executed. A1.2 still needs complete ordinary
qualification of the workspace route, qualified CPU2 support for the five Debug
forms, and exact same-PE/corpus native-versus-Windows workload execution. Its A1V1
streams, separate native reserved-byte integrity and independent return/status
observations remain mandatory. The existing [handoff](README.md#qualification-and-a12-handoff)
is unchanged in scope.

## Memory and Resource Safety

Normal Release observations retain zero-status leave/detach/thread/instance
retirement and separately confirmed process retirement. Host buffers remain
disjoint from generated backing and metadata; observation tokens do not span
generated entry. Both variants' terminal guard controls report native **-5
(SIGTRAP)** and confirmed direct-child reaping/empty process groups. No post-trap
in-process cleanup is invented. Input/alignment failures remain failures despite
settled processes. The shared pending patch owns only synthetic test archives;
context managers and temporary-directory owners release them normally.

Hosted Sanitize exercised the instrumented Forge/test/runtime build, but its suite
did not pass and it produced no tested-producer receipt. Generated guest objects
and prebuilt LLVM are not claimed to be instrumented. The successful Release
differential products are separate native realizations. Original explicitly
instrumented local runtime/observer evidence remains in the local record.

## Resources and retained evidence

This second allocation used one ordinary run, attempt 1, and three existing macOS
jobs. Workflow elapsed time was **47 min 43 s**. Summed job elapsed time was
**100 min 51 s**, including **81 min 14 s** on macOS. Across both authorized
A1.EXEC.1 runs: two runs, six macOS allocations, **199 min 42 s** summed job
elapsed time and **162 min 44 s** on macOS. There were no automatic retries or
dedicated campaigns. Overlapping job intervals are not CPU time or billed minutes;
whole-job CPU, peak RSS and monetary cost were not measured. CPU2 consumption is
not added to this task's ledger.

All 35 artifact ZIP downloads, totaling **99,891,130 bytes**, match GitHub's
recorded SHA-256 digests. The [second receipt archive](evidence/second-hosted-receipts.tar.xz)
retains all 34 non-tool-bundle artifacts in full, all 16 job logs, failed owner
reports, complete workspace inputs/outputs, native products, Windows/Wine captures,
metadata and the local investigation. The tested Dev Forge/helper bundle is
verified separately against its published producer hashes; its large executables
are not duplicated. No tested Sanitize bundle exists for this attempt. The
[archive inventory](evidence/second-hosted-archive.json) and
[checksum](evidence/second-hosted-receipts.sha256) bind retained files. Neither the
first archive nor its summary has been rewritten.
