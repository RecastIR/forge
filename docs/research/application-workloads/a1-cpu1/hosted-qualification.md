# A1.CPU.1 — authorized ordinary qualification

## Approval and producer identity

On 2026-12-11 the maintainer explicitly approved implementation revision
`ba5ef219f5344266fa62675b62f8e6370e04f00a`, all eighteen observation-contract
successors, the associated twenty-three existing form transitions, and the new
IMUL instruction and observation contracts within their documented scopes,
conditions and exclusions. The authorization permitted one ordinary hosted
qualification run, a dedicated draft PR, and publication of acceptance records.
It prohibited additional dedicated experiments and automatic retries, and required
all eight IMUL configurations and every existing mandatory gate without weakening
assertions, references, process retirement or execution budgets.

The original [transition inventory](contract-transitions.json) is retained byte for
byte, including its pre-approval status. This dated record supplies the subsequent
approval; it does not rewrite the historical candidate. Its SHA-256 is
`148feada852c237ee1ea80fa029c41fba07ba51611a67bee2e4afb9db43e8351`.
The approved qualification associations SHA-256 is
`6686bd61367f118fc3833ed2cb252bcbc42c7f21db23527030b82962e909ddb2`.
The unchanged instruction claim is `x86-64.imul.r32-r32-imm32`; its observation
contract is `ordinary.arithmetic.imul_immediate.a1cpu1.v1`.

Preflight found main at `cc558b9006bb65249f23e8e842377638cc35475d`, matching the
A1.1 integration baseline, and no running or queued workflows. The only other
open PR was draft TOOL.1 [#103](https://github.com/RecastIR/forge/pull/103), head
`603c2f3eabc6cda8c52c3e2d79e8d2894f404bdd`. No TOOL.2a branch or PR was supplied.
This task does not change TOOL.2a ownership or retry that other PR's failed run.

Draft [PR #104](https://github.com/RecastIR/forge/pull/104) was opened at the exact
approved head against that main revision. Its creation triggered ordinary
[Forge CI run 48685094788](https://github.com/RecastIR/forge/actions/runs/48685094788),
run number 526, attempt 1, at `2026-12-11T00:50:30Z`. No second dispatch or rerun was
requested. GitHub's run head is the approved branch commit; the checkout and
receipt producer is test merge `266b3377029bb005b3edf36969c9b497425c5a00`.
That merge's tree `bd72efb99fea628a178cc50393a0c3a158a643fd` is identical to the
approved head's tree. The implementation/fixture revision remains
`f8331d0085618a66e2eba4621494c965ecb94a1e`.

## Result

**Passed.** The one authorized ordinary run completed successfully at
`2026-12-11T01:31:41Z`. All sixteen jobs passed on attempt 1. The authoritative
coverage owner reports `gate: passed`, `ordinary_gate: passed`, no errors, and
qualified status for the exact **instruction** claim `x86-64.imul.r32-r32-imm32`.
Its six required obligations each have eight passing configuration cells (48
cells). The thirteen retained ordinary claims and five managed claims are also
qualified under their approved successors. Their exact IDs and outcomes are in
[the derived run record](evidence/hosted-run.json); the unchanged owner reports
are retained in [the evidence archive](evidence/hosted-receipts.tar.xz).

| Fixture configuration | macOS ARM64 baseline | macOS ARM64 O2 | Wine x64 | Native Windows x64 |
| --- | --- | --- | --- | --- |
| Debug | Passed | Passed | Passed | Passed |
| Release | Passed | Passed | Passed | Passed |

Each cell covers the twenty-case corpus and 340 defined projections, including
CF and OF, source/GPR preservation, destination upper clearing and RSP. That is
2,720 projections across the eight required realizations, not exhaustive operand
enumeration. No undefined SF/ZF/AF/PF value is compared. Scope, equivalence
arguments, exclusions and admission restrictions remain those in the approved
[CPU-D9 record](README.md#cpu-d9-acceptance-record).

The Debug PE is SHA-256
`3de0e8dfa4dc07fa0a912b7b3c7bc8333086d1e9be968d1ef70cb8954e53b63a`;
Release is
`d5748e4dd4981e13f6bcb1699e0dc4f37d3d14c8a777d75cc0342a2d248079f8`.
Both exactly match the locally inspected twenty-site encoding inventories.
The manifest SHA-256 is
`95b39f63e472cc8d7e4a366b3580a04c3b1da51494753989ed7010a1e0dce76f`.
Native Windows and Wine produced the same 6,133-byte stdout stream, SHA-256
`e6a8d250502b56508da31166d857ad772932854bd6d330287fcb2fa70ca1b481`,
with empty stderr and status zero. The macOS owner validated both native variants
against the complete reference. These are actual independent hosted observations;
the earlier Linux execution and ARM64 code generation remain supplemental.

## Mandatory regression and retirement evidence

Dev and Sanitize each passed **84/84 CTests**, with zero failures and zero skipped
tests. Both exercised `integer_semantics`, `imul_contract`, `imul_reference`,
`imul_observations`, existing proof/flag/neighboring arithmetic checks, and the
complete `compilation_scalability_summary` test. Presets/quality and Linux quality
passed. The existing CI.5 lift groups, watchdogs, cumulative budgets, scheduling
and runner assignments were unchanged. The fixture owner retained 94 fixtures
and 76 enabled cases; the required negative differential suite passed.

The independent CPU reference gate passed while preserving the original injected
failure: `x86-64.mov.ah-dl.leaf` remains **failed** in the failure-control report,
its baseline execution failed, its O2 execution occurred but remains missing as
positive qualification evidence, and its independent Windows reference passed.
That failure is expected control evidence, not a failure erased by the passing
run. All historical contracts, previous failed/incomplete captures, unselected
qualification debt and comparison policies remain intact.

**Memory and Resource Safety.** Each of the four macOS IMUL target receipts
records normal completion, direct-child reaping, an empty process group and no
cleanup errors. Both Windows receipts record native AMD64 execution, the existing
20-second deadline, guest completion before that deadline, complete stream EOF,
and an empty Windows Job with complete membership accounting. The existing
lifecycle owner continues to own processes, pipes and Jobs; this task introduced
no second owner or weaker retirement path. The source-owner validator was also
run locally over the downloaded Windows raw streams and exact inputs, using
producer `266b3377029bb005b3edf36969c9b497425c5a00`, run identity
`48685094788-1-266b3377029bb005b3edf36969c9b497425c5a00`, and fixture artifact
`16472744343`; both configurations passed. That replay reads evidence and does
not execute another native campaign.

Hosted Sanitize exercised the instrumented Forge/test/runtime build. Generated
guest objects and the prebuilt LLVM libraries are not claimed to be instrumented.
The local MC/context/IR lifetime review and focused instrumented tests remain in
[validation.md](validation.md#resource-consumption-and-ownership).

## Preserved local limitations

The original local outcomes, resource JSON and receipt archive are unchanged;
the local validation document only gains a link identifying this later record.
The broader local `windows_differential_runner` descendant-retirement controls
and `build_config` RTTI/runtime assertion failures remain failures. Local Wine
provisioning, permission and disk-exhaustion failures, the initial sandboxed LSan
failure, and the unsupported Linux managed build/lint route are not rewritten as
passes. The corresponding hosted tests passing on supported macOS runners does
not establish a fix for those local limitations. No assertion, expected value,
reference requirement, ownership guarantee or execution budget was relaxed.

## Resource consumption

Exactly **one ordinary run**, attempt **1**, used the existing **three macOS
allocations**. There were zero dedicated experiments and zero automatic retries.
The workflow elapsed interval was **41 min 11 s**. Summed job elapsed intervals
were **108 min 15 s** across all sixteen jobs, including **90 min 3 s** across
macOS. Jobs overlap; these sums are neither CPU time nor billed minutes.

| Existing macOS allocation | Actual elapsed | Unchanged job limit |
| --- | --- | --- |
| Dev | 27 min 8 s | 55 min |
| Sanitize | 35 min 46 s | 65 min |
| Presets/quality | 27 min 9 s | 40 min |

Dev recorded 567.2 s for its build and 671.1 s for CTest. Sanitize recorded
506.2 s and 1,401.3 s respectively. Exact job timestamps, runner labels, host
inventories, tool identities and artifact sizes/digests are retained in
`evidence/hosted-run.json`. Whole-job CPU time, peak RSS and monetary cost were
not measured. The earlier local resource measurements and their limitations
remain in the original validation record.

## Retention, verification and publication

`evidence/hosted-receipts.tar.xz` retains all sixteen job logs, run/job/artifact
metadata, the approval record, and the complete extracted contents of thirty-three
artifacts. These include the owner reports, Debug/Release inputs, raw Windows/Wine
streams, native baseline/O2 outputs, negative controls and managed observations.
Every downloaded ZIP matched GitHub's artifact digest. The two packaged tested
Forge/helper toolchain archives remain identified by their original GitHub
artifact IDs and digests; their large tool binaries are not duplicated in this
record. Native fixture products and producer hashes are retained. The archive
contains a file-level SHA-256 manifest and the record-collection script. Its
digest is recorded beside it in `evidence/hosted-receipts.sha256`.

Evidence collection initially encountered the local sandbox's network proxy
restriction and one attempted ZIP read before its download completed. Retrieval
then completed through authorized read-only access; final ZIP digests and extracted
receipts were verified. Neither event reran a test or a hosted job.

The follow-up publication is a **records-only commit**, with `[skip ci]` to avoid
allocating an unauthorized second run. It does not modify implementation,
fixtures, workflows, contract objects, associations or comparison code. All 87
source files bound by the nineteen active contracts still match their approved
hashes. The CI source-applicability directories are unchanged from the tested
producer. This publication is not represented as a newly tested producer.
PR #104 remains draft and unmerged; final local, remote and PR head identities
are reported in its description and the task completion report.

Record validation used the following commands; all passed. The first script is
retained in the evidence archive and checks the owner-reported results without
executing guest code. No native suite was rerun for documentation changes.

```sh
python3 /workspace/a1cpu1-hosted/collect_record.py
python3 -B tests/differential/qualification.py --structural-only \
  --base-ref cc558b9006bb65249f23e8e842377638cc35475d --format json
sha256sum -c docs/research/application-workloads/a1-cpu1/evidence/sources.sha256
git diff --check
git diff --exit-code ba5ef219f5344266fa62675b62f8e6370e04f00a -- \
  compiler runtime cmake tests cli CMakeLists.txt CMakePresets.json \
  conanfile.py conan.lock .github tools requirements-build.txt conan
```

## Workload disposition and handoff

The original frozen zlib PEs and A1.1 ledgers remain unchanged. The additional
inventory still accounts for all 724 selected sites and all ten required IMUL
sites: Debug unrecognized sites **14 → 9**, Release **5 → 0**. Release verified IR,
O2 and ARM64 object generation remain bounded lowering observations, not workload
execution. No A1.2 native application comparison was performed.

**A1.CPU.2** retains the nine Debug sites in `AND32mi`, `CMP32mr`, `CMP32mi`,
`CMP64mi32` and `OR32rm`. **A1.EXEC.1** retains the guest workspace initialization
and readback route under existing image admission and checked-memory contracts.
Neither task was started here. The selected graph still reaches zero imports;
this qualification adds no CRT startup, TLS, provider loading or whole-image
execution support. TOOL.2a may consume these records read-only under the existing
evidence owners.
