# Replay the Release recovery checkpoint

[Result and interpretation](README.md) · [Expected ledger](ledger.txt) ·
[Measured observer times](times.tsv)

Use one exclusive Mac slot and Bash from the root of the candidate worktree.
Coordinate with #156 and check for active Forge work before each batch. Stop
if the slot is unavailable, any check fails, or a pin, base, diagnostic or
stream disagrees. Use local objects and existing tools. No provisioning,
product build, guest execution or hosted job is needed. Keep all scratch
private. Only the last observation section requires the application.

## Review regression checks

The historical source pins, digests and measurements below apply to
[the original checkpoint](https://github.com/RecastIR/forge/blob/2884f0da361943aca0b51c1004eddfbb39d00ee7/docs/research/application-workloads/a2-rec5-release/replay.md).
Use that revision for historical reproduction. To test the review fixes
from a clean checkout of the updated PR, set `LLVM_CONFIG` as described in
[Public compiler checks](#public-compiler-checks) and follow these steps.

1. Use the first setup block through the line exporting `D`. Set
   `export H=$(git rev-parse HEAD)` and check `git merge-base --is-ancestor "$BASE" "$H"`.
   Resume at the LLVM version check through creation of `$O`. This selects
   the current sources in place of the historical compiler and test pins.
2. Run the complete focused build and test block. The saved-import suite
   includes the malformed and unknown import controls, independent IR store
   removals and mutations of the partitioned switch guards.
3. In [Independent order and observer checks](#independent-order-and-observer-checks),
   run the builds, checksum checks and `fresh.py` through the end of that
   command. The observer now copies the [test helper](../../../../tests/support/switch_guard.h)
   alongside its source and includes it in each manifest. Both revisions use
   this reader. The historical combined digest applies only to the original
   builds. Stop here for synthetic verification.

## Historical revisions

| Input | Commit | Tree |
| --- | --- | --- |
| #152 | `1269f9182dd6345993101a90b4e0402c195eb122` | `e5802d5976ceaf2ecffd3c3b6d1fb522d489069d` |
| Compiler observed | `d628e06b9d570751ed9340e0ee2153fd4b18a55c` | `c811e0e06a697637a0e1c56e71fc6778eefbf9d8` |
| Final synthetic checks | `13c67947abe47f2c637779ee8c4f357b0cfa7773` | `55e1df41e2bdd1add14c7b5947178552227625b6` |

The last revision adds a test-only assertion on both partitioned JA
successors. Its production sources are identical to the observed compiler.
The initial compiler `68105cfa6fe607e5fb91760576635c7ff66bae5e`
also produced the same binding, report and trace streams and diagnostics.
Self-review moved the saved state and edge limits ahead of excess work.
The final ledger uses only the revised candidate and the original #152
observations. No site was carried between runs.

## Offline evidence

First run the **Evidence and replay** Bash block in
[#152's instructions](../a2-rec4-guard/replay.md#evidence-and-replay)
in a clean #152 worktree. Its source checks deliberately require that
baseline. This was run before changing the compiler. Only the recorded
#129 trace and #133 CSV were read from their pinned objects.

The four public input checks passed. Normal Python and `-O` matched
`audit.txt` SHA-256
`0123b9965cd21aef37bc3d5c789304acaaba12c64002df818a69e7d323e4542f`.
Each ran 27 Z3 5.5.0 checks (23 satisfiable and 4 unsatisfiable), 7 challenge
tests, 11 controls and the historical trace comparison. Wall time was
4.95 s with peak RSS 64,028,672 bytes.

## Public compiler checks

The measurement used arm64 macOS 26.7.3 (25G342), Apple Clang 21.0.0
(clang-2100.5.3.3), SDK 27.3, static LLVM and LLD 23.1.5, Python 3.12.16
and CMake 4.5.1. Set `LLVM_CONFIG` to the absolute existing executable.
The first block checks both archived source revisions and the final
contract source. Use the same shell for the remaining blocks.

```bash
set -euo pipefail
umask 077
ulimit -c 0
unset PYTHONOPTIMIZE
export GIT_NO_LAZY_FETCH=1 PYTHONDONTWRITEBYTECODE=1
export CMAKE_BUILD_PARALLEL_LEVEL=1 FORGE_LINT_JOBS=1 OMP_NUM_THREADS=1
export ASAN_OPTIONS=halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
export BASE=1269f9182dd6345993101a90b4e0402c195eb122
export H=d628e06b9d570751ed9340e0ee2153fd4b18a55c FORGE_STYLE_BASE="$BASE"
export R="$PWD" A=docs/research/application-workloads
export D="$R/$A/a2-rec5-release"
git merge-base --is-ancestor "$BASE" "$H"
git merge-base --is-ancestor "$H" HEAD
test "$(git rev-parse "$BASE^{tree}")" = e5802d5976ceaf2ecffd3c3b6d1fb522d489069d
test "$(git rev-parse "$H^{tree}")" = c811e0e06a697637a0e1c56e71fc6778eefbf9d8
git diff --exit-code "$H" -- compiler runtime tests ':!tests/unit/local_call.cpp'
test "$(git hash-object tests/unit/local_call.cpp)" = 20594492c09db47eccb6d84029348f51378875f9
test "$("$LLVM_CONFIG" --version)" = 23.1.5
export L=$("$LLVM_CONFIG" --bindir)
export CXX=$(xcrun --sdk macosx --find clang++)
export SDKROOT=$(xcrun --sdk macosx --show-sdk-path)
export MACOSX_DEPLOYMENT_TARGET=$(sw_vers -productVersion | cut -d. -f1-2)
mkdir -p "$R/build/tmp"
T=$(mktemp -d "$R/build/tmp/rec5-release-XXXXXXXX")
export T TMPDIR="$T" O="$T/checkpoint"
mkdir "$O"
```

Extract the existing [focused build](../a2-rec3/replay.md) with the frame
unit and explicit LLD path. The checksum covers the complete resulting
script. The two builds use separate object and link cache directories.
Both use `-O0`, one link thread and one ThinLTO job. The second instruments
the focused sources with AddressSanitizer and UndefinedBehaviorSanitizer
and disables recovery. [Contracts](contracts.bash) pins the fixture
generator and selects the statements producing just the 15 stock inputs
for the existing recovery and lift probes.

```bash
sed -n '/^cat > .*focus.bash.*BASH/,/^BASH$/p' "$A/a2-rec3/replay.md" |
  sed '1d;$d;s/integer,local_call})/integer,local_call,frame_store})/;s/-fuse-ld=/--ld-path=/' > "$T/focus.bash"
echo "40501d9342a30fdc77b120faeef902bf82f8e7dd9ea5d1473eedfe789388d71d  $T/focus.bash" | shasum -a 256 -c -
for mode in focus san; do
  bash "$T/focus.bash" "$mode"
  "$L/opt" -passes=verify -disable-output "$T/$mode/native-abi.ll"
  python3.12 -B -Werror tests/integration/test_local_call.py \
    "$T/$mode/out/contract" "$L/llvm-mc" "$L/lld-link" "$L/llvm-dlltool" -v
done
bash "$D/contracts.bash" focus san
make format-check LLVM_CONFIG="$LLVM_CONFIG"
"$L/clang-format" --dry-run --Werror "$D/group.inc"
PYTHONPATH=cmake python3.12 -B -c 'import lint_scope as l; u=l.first_party_units(); print(len(l.ownership(u)),len(u))'
python3.12 -B -Werror tests/integration/test_process_inventory.py Admission -v
git diff --check "$BASE"
git diff --exit-code "$BASE" -- .github runtime tests/differential tests/fixtures/generate.py cmake
test "$(grep -c -- --require-qualified .github/workflows/ci.yml | tr -d ' ')" = 24
bash "$D/tidy.bash"
```

Both profiles passed 40 tests, including 13 saved-import methods. Both
native ABI probes verified. Both existing contract executables passed in
each profile. The inventory checks passed 8/8. Format and the 161/161
translation-unit ownership check passed. The
[scoped lint driver](tidy.bash) checked all six changed translation units
in both phases with one worker, including header diagnostics. A full
`make lint` requires the project-wide compilation database and lies
outside this focused build.

Review retained the existing nesting in `Discovery::advance` and the
complexity of `GroupDiscovery::run`. The worklist priority, failure
annotation and ownership transfer during publication remain together.
The new proof and recheck routines are separate. The existing conversion
warning in `operands.cpp` at line 179 is common to both revisions.
No warning or gate was disabled.

| Clean focused batch | Wall s | Peak child RSS bytes |
| --- | ---: | ---: |
| Ordinary build | 40.061 | 651,264,000 |
| Ordinary tests | 12.168 | 26,165,248 |
| Instrumented build | 45.207 | 758,005,760 |
| Instrumented tests | 18.547 | 49,659,904 |
| Both pairs of stock contracts, including fixture and probe builds | 16.235 | 601,145,344 |
| Focused lint | 38.875 | 868,007,936 |
| Synthetic order and limit comparison below | 2.086 | 37,404,672 |

## Independent order and observer checks

[Build the observers](observers.bash) from Git archives with each blob
verified. The original [binding observer](../a2-crt1/binding.cpp) runs
unchanged. [Preparation](prepare.py) adds a [group reader](group.inc) to
a second copy. It observes the successful group or the partial group from
the failure callback. A third executable logs phase boundaries, operands,
work counts and completed proofs in disposable compiler copies. Every
instrumentation anchor must match exactly once. Logging supplies no edges,
service facts, frame assumptions or return summaries.

For synthetic inputs only, [reverse](reverse.bash) changes the iteration
order of the final rechecks while retaining their original dependency
cutoffs. [Fresh comparison](fresh.py) checks both discovery orders, both
bases, both profiles, final frames, group membership and rejection costs.

```bash
for mode in ordinary instrumented; do
  for side in base head; do
    bash "$D/observers.bash" "$side" "$mode"
    (cd "$O/$side-$mode" && shasum -a 256 -c SHA256SUMS)
  done
  bash "$D/reverse.bash" "$mode"
done
python3.12 -B -Werror "$D/fresh.py"
(
  cd "$O"
  shasum -a 256 {base,head}-{ordinary,instrumented}/out/{binding,report,trace} \
    head-{ordinary,instrumented}/out/reverse
  cd "$T"
  shasum -a 256 {focus,san}/out/contract
) | shasum -a 256
```

A second run from empty scratch passed the public checks and reproduced
all 12 observers, both reverse-order controls and both focused contract
executables byte for byte. The last pipeline digests the 16 relative
SHA-256 records in order. Both runs gave
`53b777db71d320b3b3da3886451cae0a6d7a8016aa482d5b49d8d6beaa42a81e`.
This is a local build comparison. Different toolchains can change these
hashes. No further application access was used for that replay.

| Synthetic order | PE SHA-256 | #152 refusal | Final frame positions / visits per query |
| --- | --- | --- | ---: |
| First table then calls | `ff3cdf3e862b246112deb15724ee9efc9af7a29d24830de5728f94c7c503057d` | `0x10b4` | 111 / 231 |
| All tables then calls | `54b64cd56f13bae372d954785e6378dee8571fd084bc0ce203280742db897800` | `0x107b` | 113 / 234 |

Each candidate publishes all 13. The state refusal records 256 states
and 256 edges, the predecessor refusal 134 states and 256 edges.
This completes the replay that needs no private input.

## Private Release observation

**Requires explicit clearance for this checkpoint and exclusive Mac use.**
The recorded run used a local advisory lock, checked the idle #156
worktree and sampled process names and #156 scratch throughout the
observation windows. No competing Forge workload was seen. Keep the slot
reserved throughout and stop on contention. Do not run on a shared input,
a different build, or a hosted runner.

Set `Q` to the cleared absolute parent of `Release-1/bin/qrencode.exe`
and `RECEIPT` to its existing private identity JSON. The receipt must have
`entry` and `base` as integers and `identity` with `device`, `inode`,
`bytes`, `mtime` in ns and `sha256`. The image must match SHA-256
`3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca`
and 483,138 bytes.

[Observe](observe.py) opens only the selected Release input through the
[existing reader](../a2-crt4/private_input.py). It checks ancestors,
reservation markers, the single-link regular file, no-follow open,
descriptor identity and the entire hash before and after each child. It
compares the PE entry, preferred base, import slot and all ordered words
with independent records. The host observer receives the path as data.
The 30 s limit applies separately to each invocation. The expected
application refusals have observer exit 1 and one lifting diagnostic.
A crash, extra diagnostic, timeout, unexpected success or identity change
invalidates the comparison.

```bash
test -n "$Q"
test -f "$RECEIPT"
git show 828095c8554852159a90d307a2edf708375686f3:"$A/a2-rec2c/tables.csv" > "$O/tables.csv"
echo "611339108a231bb40a9a456b377afa386a7025df395130991314744923770678  $O/tables.csv" | shasum -a 256 -c -
for mode in ordinary instrumented; do
  for side in base head; do
    (cd "$O/$side-$mode" && shasum -a 256 -c SHA256SUMS)
    for base in 0x140000000 0x143210000; do
      for tool in binding report trace; do
        python3.12 -B -Werror "$D/observe.py" "$side" "$mode" "$tool" "$base"
      done
    done
  done
done
```

## Offline receipt comparison

With the private captures already in `O`, [compare](compare.py) needs no
application access. It verifies the compiler commits and trees, one file
identity, all 24 receipts, [attempt boundaries](events.py), stream equality,
the 15 corrupted-log controls and the [offline ledger](../a2-rec4-guard/audit.txt).
For each configuration the trace with event lines removed must equal the
group report, whose binding prefix must equal the original stdout.
Stderr must agree across tools. The entire stream tuple must agree across
bases and profiles within each revision. The ordered VA hashes are
computed separately at each selected base.

```bash
for flag in '' -O; do
  python3.12 -B $flag -Werror "$D/compare.py" > "$O/reproduced.txt"
  cmp "$O/reproduced.txt" "$D/ledger.txt"
done
shasum -a 256 "$O/reproduced.txt"
```

Expected SHA-256 is
`f978646d932905477a695767f852dd91daff03f0699d2d5cff414cd8d1aa9b76`.
Keep all original captures, file metadata, probe binaries and paths local.
The public [timings](times.tsv) cover the retained observations only.
Each row uses one Python parent, one child, monotonic elapsed time
including child launch and Darwin `RUSAGE_CHILDREN` peak RSS in bytes.
These measurements describe this host and include startup variation.
They exclude input checks, earlier development attempts and rebuilds.

| Six observations per row | Build s / peak RSS bytes | Total observer s | Max observer s | Peak observer RSS bytes |
| --- | ---: | ---: | ---: | ---: |
| #152 ordinary | 22.349 / 403,914,752 | 0.756825 | 0.318361 | 7,880,704 |
| #152 instrumented | 26.047 / 653,213,696 | 1.247533 | 0.437121 | 36,356,096 |
| Candidate ordinary | 23.272 / 411,369,472 | 1.025683 | 0.439512 | 10,928,128 |
| Candidate instrumented | 27.005 / 686,637,056 | 2.311900 | 0.628830 | 49,790,976 |

All 24 completed in 5.341941 s of observer time. No sanitizer reported
a fault. The result preserves the execution and qualification holds,
all quarantines, the #129 and #133 freezes, postponed TOOL and Darwin
work, suspended #112 and failed, incomplete, **UNCONFIRMED** #132.
