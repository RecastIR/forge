# TOOL.R7-Q3b.1 · Enclosing boundary and native coverage corrections

**Draft corrections for renewed independent review. Platform qualification pending.**

An independent review of [Q3b](../tool-r7-q3b/README.md) in [#137](https://github.com/RecastIR/forge/pull/137) requested changes. The maintainer accepted two blocking findings and one improvement:

- **F1:** an enclosing deadline left a running CTest group unstopped and unreaped.
- **F2:** extraction dropped the relocated observer tests from the native BUILD workflow.
- **F4:** CTest stream routing and partial listings had no test.

F3, the cost of 1 ms polling, is documented as a measurement requirement only. This record covers the corrections and a fresh, complete offline campaign.

## Revisions

| Role | Revision | Tree |
| --- | --- | --- |
| Base | [`482f269`](https://github.com/RecastIR/forge/commit/482f269d84f4a676a0ca1b2a531c671f6e13fdec) | `0164e528dd20a82d5212a804039b65fee9badde2` |
| Superseded Q3b measurement | [`e522ad4`](https://github.com/RecastIR/forge/commit/e522ad4ca3a8fabd7061b0346ff932ca1d22822f) | `eae5e73356708a6185e0cc98ef4144c00401ec77` |
| Frozen Q3b.1 expectations | [`c19826c`](https://github.com/RecastIR/forge/commit/c19826c56bf0ff730bd8b0d8285e0ded3fcd3521) | Precede every correction |
| **Measured Q3b.1 implementation** | [`d57e976`](https://github.com/RecastIR/forge/commit/d57e97664733b7e38f62697f30a04ea5d1c4fb1f) | `e1a8bf007e6bedec8b7bd4bcab3554f6e2e456e8`, tools `359f57f8e59a0511464d92b31fbb1ae7f492f1ba`, `.github` `ad956d65625cc4ece06e0277dc24081571e15ad3` |

The publication commit follows the measured revision. It adds only this record's documents and evidence, the roadmap entry and checksums. It changes no file under `tools/` or `.github/`, no verifier and no frozen expectation. [Verification](verification.md#publication-boundary) records that check.

## Superseded campaign

The [Q3b campaign](../tool-r7-q3b/README.md) at `e522ad4` is superseded for acceptance of the current implementation. Its files are unchanged, and its [checksums](../tool-r7-q3b/SHA256SUMS) still verify. Its observations, verdicts, resource figures, commands and failed development attempts remain historical evidence of that revision. It is not relabeled. Its R7 records show the defect: the `R7-expiry` script passed with an unstopped, unreaped group. The two campaigns are reported separately, and no observation or resource figure is counted in both.

## Review route

| Record | What to verify |
| --- | --- |
| [Boundary contract](boundary.md), [expected observations](expected.tsv) and [windows](windows.tsv) | Frozen before the correction. Clocks, rules and nine deterministic R7 controls. |
| [Verification](verification.md) and [evidence](evidence/) | 67 process scripts across two consumers, 503 rejected trace omissions, 62 rejected semantic mutations, 18 paired implementation omissions, the F1 witness at both revisions, test reconciliation, resources and commands |
| [Provenance](provenance.md) and [impact](impact.md) | Producer inputs, the `.github` delta, 459 unchanged direct contracts and 29 recomputed prospective identities |
| [Decisions](decisions.md) and [platform amendment](platform-qualification.md) | Resolved and still-open owner decisions. Revised Darwin proposal, still unapproved. |
| [Checksums](SHA256SUMS) | From this directory, run `shasum -a 256 -c SHA256SUMS` |

## What changed

- **Shared owner.** [owner.go](../../../../tools/internal/reservedwait/owner.go) keeps the execution cutoff, cancellation request and retirement deadline distinct.
  - Under an enclosing boundary, admission reserves the caller's retirement allowance and refuses acquisition when execution and that allowance cannot both fit.
  - The cutoff opens the single retirement window.
  - No lifecycle observation or intervention is issued at or after the boundary.
  - A run that reaches the boundary unsettled stays unresolved. Its handle and descriptors are still released, but that is not retirement.
  - BUILD supplies no boundary, and its trace is byte-identical.
- **R7 adapter.** [retirement.go](../../../../tools/internal/cteststage/retirement.go) records the cutoff, retirement start and boundary offsets.
  - The release and Make acknowledgement decisions in [live.go](../../../../tools/internal/cteststage/live.go) are now separately testable.
  - Only confirmed retirement can lift the `.ctest-unsettled` claim or acknowledge success.
  - `runCTest` takes its platform from the operation. The listing drain measures time on the owner's clock.
- **Native workflow.** [compilation-units-native.yml](../../../../.github/workflows/compilation-units-native.yml) adds the shared package to its path filter, plus separate test and vet steps that capture and propagate failure. Nothing else in the workflow changed. It was not dispatched.

## Limits preserved

The offline run grants no qualification credit. The experimental five-second R7 allowance and BUILD's one-second policy are unchanged. So are the CTest watchdogs, Make's ownership and wait, and the configuration-lock closure. Q4 heavy-capacity retention for unresolved retirement is a future obligation and is not implemented. All limits in the [Q3b record](../tool-r7-q3b/README.md#limits-preserved) remain in force. No hosted run, live fixture, sealed execution, merge, Q3c or Q4b work was performed. #137 stays a draft and requires renewed independent review of this publication.
