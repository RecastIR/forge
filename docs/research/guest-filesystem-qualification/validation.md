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
open target from closed-target replacement. The final Windows/model/Linux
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
