# A1.EXEC.1 — first authorized ordinary qualification attempt

**Disposition: blocked.** The focused workspace observations passed on actual
macOS ARM64 baseline/O2 and independent Windows x64. The ordinary allocation
failed its mandatory quality gate because the new harness was missing from the
analysis ownership manifest. This record preserves that failure. The corrected
branch has not received a hosted retest and A1.EXEC.1 is not complete.

## Authorization and exact identities

The maintainer's 2026-12-11 authorization covered the 19 proposed observation
successors, 24 dependent form transitions, dedicated draft PR and **one** ordinary
hosted run. The [original transition inventory](contract-transitions.json) remains
byte-identical; its pre-approval label is historical. The authorization, exact
approved document digests and all run identities are retained in
[the hosted record](evidence/hosted-run.json).

| Identity | Exact revision |
| --- | --- |
| Inspected baseline | `d180526b10b5eab2ec470d9bc9688802b03aa2af` |
| Original implementation | `7a39dede041e1505df2047a29d45044c49a83f0d` |
| Approved published candidate | `c091be8db7e809200c45d113840e658f6494725c` |
| Tested PR merge producer | `a222a16aa2de4c3e7081841e8fe79a6a4ad44959` |
| Tested tree, identical to approved candidate | `4a1de67c1cdf3da74597894ea11969b35970e99b` |
| Ownership correction | `378fee39c35a16562614d0f309343e16ef0cd381` |
| Subsequently inspected main | `699f6fab47661722377cbd0d5a6c012d49cde258` |
| Integration of that main | `253bb4fba88ee2afeee51f1522be5e2049cbe134` |

[Draft PR #106](https://github.com/RecastIR/forge/pull/106) opened against d180526.
[Run 48769735687](https://github.com/RecastIR/forge/actions/runs/48769735687),
attempt 1, used owner run ID
`48769735687-1-a222a16aa2de4c3e7081841e8fe79a6a4ad44959`.
No other workflow was running, queued or waiting before allocation. TOOL.2a's
ordinary run had completed successfully; no A1.CPU.2 PR or allocation was visible.

TOOL.2a merged while this run was active. Its 15 changed files are research corpus
and records only. The clean local merge preserves the original candidate and run;
it changes no production, build, CI, observer or qualification source. All 19
approved contracts still match their **90** bound source files. No additional
successor or modification to another task's proposal is needed for this merge or
the ownership correction. A1.CPU.2 remains independent.

## Actual observations

Both native CTest suites passed **86/86**, with zero failures or skips. The Release
and Xcode preset checks passed. All Windows/Wine reference jobs succeeded, and
all **26** mandatory negative differential tests passed. Ordinary Debug and
Release each reported 77 passing cases, 16 reference-only cases and two existing
blocked cases, with zero case failures or errors, across 95 fixture identities.

The focused `workspace/checked` fixture passed in all four native combinations:
Debug baseline/O2 from the Sanitize-tested Forge producer and Release baseline/O2
from the Dev-tested producer. This is actual Darwin/arm64 execution. Existing
`coverage_report.inspect_result`, `workspace.accept` and `validate_controls`
reopened the raw receipts successfully. Native product, canonical/optimized IR,
observer input, lifecycle and tested Forge/helper hashes were independently
checked against the published artifacts.

| Fixture PE | SHA-256 |
| --- | --- |
| Debug | `d0b6a4b03640eb652622cef11c7b1b0b54f681deee2ae04886798772ddf4f4f7` |
| Release | `5b96e534e4add490284c2f2b7902d586b11453968c87d8e4dfc657131712dadf` |

Each native product executed four different complete initializations through one
admitted image occurrence: **16 normal guest invocations** altogether. Every
11,184-byte initialization and readback is retained. Returned values are
`3392c98104a9d99e`, `3403e2da4f74dd65`, `7d44d33452bf6698` and
`568d5423d683335b` in hexadecimal. The independently stored statuses are
`13579bdf`, `13579bde`, `13579bdd` and `13579bdc`. Actual readback retains the
separate stored checksum-like fields, complete payload, both guards and reserved
byte. The reserved bytes are respectively 92, 145, 198 and 251. Only the first
eight bytes change. Complete bytes, rather than these summaries, govern acceptance.

The generated base is `0x140000000`; the fixture workspace is bound from its
descriptor at RVA `0xe040`. Descriptor, rows, registration owner and activation
tokens are recorded for each product. Observer tokens are fresh on each entry;
no observation activation spans the generated invocation. The fixture identities
and locations are distinct from the frozen zlib root/workspace described below.
Rebased execution remains the separately retained local Linux observation, not
an additional hosted macOS configuration.

The four native variants also passed **16 adverse-control processes** in total:
one API/association/permission control process, truncated initialization, invalid
workload alignment and terminal guard trap per variant. Failed copies preserved
their destinations; identity, extent, permission, zero-length, retirement and
last-error controls passed through the actual public runtime API. Normal teardown
statuses were zero. Guard traps terminated with native status **-5 (SIGTRAP)**,
and the existing process owner confirmed reaping and empty groups. No post-trap
in-process detach or destruction is claimed.

The independent Windows observations ran on Windows AMD64 10.0.20348, using the
existing Job-object owner. Both exact PEs exited zero, produced empty stderr and
confirmed terminal ownership. `workspace_reference.validate` accepted their
producer, PE, stream and lifecycle bindings. Each corresponding native variant
matches its Windows stream byte-for-byte. All streams are 179,048 bytes with
SHA-256 `42d45c8deb226fb429f849cf8a010a61842de61e7d1acc6d8c9c4ef537173ccc`.
The independent Wine captures also passed. These are fixture references, not
Windows zlib workload executions.

## Failure, correction and qualification applicability

Linux quality and macOS lint both rejected exactly:

```text
cmake/analysis-owners.json: missing analysis ownership ['tests/support/workspace.cpp'], unexpected entries []
```

Formatting and structural qualification had passed. The correction adds the
harness as `platform-sensitive`, like the existing runtime-pair harness, preserving
macOS analysis ownership. The original rejection was reproduced locally; the
corrected complete ownership check passes. No assertion, reference, cleanup rule,
analysis scope, scheduling rule or resource budget was weakened.

The aggregate gate correctly failed. Its ordinary owner refused positive evidence
import, leaving the IMUL claim and thirteen retained ordinary claims **unavailable
for this attempt**, despite successful case execution. All five mandatory managed
claims were qualified in their owner report. Historical qualifications and producer
identities remain unchanged. This task does not replace the failed report with a
locally reconstructed passing gate, and successful workspace observations do not
satisfy overall acceptance.

Post-correction validation passed the complete analysis ownership check, formatting,
structural qualification against actual main 699f6fa, and all 90 bound-source hashes.
The approved transition documents remain byte-identical. Full macOS analysis and
the mandatory combined gate require another explicitly authorized ordinary run.
The correction and records are published with `[skip ci]`; neither that publication
nor the main reconciliation is a newly tested producer.

## Memory and Resource Safety

The host owns each instance/thread, disjoint observation buffers and explicit
observation activation. Generated code retains its descriptor, rows, writable
backing, execution activation, checked stack and marks. Normal receipts show
initialization leave, generated invocation return, fresh readback leave, detach,
thread destruction and instance destruction in order. The process owner separately
confirms retirement. Four repeated cases keep the same occurrence; no retired
writable claim is reused. Complete backing effects and negative controls validate
these relationships in baseline and O2.

Hosted Sanitize exercised the instrumented Forge/test/runtime build. Generated
guest objects and prebuilt LLVM are not claimed to be instrumented. The separate
Debug differential build is not called sanitizer-instrumented merely because its
Forge producer came from Sanitize. The explicitly instrumented local host observer
and runtime checks remain in the original [local validation record](validation.md).

Exactly **one ordinary run**, attempt **1**, used the existing **three macOS
allocations**, with no dedicated campaign or retry. Workflow elapsed time was
**47 min 29 s**. Summed job occupancy was **98 min 51 s**, including **81 min 30 s**
on macOS. These overlapping intervals are not CPU time or billed minutes.

| Existing allocation | Actual elapsed | Unchanged limit |
| --- | --- | --- |
| Dev | 33 min 14 s | 55 min |
| Sanitize | 31 min 24 s | 65 min |
| Presets/quality | 16 min 52 s | 40 min |

Dev recorded 701.8 s for build and 801.9 s for CTest; Sanitize recorded 532.5 s and
1,162.9 s respectively. The three hosts used the existing macOS-26 ARM64 profile,
three CPUs and 7 GiB. Exact host/toolchain inventories and job timestamps are in
the JSON record. Whole-job CPU, peak RSS and monetary cost were not measured.
Original local resource measurements and failed attempts remain unchanged.

## Retention and A1.2 handoff

`evidence/hosted-receipts.tar.xz` retains all sixteen job logs, raw owner reports,
approval and run metadata, complete extracted contents of 34 artifacts, and a
file-level SHA-256 manifest. All 36 downloaded ZIPs matched GitHub's digests,
totaling 143,004,908 bytes. The two tested Forge/helper tool bundles were also
opened and their actual product hashes verified; their large tool binaries are
identified rather than duplicated in the retained archive. Native fixture
executables, full input/output streams, control receipts, Windows/Wine inputs,
managed observations and failed qualification reports are retained.

Record collection uses the existing owners; it runs no guest code and introduces
no replacement evaluator. `collect_record.py`, `replay_native.py`, extraction
inventories and archive checks are retained with the receipts. The archive digest
is recorded in `evidence/hosted-receipts.sha256`.
The [archive check](evidence/hosted-archive.json) verifies all 5,594 members;
the archive is 9,255,304 bytes from 324,532,681 retained bytes. Local compression
took 55.151 seconds wall time and is separate from hosted occupancy.

Post-correction commands, with their raw outputs retained, were:

```sh
python3 -B cmake/lint_scope.py
python3 -B tests/differential/qualification.py --structural-only \
  --base-ref 699f6fab47661722377cbd0d5a6c012d49cde258 --format json
make format-check
python3 /workspace/a1exec1-hosted/collect_record.py
git diff --check
```

The existing owner replay additionally reopened each native configuration and
the native Windows publication; it did not execute a new fixture or hosted job.

The accepted API mechanism and bounded route remain those in [the workspace
contract](README.md). A1.2 still needs successful corrective ordinary qualification,
any later integration-base reconciliation, and the five A1.CPU.2 forms for Debug.
The exact frozen Debug/Release PEs, original corpus and Windows A1V1 wire format
are unchanged. Release applicability remains static-only: root RVA 0x1530,
workspace RVA 0x8040 with all 11,184 bytes published, immutable case table covered,
and baseline/O2 ARM64 realization verified locally. Neither frozen zlib PE was
executed in this task. Actual checksum equivalence, Debug execution and application
comparison remain A1.2 work, under separate authorization.

PR #106 remains draft and unmerged. No additional hosted allocation is implied by
this record or by the successful focused observations.
