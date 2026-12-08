# FS.1 validation record

This record separates the audited production revision, committed experimental
producers, native observations, model results and repository checks. None of the
fixtures executes a filesystem API through Forge.

## Revisions and retained evidence

The production source audit is pinned to
`34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`. IO.1a is present through merge
`2f27727a35f56a1d9977e38c3af7a4a58bffe594`. The separate IO.1b research inspection
used `a7b8dd72aa5e9e0f787724b67ce576fcf2bd82f6`; it is not part of this baseline
and is not accepted production architecture.

The initial experimental producer was
`f925607bf2532e6e5f93f9b584d8ace5a4b98682`. The first correction,
`5aa4cbd3546a60032271209c25585af1420dddf7`, separated classic replacement of an
open target from closed-target replacement. The next Windows/model/Linux
producer, `f729bf035ecdcbdc2a8374544f63cb8853682658`, additionally separates
default DeleteFileW behavior from explicitly selected classic disposition and
tests recreation while old data handles survive. Existing failed evidence
remains unchanged. [The capture ledger](captures.json) pins every
retained receipt and raw file; each receipt supplies the exact producer/source
hashes, compiler, command arguments, outputs and status. Documentation and evidence
additions are outside the five-file producer scopes.

The [qualification README](README.md#retained-results) gives the actual result
inventory. Historical integrity is distinct from a successful experiment:
`windows-f925607-failed` has a valid source/output record and an unsuccessful
execution. `windows-5aa4cbd-failed` executed and cleaned up successfully but failed
semantic validation. Neither contributes a successful Windows native gate.
`windows-f729bf0` passes that gate independently; no earlier receipt was relabeled.

The subsequent Darwin producer `96260ece63fec881e421ecd0d17955d5cbf90c08`
failed normal and sanitizer compilation before execution: the absolute Apple
Clang executable lacked an explicit SDK sysroot. Its separate 128 MB APFSX image
creation also failed before attachment. Both receipts and the setup log remain
unaltered. The correction adopts IO.1a's existing recorded SDK-path lookup and
exact `-isysroot` argument, with negative controls for a missing, mismatched or
multiline SDK selection. The image retry uses 8 GiB of virtual sparse capacity,
not an 8 GiB preallocated file. No semantic predicate was relaxed for either
setup failure.

The corrected capture producer is
`1462b8028bf65d3974fb23c1f60a63d743751041`. Windows, model and both Linux profiles
were recaptured successfully at that exact revision. The Windows/POSIX/model
fixture sources themselves did not change for the SDK correction; the capture
driver and receipt predicates did, so their full source scopes were requalified
rather than silently attributed to the earlier producer.

Darwin normal and ASan/UBSan captures at `1462b80` also passed on the default
case-insensitive APFS volume. They record macOS 26.7.2 (25G332), ARM64, kernel
25.6.0, Apple clang 21.0.0 and SDK 26.5, with matching SDK lookup/compile paths.
Each passes sixteen semantic corruption controls, three legitimate-variation
controls and eight receipt controls. Native execution and cleanup emitted no
diagnostics. The separate 8 GiB image request still failed with `-fs APFSX`, so
the run is not an aggregate CI pass and supplies no case-sensitive observation.
That setup log is retained; a recipe-only retry uses the full filesystem
personality name without changing the fixture, capture driver or predicates.

The final Darwin producer `5cddc7fdd21fb25b0730420e57e9074e05f58c53` passes
normal, sanitizer and case-sensitive captures. Its native help lists the accepted
`Case-sensitive APFS` spelling; image creation, attachment and inspection pass,
and the log ends with successful ejection. The image is writable, unencrypted,
owners-disabled case-sensitive APFS with 4,096-byte allocation blocks. Its
native `statfs` mount matches the fixture's selected parent. ASCII case variants
name distinct objects; the tested composed/decomposed Unicode names still alias.
This closes the missing native APFS-CS probe profile, not the guest resolver's
implementation gate. All latest producer scopes are unchanged at `5cddc7f`.

Final historical validation with `--self-check --require-native` succeeds for
23 retained receipts: 19 recorded successful captures and four preserved failed
captures. Both failed image-setup logs are separate from those receipts. The
required Windows/NTFS, Darwin/APFS-CI and Darwin/APFS-CS set has no missing native
profile. Failed outcomes remain failed despite valid provenance. The final
review patch restores `.github/workflows/ci.yml` to its audited baseline bytes
and leaves no active FS.1 Windows workflow; the reusable recipes stay in this
research package.

## Local repository checks

Checks were performed on Linux x86_64. The runtime sources were unchanged from the
audited baseline. The runtime-only build and CTest execution used producer
`f925607`; the corrected producer changes no runtime/build source.

| Check | Exact invocation or selected tool | Outcome and scope |
| --- | --- | --- |
| Initial prescribed format command | `make format-check` | Failed because `cmake` was absent from the default PATH; not a source-format failure. Repeated through the repository's script with the installed tools below. |
| Whole-tree format check | `PATH=/workspace/scratch/f229b9fc7f0a/quality-tools/clang_format/data/bin:$PATH /workspace/scratch/f229b9fc7f0a/quality-tools/cmake/data/bin/cmake -DACTION=format-check -DFORGE_RUNTIME_ONLY=ON -P cmake/quality.cmake` | Passed with clang-format 23.1.5. The runtime-only flag selects the standalone formatter; `cmake/style.py` still selects the repository's files. |
| Changed native fixture formatting | `/workspace/scratch/f229b9fc7f0a/quality-tools/clang_format/data/bin/clang-format --dry-run --Werror docs/research/guest-filesystem-qualification/windows.cpp docs/research/guest-filesystem-qualification/posix.cpp` | Passed after the Windows correction. |
| Prescribed static analysis | `make lint` | Not completed locally: the lint preset/dependencies were not provisioned. Hosted repository analysis is reported separately; native fixtures use their recorded strict compiler warnings. |
| Runtime-only configure | `/workspace/scratch/f229b9fc7f0a/quality-tools/cmake/data/bin/cmake -S . -B build/tmp/fs1-runtime -G 'Unix Makefiles' -DFORGE_RUNTIME_ONLY=ON -DCMAKE_BUILD_TYPE=Debug` | Passed, GCC 14.2.0. |
| Runtime-only build | `/workspace/scratch/f229b9fc7f0a/quality-tools/cmake/data/bin/cmake --build build/tmp/fs1-runtime --parallel 3` | Passed. Existing GCC shadow warnings were not suppressed or modified. |
| Runtime tests | `/workspace/scratch/f229b9fc7f0a/quality-tools/cmake/data/bin/ctest --test-dir build/tmp/fs1-runtime --output-on-failure` | 4/4 passed: `runtime_contract`, `runtime_process_admission`, `runtime_sleep_adapter`, `runtime_c_smoke`. These are Linux runtime checks, not Darwin qualification. |
| Shared revision/evidence mechanism | `python3 -B docs/research/test_evidence_revisions.py` | 21/21 passed after fetching the recorded historical objects. Earlier attempts passed the eight mechanism tests but skipped 13 retained-evidence tests because history was missing; no current source was substituted. |
| Go analysis | `GO111MODULE=off /workspace/scratch/64187f086668/review-tools/go/bin/go vet docs/research/guest-filesystem-qualification/model.go` and the same command for `capture/main.go` | Both passed with Go 1.26.5. |
| Whitespace | `git diff --check` | Passed after the correction. |

The absolute executable paths describe this execution environment. Reproduction
on another machine should select the same required tool versions through the
repository's normal provisioning rather than recreate these scratch paths.

## Hosted repository checks and their exact scope

The successful `macos-presets` job
[`147073236431`](https://github.com/RecastIR/forge/actions/runs/47946304567/job/147073236431)
tested synthetic merge `d9fc1493bdc46c810f429144fa31a22ed46fa3e3`: FS.1 head
`f729bf035ecdcbdc2a8374544f63cb8853682658` merged with then-current main
`b2a44e51a89b0093dcbe1584e7ca401eb0993846`. The audit still targets `34ce8cac`;
the different CI merge revision does not silently advance it. Native FS captures
check out their exact recorded producer separately rather than use this merge.

The retained [repository-check ledger](repository-checks.json),
[producer record](validation/ci-presets-f729bf0/producer.json) and
[analysis record](validation/ci-presets-f729bf0/analysis.json) record:

- Release, Xcode Debug, Xcode Release build/CTest, and layout stages: passed.
- Selected `fixtures` and `cli` CTests: 2/2 passed in each of the three preset
  executions. This is not a claim that the full native Dev regression suite ran.
- Static analysis: passed under the repository's `owned` scope and default
  filtering policy (`FORGE_FULL_MACOS_LINT=0`), LLVM/clang-tidy 23.1.5. The
  standalone research fixtures are qualified by their native strict-warning
  builds, not this compile-database analysis.
- Host: macOS 26.7.2 (25G332), ARM64, Xcode 26.6 (17F113), SDK 26.5 (25F70),
  Apple clang 21.0.0. These identify the preset job; filesystem volumes and their
  configuration are established by the separate native captures above.

The same run's Linux formatting job passed. Its `macos-dev` and `macos-sanitize`
jobs were cancelled when the capture was moved to the first macOS allocation;
the aggregate `regression-gate` therefore failed on incomplete stages. No source
test failure is inferred from that scheduling outcome, and the aggregate run is
not reported as passed. The temporary wiring stays within the three ordinary
macOS allocations and is removed from the final research diff.

## Capture and semantic validation

For each producer, local model and Linux captures used the Go driver with that
exact `--expected-revision`. Every attempt used a fresh output directory under
`build/tmp/fs1-captures`. The [README](README.md#capture-from-a-committed-producer)
gives portable invocations; the receipts contain the exact commands actually run.

The Linux native profile is Linux 6.18.64, x86_64, tmpfs, GCC 14.2.0 and 64-bit
`off_t`. It is portability and validator evidence only. The sanitizer capture
adds `-fsanitize=address,undefined -fno-sanitize-recover=all
-fno-omit-frame-pointer`, with `ASAN_OPTIONS=detect_leaks=0` and
`UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`. It instruments and exercises
the standalone POSIX fixture translation unit, not Forge, system libraries or
the kernel. Leak detection and race detection are not claimed.

The model executes 21 bounded schedules and eight nonempty R/W/D sharing tuples.
Its fifteen negative controls challenge sharing direction, incarnation reuse,
publication cutoff, reservation loss, effects, position ownership and native
close timing. Linux native validation has fifteen negative and three positive
controls. Four additional receipt controls challenge false sanitizer claims,
execution/build-target mismatch, architecture mismatch and malformed binary
identity. Native Windows and Darwin controls are listed with their actual runs.

```sh
python3 -B docs/research/guest-filesystem-qualification/validate.py historical \
  --evidence docs/research/guest-filesystem-qualification/evidence --self-check
python3 -B docs/research/guest-filesystem-qualification/validate.py applicability \
  --evidence docs/research/guest-filesystem-qualification/evidence --target HEAD
```

Use `--require-native` only to demand all three native profiles. A failed native
attempt, a passing model, or Linux execution does not satisfy that gate. A change
to the recorded predicate source changes its applicability scope even if the
fixture source is unchanged; corrected-producer captures qualify that new scope.

## Memory and resource safety review

The standalone native fixtures own their handles/descriptors through move-only
RAII wrappers. Ordinary duplicate operations acquire one additional native owner;
closing one cannot release another's capability. Temporary directories track a
finite owned name set and perform bounded cleanup. Child processes use completion
handshakes and bounded waits; no test dereferences freed guest or native storage.
The Windows retirement child deliberately leaves a duplicated handle to native
process-exit cleanup, observed by its parent.

The initial Windows failure exposed a semantic assumption, not a memory-ownership
escape: classic replacement of an open target failed, and unwinding released the
fixture's owners. The corrected experiment closes every source/target/observer
handle before its second replacement attempt and distinguishes reopening the old
hard link from retaining an open handle through replacement.

The Go model uses live storage and explicit counters; its checks establish the
modeled transitions only. File-resource retention never becomes guest memory
authority. The report requires original-binding copyback or a verified
whole-call no-mutation precondition, and preserves cleanup before current public
terminal results. Real guest-handle publication, allocation-failure sweeps,
namespace races, close-error ownership and native retirement integration remain
production-consumer gates.

## FS.1a validation

This follow-up begins at reviewed head
`58ed2223a9fac13e6e3b677a4fc815e193cdd4c7`. Before modification,
`historical --self-check --require-native` reproduced 23 accepted receipts:
19 successful captures and four preserved failed captures, with no native gaps.
The previously pending baseline Forge CI run
[47955006670](https://github.com/RecastIR/forge/actions/runs/47955006670)
subsequently completed successfully. That is a baseline result, not qualification
of the FS.1a revision.

The corrected model/validation producer is
`edf15423810f906d481ff1f681840d4a9e53dcb4`. Its separate
[v2 model receipt](evidence/model-v2-edf1542/receipt.json) and
[raw observations](evidence/model-v2-edf1542/raw.json) are registered under
`lifecycle-causality-v2`. The driver remains unchanged and records all six ordered
model stages: source identity, toolchain, compilation, execution, semantic
validation and final source identity. Both identity observations match the
committed six-file scope, including `lifecycle.py`.

The model ran on Linux amd64 using Go 1.26.5 and passed all 21 bounded schedules
and eight sharing tuples. Repeated development executions were byte-identical.
The model uses no native filesystem calls and does not qualify Forge production
code. Its write remains committed before the completion/close/retirement
permutations. The original v1 evidence retains only its aggregate-transition
scope; it cannot satisfy the v2 gate.

### Corrected qualification and controls

| Layer | Result |
| --- | --- |
| Authoritative historical inventory | 24/24 receipts consistent: 20 recorded successes and four retained failures; all original native gates satisfied |
| Lifecycle v2 controls | 21 targeted negatives rejected at their intended layers, including FS-N01–FS-N08; four positives passed |
| Ledger/hosted provenance controls | 32 negatives rejected at their intended layers, including FS-N09–FS-N15; four positive categories passed |
| Historical producer contracts | 156 negatives rejected at their intended predicates, including FS-N16–FS-N23; all 24 applicable successful/failed captures remain positive contract cases |
| CLI boundaries | 7/7 tests passed; raw and standalone validation cannot satisfy historical/native gates; selected-receipt bypass and missing retained raw observations reject |
| Original semantic controls | Existing native identity/case/Unicode positive variations and historical v1/native corruption controls remain accepted/rejected as intended, with layer/reason reporting |
| Source applicability | V2 model scope is unchanged at its committed producer. Original native/v1 observations retain historical validity while changes to validator/revision/model sources are reported separately. |

All 23 required corruption classes are covered. The
[control record](validation/fs1a/controls.json) reports each lifecycle, inventory,
legacy/native semantic and receipt control's layer and reason. The
[producer-control record](producer-contract-controls.json) separately records
exact command/instrumentation controls across both historical driver contracts
and old/new identity-helper contracts. Coordinated semantic mutations cross
raw/normalized equality, and coordinated substitutions cross outer digests before
the intended layer rejects. No incidental stale hash is credited as a semantic
or producer-contract rejection.

The [review disposition](fs1a-review.md) links the three pinned false-pass
reproduction records. Cross-review additionally found and corrected invented
v2 identity markers on old producers, Linux compiler-version disconnection,
contradictory Darwin OS/SDK output, standalone missing raw files, evidence-root
symlink handling, and ledger/receipt reread consistency.

### Historical preservation and native recapture

The [machine-readable validation record](validation/fs1a/validation.json)
contains the original evidence-file SHA-256 manifest and preservation checks.
All 47 original evidence files remain byte-for-byte identical: 23 receipts,
21 raw observations and three APFS setup logs. All 23 original capture-ledger
entries remain identical inside the new versioned envelope. All capture
producer revisions remain ancestors of the correction branch.

Native `windows.cpp`, `posix.cpp`, `capture/main.go`, the production source audit,
production code, build files and active CI workflows are unchanged from the
reviewed revision. Windows and Darwin recapture was not needed: the corrected
validators exposed evidence-mechanism gaps, not a native fixture defect. No
additional native experimental matrix was run. Existing failed compilations,
failed executions, failed semantic validation and failed APFS setup attempts
remain failures and contribute no successful profile.

Offline provenance validation checks retained consistency and available Git
relationships; it does not authenticate historical hosted execution or rehash
unavailable artifact/executable bytes. All recorded synthetic event objects were
available for this check and passed direct producer-parent/workflow binding.
Future clones without those optional event objects report that graph limitation
explicitly; producer/workflow source history remains mandatory. Preserve producer
commit identities in the eventual merge rather than squashing/rebasing them away.

### Repository checks

These checks use the corrected research sources; runtime/build sources remain
identical to the reviewed baseline. Exact invocations and outcomes are retained
in the machine-readable record linked above.

| Check | Result and scope |
| --- | --- |
| `validate.py historical --self-check --require-native --require-model-v2` | Passed with 24 ledger-bound captures and all required native/v2 profiles |
| `validate.py applicability --require-native --require-model-v2 --target edf15423810f906d481ff1f681840d4a9e53dcb4` | Passed; historical validity and source applicability remain separate |
| `test_validation.py` | 7/7 passed |
| `test_evidence_revisions.py` | 21/21 passed, no skips after fetching the required historical RTP objects |
| `go vet model.go` and `go vet capture/main.go` | Passed with Go 1.26.5, standard library only |
| Model determinism and `gofmt` | Passed; repeated JSON output identical |
| Python compilation, JSON parsing and whitespace checks | Passed |
| `make format-check` | Default PATH lacked CMake; rerun of the actual repository formatting script with CMake 3.31.6 / clang-format 23.1.5 passed for the whole tree |
| `make lint` | Not completed locally: lint preset/dependencies are not provisioned. Final hosted presets/static analysis supplies this gate. |
| Runtime-only configure/build | Passed with CMake 3.31.6 / GCC 14.2.0; existing shadow warnings unchanged |
| Runtime CTest | 4/4 passed: runtime contract, process admission, sleep adapter and C ABI smoke |

The final branch head, synthetic merge identity, completed hosted run and
`regression-gate` result are recorded in the PR #66 completion report after
publication. Earlier, pending or superseded runs are not credited as final-head
qualification. Documentation/evidence registration commits after the producer
do not change the model's recorded source scope.

### Memory and resource safety

The Go machine retains bounded model objects through scenario completion and
serialization; trace snapshots copy values and stable binding identities. The
independent replay derives live/pending/operation/storage obligations before
allowing semantic cleanup or native destruction. Controls exercise each
retention boundary, stale identity and no-effect post-retirement close.

Historical validation does not execute old producers. Canonical evidence paths,
symlink rejection and ledger-bound receipt equality prevent filesystem escape
or qualification of a different reread record. Source caches contain immutable
Git bytes within one validation invocation. Native RAII owners and their existing
sanitizer scope are unchanged. Neither the logical model nor Python validation
adds a production race, native memory-safety, MEM-copyback or broader sanitizer
claim.
