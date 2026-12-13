# BUILD.1-V validation and limitations

## BUILD.1-V.1 and BUILD.1-V.1a acceptance

The [acceptance record and F1 report](retirement-f1/README.md) cover
process ownership, retirement and the coupled v5/v3 correction. The
injected witness reproduces F1 against the historical implementation.
[Reproduction](retirement-f1/reproduction.md) covers the unchanged v4/v2
archive separately. The native capture remains blocked. All seven native
mechanisms and both integration obligations remain open.

## Historical BUILD.1-V.1 retirement review

The [retirement report](retirement/README.md) records the corrected producer,
v4 receipt proposal, native lifecycle observations, omission controls and
[offline replay instructions](retirement/reproduction.md). The original
[attempt subsequently ended](retirement/attempt-1-completed.json) with a failed
run and a cancelled qualification job before assignment. The queued observation
below is preserved at its original timestamp. All native and downstream
integration obligations remain open.

## Original BUILD.1-V qualification work

BUILD.1-V starts from PR #73 at
`2791dca3e26dfd0ce2f388c19606e3861de67122`. It corrects the research runner,
complete lifecycle inventory, actual Mach-O tail inspection, artifact handoffs,
producer provenance and independent replay. The original Python and Go preflight
directories are preserved byte-for-byte. No production compilation, guest
admission, semantic ABI or required production CI gate changes.

The exact Go1.27.4 Linux AMD64 archive was obtained from the official Go release
service and matched its published SHA-256:
`7226736c2339719cda28fbf3a54d71aa63bcefe376e98cef00034268dab24840`.
The corrected package compiles and passes tests and vet under that exact toolchain.
Published producer revision:
[`afe666e06457added4eb79a376232891ffb9f9ee`](https://github.com/RecastIR/forge/commit/afe666e06457added4eb79a376232891ffb9f9ee),
source tree `0432d144cc4d63de0f8b8a7bd35bff2783c048fe`.

| Check at the published source | Result | Evidence/scope |
| --- | --- | --- |
| Pinned Go `test .` | Passed | Also repeated with `-count=1 -json`: 43 top-level tests, 141 passing test/subtest events. Test events include nested controls, not 141 independent native mechanisms. |
| Pinned Go `vet .` | Passed | Exact Go1.27.4; raw stdout/stderr and exit 0 retained. |
| `-prepare-build` | Passed | Clean committed source, pre-build snapshot, embedded source/revision/tree identity, executable digest and actual Go build metadata. |
| Execute the compiled runner on Linux | Correctly blocked, exit 2 | Producer binding validated; unsupported native host and unavailable selected Apple/LLVM tools do not become negative-control success. |
| Offline replay of the Linux capture | Valid blocked capture, exit 2 | `native_qualified: false`, complete eight-experiment inventory, O0/O2 both unattempted. |
| Historical Python and Go preflights | Preserved; replay remains blocked | All original receipt, source archive and raw observation bytes unchanged. |
| Go formatting and `git diff --check` | Passed | Exact pinned `gofmt`; no production C++ changes. |
| `make format-check` | Blocked before formatter launch | CMake unavailable in this Linux environment. |
| `make lint` | Blocked before analysis | Existing lint preset/dependencies unprovisioned. |

The portable results and complete retained compiled producer are in
[`linux-pinned-runner.tar.gz`](evidence/build1v/linux-pinned-runner.tar.gz),
with an external [archive identity and outcome record](evidence/build1v/linux-pinned-runner.json).
For the original v3 verification, build the verifier from the trusted
producer revision above and use its `-verify` mode on the extracted `capture/`
directory. The [historical replay procedure](retirement/reproduction.md#historical-reads)
also checks the archive digests and current legacy reader. It treats the
archived binary as data.

The first bootstrap development attempt compiled successfully but failed its
metadata qualification because Go omits `-ldflags` metadata under `-trimpath`.
The original attempt is retained in
[`linux-bootstrap-failed.tar.gz`](evidence/build1v/linux-bootstrap-failed.tar.gz)
and [its outcome record](evidence/build1v/linux-bootstrap-failed.json), including
its unpublished local commit bytes and complete source snapshot. The correction
removes `-trimpath` from this research producer build and adds a real pinned-build
metadata regression. It does not change the module pin or substitute an older
Go compiler. The failed attempt remains failed.

### Native execution ledger

[Native qualification run 48095521342](https://github.com/RecastIR/forge/actions/runs/48095521342)
was selected for the published producer above. Job `147580425201` requests native
`macos-26` ARM64 with the existing host/LLVM provisioning and exact Go1.27.4.
At the retained observation (December 8, 2026, 10:45:38 AM EST), GitHub still
reported the job **queued**, with no assigned runner and no executed steps.
The [hosted attempt record](evidence/build1v/native-attempt-1.json) binds this
observation to the actual run, job, source tree and workflow. No native result
exists yet. BUILD.1-V is therefore **incomplete**, and BUILD1-NATIVE-1–7 remain
**not run/unqualified**. A queued job, source inspection, Linux success or a
synthetic parser control cannot close them.

The hosted test and vet stages qualify the exact clean checkout used by the
snapshot build. Their raw logs, exits and stage outcomes are retained alongside
the native capture. `-verify native/` reconstructs native mechanism evidence and
producer compilation; full runner qualification also requires those separate
hosted test/vet outcomes. The workflow refuses native execution if either fails.
No required production gate, Windows/Wine reference behavior or BUILD.0
performance experiment is changed or rerun here.

### Memory and Resource Safety

The runner owns fresh output directories and immutable input snapshots, writes
raw streams directly to files, bounds child processes and conservatively rejects
incomplete group cleanup. Artifacts are compared at production and consumption,
including selected tools, linker operands and the executed image. The offline
parser bounds Mach-O offsets/symbol/relocation references and rejects unsupported
or contradictory forms. Tests cover tampering, malformed input and process
failures; synthetic files establish parser behavior only. No production memory
lifetime or guest access guarantee changes, and no sanitizer result is claimed.

## Original BUILD.1 validation record

The following record describes the original reviewed attempt. Its then-current
toolchain and native limitations are historical, not results of BUILD.1-V.


## Historical BUILD.1 reviewed change

The source audit starts from main
20b0d8d984ec8a35e253c034d59194d252bf93bb, including merged BUILD.0/0a
and BUILD.0b. A later fetch during the task confirmed the same main revision.
The change adds architecture, contracts, resource and qualification documents,
the decision/invariant ledger, isolated original LLVM fixtures and a research
driver under the existing pinned Go module. It adds one documentation-index
entry.

No production compiler/runtime, instruction selector, reference fixture,
expected observation, existing BUILD evidence, module pin, default build or
CI workflow is modified. The runner remains outside default builds and CI
under accepted MEM D-P4/Q9.

## Local repository checks

These observations were made on December 8, 2026, on Linux x86-64 with
Python 3.12.16. Test counts belong to the separate commands shown.

| Command or check | Result | Scope |
| --- | --- | --- |
| python3 -B tests/differential/test_qualification.py | **Passed: 70 tests, 2.057 s** | Existing instruction-association structural and protection regressions; no new CPU qualification claim |
| python3 -B tests/benchmarks/compilation/test_summary.py | **Passed: 157 tests, 6.126 s** | Existing compilation-evidence summary/validation regressions; no native scalability matrix repeated |
| make format-check | **Blocked before formatting**; exit 2 | Make reports that cmake is absent. Required command attempted; the formatter did not run |
| make lint | **Blocked before static analysis**; exit 2 | Required lint preset/dependencies are unprovisioned. No clang-tidy result |
| Local Markdown file/heading links | **Passed after corrections: 185 links across 8 documents** | New documents; confirms references resolve, not semantic validity |
| Retained preflight source/log identity | **Passed: 45 digests** | Current and historical producer inputs/raw observations, with earlier changed sources archived; all attempts remain blocked |
| Whitespace/diff check | **Passed** | Changed/new tracked files after staging, with no unrelated production changes |
| Independent source/contract review | **Completed; corrections applied** | Review described below; not an execution or formal proof |

The formatting failure was:

    make: cmake: No such file or directory
    make: *** [Makefile:15: format-check] Error 127

The lint command requested provision of the repository's lint preset. No
dependencies or quality rules were changed to bypass these prerequisites.
Normal hosted checks remain enabled and their actual status belongs to the
PR. Known independently tracked reference-capture failures remain CI.4 work.

## Research tooling and experiment evidence

The canonical runner uses the unchanged tools/go.mod requirement and
**go1.27.4** pin. The available explicit Go 1.26.5 toolchain cannot build it.
Test, vet and run attempts with GOTOOLCHAIN=local were rejected before
compilation; no implicit download or module-version downgrade was used.
The [experiment record](README.md) links the exact current and historical
preflights, command arguments, source/tool identities and raw diagnostics.

The available Go 1.26.5 gofmt was used only for parsing and formatting the new
Go sources. It is not pinned compilation, vet or test qualification. The
prepared child-process false-pass controls remain unrun under the required
toolchain. Historical Python-draft controls do not qualify the canonical Go
replacement; its original blocked attempt remains explicitly historical.

The local host has no selected LLVM 23.1.5 or Apple native toolchain and cannot
execute native macOS ARM64 code. For both O0 and O2:

- LLVM module verification and negative musttail verification: **not run**.
- ARM64 Mach-O object generation and native tail-branch inspection: **not run**.
- Positive linking and intended unresolved/duplicate symbol rejections: **not run**.
- Native direct/recursive/tail/shared-state execution: **not run**.
- Forge integration and translated guest equivalence: **not implemented or
  qualified by this research**.

The BUILD.1 task permits explicit unresolved feasibility obligations. They are
enumerated as BUILD1-NATIVE-1–7 and BUILD1-INTEGRATION-1–2 in the experiment
record. Native mechanism qualification is a gate for BUILD.2b; actual translated
execution and the independent guest/profile observations remain BUILD.2c gates.
A prepared fixture or blocked environment check never counts as either.

## Review record

Independent reviewers checked the resource model against current analysis
and lifetime sources; the contracts against context/call/tail/callback,
shared-image and publication code; and the qualification plan against current
test sources and CPU-QD requirements. Applied corrections include:

- Correct process/image emission source links.
- Concrete existing complete-module/core-object compatibility through the
  same emitters, with support co-located for those API outputs.
- Explicit managed/function body signatures, parameter order and descriptor
  compatibility, while keeping entry adapters separate.
- Static definedness and flag proofs distinguished from stored values and
  unavailable complete fault-state snapshots.
- Original tail-frame identity distinguished from the incoming transfer-site
  RVA used for forwarded-registration provenance.
- Artifact support ownership distinguished from live process occurrences.
- Accepted Forge safety-policy observations distinguished from Windows
  platform-reference behavior.

The final review also checks isolated runner failure classification, retained
input/log identities and the absence of native-success claims. It found and
corrected a possible false pass when a nonzero root returned the intended
diagnostic while a descendant still held output pipes. The prepared runner now
requires the process group to be absent and records a remaining/uninspectable
group as infrastructure failure; its focused helper control is still unrun.
Process-group escapes, drainage and actual linker-selection binding remain
explicit native qualification limitations in the experiment record. The self-review
checks the changed files, discoverability, non-goals and cross-document
consistency. Future native capture may expose a fixture, toolchain or interface
issue; the architecture retains that possibility.

## Memory and Resource Safety

Production lifetimes and guest access behavior are unchanged. The proposal
traces snapshot/parser/decoder borrows, recovered-site/analysis borrows,
module/context destruction, support-template/runtime-occurrence ownership and
private staging/publication. The research runner owns fresh capture directories,
snapshots its LLVM inputs, retains command streams and has explicit timeout
handling; that native execution path remains unqualified.

No sanitizer was run for the new tooling or production compiler/runtime in this
task. Future ownership refactors must exercise failed construction, early
destruction, subprocess failure, callbacks and publication failure under their
own relevant tests. No source-lifetime deduction is reported as a measured
memory reduction or an end-to-end resource bound.
