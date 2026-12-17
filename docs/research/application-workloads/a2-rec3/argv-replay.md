# Replaying the Debug argv proof

[Findings](argv.md) · [Rejection controls](argv_controls.py) · [Prior ledger](getopt-writes.tsv)

This is an offline study for [draft #148](https://github.com/RecastIR/forge/pull/148)
at `a053274de39f611cf8bc3f9a381235e86b183f1d`, tree
`5864ccd5689395e001f47252854057ab335ddbcc`. Its compiler, runtime and
tests match `18918bf8`. No application binary or private trace is needed
for the two replays below.

## Inventory and arithmetic

Use Bash from the repository root. The observed tools were Python
3.12.16 and Z3 5.5.0 on arm64 macOS 26.7.3. Z3 is used only by this
research script through the installed CLI. Nothing adds a build dependency.

```bash
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
DOC=docs/research/application-workloads/a2-rec3
z3 -version
python3.12 -B -Werror "$DOC/getopt_footprint.py" | cmp - "$DOC/getopt-writes.tsv"
for task in argv_proof.py argv_controls.py; do
  for pass in 1 2; do
    python3.12 -B -c 'import subprocess,sys
subprocess.run([sys.executable, "-B", "-Werror", sys.argv[1]], timeout=30, check=True)' "$DOC/$task"
  done
done
```

[The checker](argv_proof.py) reuses the [pinned reader](getopt_footprint.py)
and its SHA-256 check on the A2.1 [receipts](../a2-1/evidence/SHA256SUMS).
The rebuilt 134-site ledger compared equal. Two timed solver runs gave the
following output in 5.94 and 6.00 seconds. The control runs took
1.98 and 2.58 seconds. Each solver process has a 256 MiB setting,
a 20-second solver limit and a 25-second subprocess timeout. A failed,
missing, extra or unknown result fails the replay.

```text
Z3 136 checks, 75 sat, 61 unsat
scan 28 paths, 3 contradictions, conditional call paths daf0 2/2, ddb5 1/1, de32 2/3
```

| [Bit-vector checks](argv.smt2) | Implications | Inconsistent routes | Counterexample witnesses |
| --- | ---: | ---: | ---: |
| Layout, lifetime and reloads | 11 | 0 | 9 |
| Projected scan paths | 25 | 3 | 5 |
| Reset, re-entry and parser arithmetic | 9 | 0 | 3 |
| Rotation arithmetic and slot containment | 8 | 0 | 0 |
| Ordinary words followed by the marker | 5 | 0 | 0 |
| **Total** | **58** | **3** | **17** |

Every implication requires satisfiable premises and an unsatisfiable
negated conclusion under those premises. The three contradictions
concern `--`. An absent start cannot have a present end. A present
start with a newly marked or retained end cannot take the no-end exit.
The witnesses separately include a negative non-sentinel, stale state,
an out-of-range end, lost rollback, changed count, same-address reuse,
wrapped arithmetic and one-byte intersections. In particular starts
`C−7` and `C+7` for an eight-byte store each touch one byte of the
cell at C. These adversarial addresses need not be allocator outputs.

Five test groups exercise 17 further changes to disposable inputs.
They cover each caller's register or increment, the `db05` rewind,
a lost spill or R9 source, an alternate predecessor, a main-frame
collision, a missing state store, changed scale or receipt, both
cluster inequalities and four malformed solver responses. All were
refused. A range-only version had accepted replacing EAX with EBX
at `db05` because the resulting gap was still ordered. The final
checker also requires the exact post-call state.

## What is mechanized

* Following the decoded branches and both ordered switch tables back
  from `42a3` gives 279 instructions and 315 predecessor edges, with
  31 arrivals at `4283`. For this inventory allow CALL fallthrough
  except `exit`. The 28 fixed dword stores fit `[1c010,1c024)` or
  `[24040,2406c)`. The [11 frame stores](frame-stores.md) include only
  the two initial writes to the saved arguments. The nine others end
  at or below S under the checked frame conditions. The calls themselves
  remain obligations.
* Check the 344- and 214-instruction internal and long-parser graphs
  and all 40 direct stores to the two endpoints, index, reset flag and
  `place`. From `da8a` the projection follows both outcomes of string
  and mode tests and interprets the index moves, comparisons, branches,
  spill, reload and arithmetic. Each path must reach `db14`, `db26`,
  `dc90` or `dd7b` within 64 steps without a cycle. The 103 interior
  positions include 70 on prefixes to a permutation call. The only
  outside edge into those 70 is `da80 → da8a`.
* The projection drops volatile values across calls and assumes the
  relevant nonvolatiles, spill locations and other protected state
  survive a successful return, subject to the modeled slot writes.
  Two paths to `daf0` cover a plain word and the single-dash test
  through `dc6c`. Satisfiable index predicates do not certify a string
  service, a successful call or input feasibility.
* The other cuts are hand-derived from the [listed instructions](argv.md).
  The solver checks the transfer formulas for all signed dwords in
  the stated domain and unsigned 64-bit address layouts. It checks
  disjoint writes against both reloads and the sentinel. A partial
  overlap may yield an arbitrary value. Allocation identity and
  private ownership come from the allocator contract. No SMT formula
  discovers a free, proves a callee's footprint or authenticates a
  pointer by reading its bits.
* The signed-division argument uses the positive-divisor remainder
  rule. The solver covers **every** `g` in `[1,c−b]` and both CMOVL
  arms, including intermediate widths. Apply the generic interior-slot
  result to the selected index and the anchor. No bit-vector division,
  guest execution or unbounded trace enumeration is needed. The
  [earlier finite cycle checks](getopt-replay.md#controls-and-limits)
  separately checked 43,680 triples.
* For an independent integer check of the [marker case](argv.md#the-whole-interior-can-be-written),
  take each n from 3 through 256 and also 16,373, 16,374 and 32,767.
  Join the fixture program, n−2 copies of `x` and the marker with
  spaces. Check the length against `2n+20` and the command cutoff.
  Start at `b=n−1`, require `gcd(b−1,n−b)=1` and apply the recurrence
  for n−1 steps. The destinations in each case were exactly 1 through
  b in order, 98,150 visits across 257 counts. Counts above the cutoff
  only test arithmetic.

## Managed host fixture

Use an existing LLVM 23.1.5 `LLVM_CONFIG`, Apple Clang 21.0.0 and
CMake 4.5.1. Continue in the same shell. Use only one ordinary slot.
Build only the runtime archive. The [fixture](argv_allocation.cpp)
uses a synthetic mapped layout and a native test callback with
checked guest-memory APIs. It loads no guest code.

```bash
L=$("$LLVM_CONFIG" --bindir)
test "$("$LLVM_CONFIG" --version)" = 23.1.5
CXX=$(xcrun -f clang++)
export SDKROOT=$(xcrun --sdk macosx --show-sdk-path)
export MACOSX_DEPLOYMENT_TARGET=$(sw_vers -productVersion | cut -d. -f1-2)
export CMAKE_BUILD_PARALLEL_LEVEL=1 OMP_NUM_THREADS=1
mkdir -p build/tmp
D=$(mktemp -d "$PWD/build/tmp/argv-XXXXXXXX")
export TMPDIR="$D"
ulimit -c 0
src="$DOC/argv_allocation.cpp"
for kind in plain sanitized; do
  flags=OFF
  options=(-O1 -g)
  if [[ $kind == sanitized ]]; then
    flags=ON
    options+=(-fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all)
  fi
  cmake -S . -B "$D/$kind" -G "Unix Makefiles" -DFORGE_RUNTIME_ONLY=ON \
    -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
    -DFORGE_ENABLE_SANITIZERS="$flags" -DFORGE_RUNTIME_IR_TOOLS_DIR="$L"
  cmake --build "$D/$kind" --parallel 1 --target forge_runtime
  "$CXX" -std=c++20 -arch arm64 -Wall -Wextra -Wpedantic -Wconversion -Wshadow -Werror \
    -Iruntime/src -Iruntime/include -Itests/unit "$src" "$D/$kind/libforge_runtime.a" \
    "${options[@]}" -o "$D/host-$kind"
  for pass in 1 2; do
    ASAN_OPTIONS=halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 \
      python3.12 -B -c 'import subprocess,sys
subprocess.run([sys.argv[1]], timeout=30, check=True)' "$D/host-$kind" \
      > "$D/$kind-$pass.out" 2> "$D/$kind-$pass.err"
    test ! -s "$D/$kind-$pass.err"
    cmp "$D/plain-1.out" "$D/$kind-$pass.out"
  done
done
cat "$D/plain-1.out"
```

All four runs produced `CRT arguments and margins passed, 9 vectors,
10 rotations, 2 resets, 9 stale IDs refused`. The seven short witnesses
include the four in the [site table](argv.md#what-reaches-each-call),
the program alone, `x x x x --` and `item -M tail -M --`. The
last one rotates
`(1,2,3)` and then `(2,4,6)`, including two cycles. Two more use
`item -MM tail --`. After the first M, resetting to index 1 yields
`(1,2,3)` then `(2,4,5)`. Clearing the pair while keeping index 2
yields only `(3,4,5)`. The host driver recognizes just ordinary
words, M clusters and the marker, with a 32-step cap per example.

The second clean pair of runtime archives reproduced the four streams.
Across the two builds, eight stdout files had SHA-256
`1e103a22cb8c4f5d7ba15cebc977880895f08eccdf5c582d6448eb1fd9b3d05f`.
All eight stderr files were empty.

The process owns the mapped memory and heap. The fixture retains
only copied allocation IDs across allocator calls and checks new
lookups under the instance lock. Every rotation checks the saved
pair, both vector contents, slot zero, terminators and the image
canary against an independent `std::rotate` result. The fixture
also rejects replacement before publication reaches main, a changed
spill or count, a damaged terminator, free and same-address reuse.
An oversized request returns OK with a null address. The process
owner releases remaining blocks and mappings before its descriptor
leaves scope. Host ASan/UBSan covered the driver, reused CRT argument
and margin tests and exercised runtime paths. No guest or solver
instrumentation is implied.

## File and recovery cross-checks

Repeat the [read-only input checks](getopt-replay.md#private-corroboration)
only if that same Debug input is available. No private image, capture
or diagnostic is published. In addition to the earlier 1,307 rows,
compare the whitespace-normalized LLVM disassembly to the inventory in
`[1130,1179)`, `[14f0,1521)`, `[c470,c4ff)`, `[1b190,1b195)` and
`[1af90,1b0d6)`. Excluding repeats, 196 additional rows matched.
Check the image size `8a000` and the initial `.data` fields at
`1c0d0/d4/d8/e0/ec`. `27f38` and `27de0` start in zero-filled `.bss`.

Subtract the preferred base from each of the following pointer values.
Each field had one exact DIR64 and no other overlapping fixup.

| Fields | Corresponding targets |
| --- | --- |
| `1c030, 1c0e0` | `1d3c0, 20848` |
| `212e0, 212f0, 21300, 21310` | `2a000, 2a010, 2a018, 2a028` |
| `2a008, 2a020` | `1130, 1010` |
| `21370, 21330, 21210` | `27e10, 27e00, 29348` |
| `21190, 1b1a8` | `1b1a0, 1b190` |
| `211d0, 204e0` | `204e0, c540` |

The writable `.CRT` lists at `2a000` and `2a018` feed `142a` and
`1494` respectively.
`__main` reads `27de0` at `c4e0`, then either returns or sets it and
jumps to `c470`. Its [reverse table](../../../program-architecture.md#bounded-indirect-calls-through-pointer-tables)
in `.text` has the all-ones header, one pointer and a zero terminator.
The retained Debug trace includes `c4a0 → 1b190 → 1510 → 14f0`
and the `c4b8` tail to `14f0`. On a complete traversal the two transfers
reach `_onexit` at `14f4` with `1520` and `c430` respectively. The [managed adapter](../../../../runtime/src/compat/crt/termination.cpp)
appends a registration or reports failure without running the handler
there. A collected target and a returning import do not grant a
preservation summary. The same trace records `malloc` at `1322/1350`,
`strlen` at `1344` and `memcpy` at `1368` with returning bindings and
no image-preservation declaration.

## Quality and holds

```bash
"$L/clang-format" --dry-run --Werror "$src"
"$L/clang-tidy" "$src" -- -std=c++20 -arch arm64 -isysroot "$SDKROOT" \
  -Iruntime/src -Iruntime/include -Itests/unit
python3.12 -B -m tabnanny "$DOC"
PYTHONPATH=cmake python3.12 -B -c 'import lint_scope as l
u=l.first_party_units()
print(len(l.ownership(u)),len(u))'
FORGE_STYLE_BASE=a053274de39f611cf8bc3f9a381235e86b183f1d \
  make format-check LLVM_CONFIG="$LLVM_CONFIG"
git diff --check a053274de39f611cf8bc3f9a381235e86b183f1d
```

Formatting, ownership (161/161), targeted lint, link and whitespace
checks passed. Clang-tidy retained an advisory for intentionally
including [runtime_process.cpp](../../../../tests/unit/runtime_process.cpp)
to reuse its private owner, checked accessors and two tests in this
standalone translation unit. Existing runtime-header advisories remain.
No warning policy changed. Author self-review only.

The [recovery rules](../../../program-architecture.md#writable-local-pointer-cells)
stay intact, including IAT priority, the checked live qword and full
guard before any frame mutation, origin and predecessor revalidation,
256 positions, 256 edges, eight invalidations and the separate
1,024/4,096 frame bounds. Offline work consumes no recovery budget.
CPU-D9 has no new or expanded form. All 24 selections and claims stay
unchanged. No provisioning, full build, broad lint, heavy allocation,
guest execution, native product, hosted validation or qualification.
The #129 and #133 freezes, failed #132, other execution holds,
quarantines and redistribution restrictions remain in force.
