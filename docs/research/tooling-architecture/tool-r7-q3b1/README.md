# TOOL.R7-Q3b.1 · Enclosing boundary and native coverage corrections

**[Accepted](decisions.md#maintainer-acceptance) on December 14, 2026 as a private offline implementation, within its demonstrated scope. Platform qualification pending.**

An independent review of [Q3b](../tool-r7-q3b/README.md) in [#137](https://github.com/RecastIR/forge/pull/137) requested changes. The maintainer accepted two blocking findings and one improvement:

- **F1:** an enclosing deadline left a running CTest group unstopped and unreaped.
- **F2:** extraction dropped the relocated observer tests from the native BUILD workflow.
- **F4:** CTest stream routing and partial listings had no test.

F3, the cost of 1 ms polling, is documented as a measurement requirement only.

A renewed review of this record's first publication found two more problems, which this amendment corrects:
- **F5:** the independent reader accepted contradictory lifecycle evidence.
- **F6:** the settlement regression test could pass without its admission guard.

This record covers all of these corrections and one fresh, complete offline campaign.

## Revisions

| Role | Revision | Tree |
| --- | --- | --- |
| Base | [`482f269`](https://github.com/RecastIR/forge/commit/482f269d84f4a676a0ca1b2a531c671f6e13fdec) | `0164e528dd20a82d5212a804039b65fee9badde2` |
| Superseded Q3b measurement | [`e522ad4`](https://github.com/RecastIR/forge/commit/e522ad4ca3a8fabd7061b0346ff932ca1d22822f) | `eae5e73356708a6185e0cc98ef4144c00401ec77` |
| Frozen Q3b.1 expectations | [`c19826c`](https://github.com/RecastIR/forge/commit/c19826c56bf0ff730bd8b0d8285e0ded3fcd3521) | Precede the F1, F2 and F4 corrections |
| Replaced Q3b.1 measurement | [`d57e976`](https://github.com/RecastIR/forge/commit/d57e97664733b7e38f62697f30a04ea5d1c4fb1f), published in [`4e586f6`](https://github.com/RecastIR/forge/commit/4e586f6e47c092a64f179bb1b0b464b3e5ad414b) | `e1a8bf007e6bedec8b7bd4bcab3554f6e2e456e8` |
| Frozen lifecycle contract | [`89c9560`](https://github.com/RecastIR/forge/commit/89c95609d4ae4522bf688f3790ffa1c8020f7939) | Precedes the F5 and F6 corrections |
| **Measured Q3b.1 implementation** | [`ee9d890`](https://github.com/RecastIR/forge/commit/ee9d89036ab510ec8feef4126ee03a48e2023c45) | `41050eff2967d2501e2a7b92a266f37505d287bb`, tools `420390d74adf0fa96dd39063a5c7e6bd32883368`, `.github` `ad956d65625cc4ece06e0277dc24081571e15ad3` |

The publication commit follows the measured revision. It changes only:
- this record's documents and evidence;
- its checksums.

It changes no file under `tools/` or `.github/`, no verifier and no frozen expectation. [Verification](verification.md#publication-boundary) records that check.

A later documentation-only commit records the maintainer's acceptance in this record and the [roadmap](../roadmap.md). It changes no measured input, evidence file, verifier or frozen expectation.

## Replaced Q3b.1 run

This record was amended in place. Its first campaign, measured at `d57e976` and published in `4e586f6`, used the reader that F5 found insufficient. Its evidence files were replaced here and remain in Git history at `4e586f6`. Every figure in this record comes from the amended campaign alone, and no figure from the replaced run is counted.

## Superseded campaign

The [Q3b campaign](../tool-r7-q3b/README.md) at `e522ad4` is superseded for acceptance of the current implementation. Its files are unchanged, and its [checksums](../tool-r7-q3b/SHA256SUMS) still verify. Its observations, verdicts, resource figures, commands and failed development attempts remain historical evidence of that revision. It is not relabeled. Its R7 records show the defect: the `R7-expiry` script passed with an unstopped, unreaped group. The two campaigns are reported separately, and no observation or resource figure is counted in both.

## Review route

| Record | What to verify |
| --- | --- |
| [Boundary contract](boundary.md), [expected observations](expected.tsv) and [windows](windows.tsv) | Frozen before the F1 correction. Clocks, rules and nine deterministic R7 controls. |
| [Lifecycle contract](lifecycle.md) and [mutation catalogue](mutations.tsv) | Frozen before the F5 and F6 corrections. Reconciliation rules, required controls and the settlement sentinel. |
| [Verification](verification.md) and [evidence](evidence/) | It covers:<br>• 67 process scripts across two consumers<br>• 503 rejected trace omissions and 62 rejected semantic mutations<br>• 773 rejected lifecycle contradictions<br>• 19 paired implementation omissions<br>• the F1, F5 and F6 witnesses<br>• test reconciliation, resources and commands |
| [Provenance](provenance.md) and [impact](impact.md) | Producer inputs, the `.github` delta, 459 unchanged direct contracts and 29 recomputed prospective identities |
| [Decisions](decisions.md) and [platform amendment](platform-qualification.md) | The maintainer's acceptance and its exact scope, resolved and still-open owner decisions. Revised Darwin proposal, still unapproved. |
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
- **Independent reader.** [reader.py](reader.py) now reconciles each launched row's platform call log against four other sources:
  - the ordered trace;
  - the stop, wait, consumption and probe counts;
  - the test kit's recording cap;
  - the boundary clocks.

  It rejects every control in the frozen catalogue.
- **Settlement test.** `TestQ3b1Settlement` now reaches the settlement guard in `liveOutcome` with:
  - a real plan and lock;
  - successful Make;
  - a live context.

  A deliberately missing live claim serves as a visible sentinel after the guard.
- **Native workflow.** [compilation-units-native.yml](../../../../.github/workflows/compilation-units-native.yml) adds the shared package to its path filter, plus separate test and vet steps that capture and propagate failure. Nothing else in the workflow changed. It was not dispatched.

## Limits preserved

The offline run grants no qualification credit. The experimental five-second R7 allowance and BUILD's one-second policy are unchanged. So are the CTest watchdogs, Make's ownership and wait, and the configuration-lock closure. Q4 heavy-capacity retention for unresolved retirement is a future obligation and is not implemented. All limits in the [Q3b record](../tool-r7-q3b/README.md#limits-preserved) remain in force. No hosted run, live fixture, sealed execution, merge, Q3c or Q4b work was performed. #137 stays a draft and requires renewed independent review of this publication.
