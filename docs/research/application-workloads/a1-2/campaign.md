# Original A1.2 allocation · consumed

[Attempt 1](attempt-1/README.md) used this allocation and failed at Release
receipt admission. The following is the original proposal as reviewed at
`1e8f2e2e89cce9c417be0751856dc3f819fb3bfe`. There is no remaining authorization.
See the [fresh A1.2a proposal](#fresh-a12a-proposal) for the corrected campaign.

## Reviewed proposal

[The original review template](https://github.com/RecastIR/forge/blob/1e8f2e2e89cce9c417be0751856dc3f819fb3bfe/docs/research/application-workloads/a1-2/campaign.yml.in) is outside the workflow directory. No trigger
branch or active workflow is part of this publication. The application occupies one development
slot. TOOL.2d may use the other independently. No competing native allocation, imported
TOOL changes, ordinary CI rerun or automatic retry is requested.

## Admission and budget

1. Obtain explicit maintainer authorization for this exact draft head, input digest and runner
   window. Recheck the open draft, unchanged main, the approved source diff, local qualification,
   both PE builds and [ledger identities](evidence/preparation.json). Confirm runner availability,
   the absence of competing allocations and no existing trigger ref. Stop on drift.
2. Follow the [one-off branch precedent](../a1-exec1/retirement-diagnostic.md). Only after
   authorization substitute the full approved SHA for APPROVED_HEAD and the PR number for
   DRAFT_NUMBER in the template. The sole child change is installation of that rendered file
   at `.github/workflows/a1-2.yml`. Verify the parent, exact diff and creation-only branch
   filter before creating the named research branch. Record its SHA and tree as the actual
   producer. Keep the draft branch unchanged during execution.
3. Permit attempt 1 only. Job ceilings total **55 assigned minutes**. The existing CI.6 and
   ordinary runner budgets are unchanged. Retain job IDs, queue, assignment and step times,
   runner images, logs, tool versions, job outputs, artifact IDs and SHA-256 values. Account
   separately for queue and runner time. Stop if assignment exceeds the authorized window.

| Job | Work and limits |
|---|---|
| windows-2022 x64 · 10 min | Verify the reviewed ZIP SHA-256 and each PE. Launch each normal entry once without arguments, with binary pipes, null stdin, Job ownership and a 20 s deadline per PE. Require two complete zero-exit observations, no stderr, EOF and confirmed retirement. Upload by artifact ID and export the manifest hash. |
| macos-26 ARM64 · 45 min | Depends on successful Windows capture. Reopen its exact artifact. Use native-setup Dev, Xcode 26.6 and LLVM 23.1.5, build parallelism three. Build the CLI and static observer only, then two checked lifts and four serial workspace products. Keep 180 s command, 360 s native build, 10 s execution deadline and 1 MiB per native stream. Run adverse controls and comparison in this allocation. |

Both jobs verify the same [input ZIP](evidence/inputs.zip) with SHA-256
`65514c3aad386bc08980f3efca415f925858bdfe59a3c13d4ab28f194e1c2902`.
The PE archive contains only the original Debug and Release executable bytes.
Windows runs with Git line-ending conversion disabled to preserve bound sources.
Both native builds use Ninja. Debug selects the existing baseline differential deployment
target, Apple compilers, SDK and Debug flags. The Release build starts without those overrides.
The template passed a local YAML parse and Bash syntax checks. PowerShell and hosted runner
behavior remain untested. Each native executable receives decimal RVA 32832, its own WSI1
request path and its lifecycle path.
The checked entry receives the case ID and descriptor-relative guest VA. No fixture data export,
synthetic result, Wine process or supplemental Linux artifact is used.

## Independent reopening and disposition

After the run, verify the producer against the GitHub event, parent, runner records, attempt,
job conclusions, artifact IDs and download hashes. Use the two independent manifest digests
printed by the producers. Keep the exact trigger checkout clean, with inputs and artifacts
under the ignored build root. Extract the Windows artifact into build/windows and the macOS
artifact into build so that build/mac holds its manifest. Set RUN to the decimal run ID,
a literal 1 and full trigger SHA joined with hyphens.

```sh
A=docs/research/application-workloads/a1-2
python3 -B "$A/test_adler.py"
python3 -B "$A/replay.py" build/inputs build --run "$RUN" \
  --windows-digest "$WINDOWS_DIGEST" --mac-digest "$MAC_DIGEST"
```

Recompare all 40 returned record hashes with the job matrix. Replay independently reopens
both original Windows streams, four WSV1 streams, their requests, verified backing metadata,
raw full64 results and actual readbacks, plus product files and lifecycle receipts.
Require all owner outcomes and controls in addition to the matrix. Retain lossless artifacts
and a checksum manifest on the draft PR using the non-triggering evidence publication path.

Any identity difference, incomplete product, resource limit, trap, cleanup uncertainty,
observer failure or comparison discrepancy stops acceptance. Keep the original partial bytes,
logs and retirement facts even if the job fails. Localize by PE, optimization, case, last
lifecycle event, guest RVA or failing runtime operation and source producer. Preserve unknowns
where a terminal event did not supply an address. Report an actual application defect as a
separate minimal corrective task. No fallback, adjusted expectation, rerun or merge is authorized.

## Fresh A1.2a proposal

**Approved and consumed by [run 49004487761, attempt 1](fresh-campaign/README.md).**
The proposal covered the complete matrix from the corrected draft head.
The capture and admission sources are part of reference identity, so the
fresh campaign produces its own Windows references and native comparisons.
[Attempt 1](attempt-1/README.md) retains its consumed allocation, rejected Release
receipt and 20 Debug matches.

| Allocation | Scope | Ceiling |
|---|---|---:|
| Windows x64 (`windows-2022`) | Launch the original Debug and Release PEs once each. Reopen both completed receipts and raw streams before publishing the manifest. Require 20 records total. | 10 min |
| macOS ARM64 (`macos-26`) | Reopen both downloaded references before native setup. Build and execute baseline and LLVM `default<O2>` for each PE. Require 40 same-PE comparisons total. | 45 min |
| Total | 20 Windows records and 40 native comparisons | 55 assigned min |

Use the [updated inert template](campaign.yml.in) and the same frozen input ZIP
and runner limits specified above. Approval must pin the exact corrective head,
input digest and runner window. Verify main, PR #113's open draft state, producer
inputs and local qualification before rendering the template. Confirm the new
research ref is absent and check runner availability and competing allocations,
including TOOL.2d.2r. After approval, use the creation-only branch procedure above
and record the workflow-only child as the producer. Permit one attempt.

Each new capture receipt records the measured `elapsed_ns`, derived `seconds`, and
the performance counter implementation and reported resolution. Both Windows
receipts must pass identity, timing, observation and settlement checks before the
manifest digest is exported. Preserve uploaded failure evidence when admission
fails. The macOS job reopens the digest-pinned bundle and both receipts before
provisioning and uses the admitted references for its native comparisons.

Use the independent reopening procedure above with the new run ID, trigger SHA,
and two manifest digests. Retain the original artifacts, logs, and checksum records
for this campaign. A failed or partial result closes the allocation with its
observed disposition. Any further execution requires a separate allocation.
