# Verification and remaining obligations

## Offline reproduction

Use the full research branch history, including both diagnostic commits,
and a separate clean local checkout `A` at the [pinned #129 commit](integration.md)
in the same object store. The historical reader requires the recorded Git
objects even after a squash merge. Run from this research checkout. `TOOLS`
is the existing provisioned Forge tools directory. No download is needed.

```sh
set -eu
D=docs/research/application-workloads/a2-rec2b1c
P=/opt/homebrew/opt/python@3.12/bin/python3.12
export PYTHONPATH="$TOOLS/venv/lib/python3.12/site-packages"
export PATH="$TOOLS/venv/bin:$TOOLS/llvm-23.1.5/bin:$PATH"
export LLVM_CONFIG="$TOOLS/llvm-23.1.5/bin/llvm-config"
export LLVM_DIR="$TOOLS/llvm-23.1.5/lib/cmake/llvm"
export FORGE_STYLE_BASE=827e96d753a96bbbc25a75735c802431c7b38947
(cd "$D" && shasum -a 256 -c SHA256SUMS)
"$P" -B "$D/verify.py"
"$P" -B "$D/test_replay.py"
"$P" -B "$D/history.py" "$A"
"$P" -B tests/integration/test_qualify_native_ctest.py
"$P" -B tests/integration/test_process_inventory.py Admission
"$P" -B tests/differential/test_coverage.py StageOrchestrationTests
"$P" -B tests/differential/qualification.py --structural-only
"$P" -B -Werror -m tabnanny "$D"
make format-check
(cd docs/research/application-workloads/a2-crt1/hosted && shasum -a 256 -c SHA256SUMS)
```

The following additional checks used the original private builds, the
pre-F1 reviewed checkout `R`, the retained hosted extraction and the
interrupted allocation `W`. They only read existing producer records.
The output directory must be new.

```sh
"$P" -B "$D/local_history.py" "$A" "$R" | cmp - "$D/receipts.json"
(cd "$A/build/tmp/rec2b1/history/a2-crt1/evidence" && shasum -a 256 -c files.sha256)
T=$(mktemp -d)
"$P" -B "$D/package.py" "$W" "$A" "$TOOLS" "$T/rebuilt"
diff -qr "$T/rebuilt" "$D/evidence"
```

The observer is an archival CPython attachment to the two original
unittest methods. It is bound to the spent allocation, including its
preflight refusal. Do not run it as a new launch tool. The small Python
readers reuse the existing profiler, source discovery, native oracle and
historical verification paths. No new standalone project tool, build
dependency or production authority is introduced.

### What the checks establish

| Check | Result and boundary |
|---|---|
| Source inventory and retained evidence | Recomputed 100 main and 101 application method identities, all three profiles, the 1b reader and its 18-row CSV, control and omission indexes and both CI.5 ZIPs with 97 and 17 members. |
| Local historical records | Original failed gate reconstruction and saved dispatch matched. Reopened the original focused streams, JUnits and products. Verified nine A2.CRT.1c publication hashes, 145 extracted files and the three native job ZIP bindings. No new hosted gate replay or qualification is claimed. |
| Observation replay | 48 launches and terminal bytes, paired clock summaries, three co-scheduled timeouts, failure markers and budget reconciled. A second redacted export matched byte for byte. The expected failed subset is rejected by native_oracles. |
| Negative controls | 23 passed. Covers missing and repeated work, foreign source/adapter, wrong interpreter, product, PE or executable, shortened streams, missing close, bad order, terminal and timeout changes, configuration, sibling substitution and diagnostic misuse. |
| Existing synthetic tests | Six qualification-evidence tests, eight process inventory Admission tests and all nine StageOrchestrationTests passed. The invalid generator message is an expected negative control. No process timeout exercise was added. |
| Static validation | Formatting with LLVM 23.1.5, Python warning-as-error compilation via `compile` and indentation checks, structural qualification (29 active contracts unchanged), link checks, scope and whitespace checks passed. Structural mode imports no execution evidence. |
| Darwin ARM64 | The six focused methods passed. The selected Dev fixture passed and all three concurrent tests timed out. No qualifying receipt resulted. |

### Memory and resource safety

The focused Sanitize configuration used the existing ASan/UBSan builds
of the CLI, core, executable contract, startup and runtime. The methods
exercised both contract and CLI publication, deployment and execution.
All 20 retained otool records list the ASan dynamic dependency. This does
not establish instrumentation of emitted guest instructions or coverage
of the whole suite. The local host was macOS 26.7.3 ARM64 with Xcode 27.2
and CMake 4.5.1. The [production host policy](../../../testing.md#hosted-macos-runners)
specifies Xcode 26.6. A [historical ASan stall](../../ci-performance-audit.md#host-inventory-and-production-decision)
used a different Xcode and OS combination. Do not infer the same cause
here or transfer the local observations to a hosted assignment.

The unmodified test driver owned each program and temporary directory.
The monitor only borrowed Python frame values during callbacks and kept
timestamps, stream lengths and status. It registered no child handler.
The detailed traces reached context exit, the six unittests completed and
the monitor was released. CTest's interrupted scripts have no corresponding
independent descendant confirmation. No marker was cleared.

The full C++ build, clang-tidy `make lint`, sanitizer build, aggregate,
differential campaigns and hosted workflows were not run for this
research-only diff. There is no changed C++ translation unit. Native
experimentation stopped with the first failed cohort.

### Reading the evidence

[Six original JSONL streams](evidence/) have unmodified monotonic stamps,
producer and observation IDs, command order, exact native bytes in hex,
status and hashes. Timing columns in [CSV](timings.csv) are nanoseconds
except identity fields, ordinals, booleans and status. Empty phase columns
mean unavailable. Products are SHA-256. [Bindings](evidence/bindings.json)
include the original registered argv digest, tool products and input PEs.
[Archived helper streams](evidence/preparation.json.gz) hold the other
commands' stdout and stderr. [Local hashes](evidence/local-hashes.json)
refer to originals before replacing checkout, build, tool and temporary
prefixes with `$APP`, `$RESEARCH`, `$WORK`, `$TOOLS` and `$TMP`, suppressing
the XML host name and trimming trailing whitespace in pressure samples.
The private configure log is represented by its digest. The public
manifest hashes published bytes. These checks detect inconsistency in
trusted records. They cannot establish an absent retirement event,
authenticate a new producer or recover missing output.

## Before any future qualification

1. Resolve quarantine through the owner. Obtain independent acceptance of
   any design and separate permission for a fresh allocation. Require
   complete independently observed baseline/treatment pairs in [prescribed
   order](experiments.md), before repetition across either suite. Hold
   the same 3/2/1 workers and representative companions. A single pair
   remains preliminary. Reject identity drift, weaker work, new timeouts,
   uncertain cleanup or insufficient repeatability. Require evidence for
   both targets and effects on the other suites and job budgets.
2. Keep F1 closed and the 1b investigation accepted. The original
   `arithmetic/memory_or32rm` Release differential timeout remains
   unresolved and non-reproducing. The 18 serial observations do not
   establish four-worker reliability. Preserve the failed 81/82 result,
   all other interrupted roots and their markers. No automatic retry.
3. Preserve all 52 controls, 13 omissions, independent 256-state and
   256-edge limits, full-width saved guard, proven service effects and
   frame ownership. Preserve both frozen qrencode inputs at `0x140000000`
   and `0x143210000`. The 13 Release identities remain provisional. Debug
   still stops at `msvcrt.dll!atoi` and Release at the byte-indexed jump.
   No application was run, distributed or admitted. Strict AOT only.
4. On a separately authorized exact final integration, require canonical
   interpreter and launcher checks, fresh fixtures and builds, Dev 89/89,
   Sanitize 89/89, selected Release 7/7, Xcode Debug and Release, independent
   oracle verification and producer-bound native, process, lift, saved
   dispatch, reference, retirement and memory receipts. Validate all 64
   saved executions per required configuration and every failure path.
   A changed selection requires reviewed predecessor/successor equivalence
   and exact inventories before execution.
5. Retain all applicable Debug and Release differential and mandatory
   negative suites, four hosted differential workers, existing deadlines,
   Windows and Wine references, 19 ordinary plus five managed claims and
   independent regression-gate replay. Bind revisions, run, attempt, jobs,
   artifacts, downloads, logs, commands and complete outputs to the actual
   producers. Both workflow path selectors (24 compatibility and 30 query
   pathspecs) match no paths in this evidence branch. Both match recovery.cpp
   and recovery.h on #129. Recompute on the final diff. If selected, require
   termination, abort, query, SDK, Windows and Wine work as applicable.
   No prior subset closes an earlier failed gate.

F2 requires a separately authorized campaign and independent acceptance.
The accepted recovery performance findings have not been reopened.
