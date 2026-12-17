# Verification and replay

[Result](README.md) · [Parser stores](stores.md) · [PE pins](../../../../tests/differential/workloads/qrencode/images.json)

One ordinary Apple M2 Max slot on macOS 26.7.3 (25G342), Xcode 27.3
(27C47), SDK 27.3, Apple Clang 21.0.0, Forge LLVM/LLD 23.1.5, CMake
4.5.1, Python 3.12.16 and Z3 5.5.0. The installed solver is for offline
research only. Use existing tools, serial builds, one LLD thread and
one ThinLTO job. Limit each observer to 30 seconds. Keep the scratch
tree and all raw outputs private. No hosted run or product build is
part of this replay.

| Revision | Commit | Tree |
| --- | --- | --- |
| #146 | `fab92031d5f4a6d3765a818e89fe86d8411b059b` | `5e9df846534a93c2418b14cf4cc6da8c85668f2a` |
| #148 | `7338bcf6262fe4d4a931df82251063538fbad463` | `5c43a3306195285a35ba94ad29985f2db4e8bd5d` |
| Tests and service | `5cce8b13db9c9d35b8ca42a06b1cae1618a8900c` | `08eb5652a12bc1b6cf0f7c82c065c16555202f2a` |

### Public evidence

Run in Bash at the repository root. These checks need no PE. The
`-O` repeat checks that Python assertion removal leaves the result intact.

```bash
set -euo pipefail
umask 077
ulimit -c 0
unset PYTHONOPTIMIZE
export A=docs/research/application-workloads W=tests/differential/workloads/qrencode
export D="$A/a2-crt4"
(cd "$A/a2-1/evidence" && shasum -a 256 -c SHA256SUMS)
for opt in '' -O; do
  python3.12 -B $opt -Werror "$A/a2-rec3/getopt_footprint.py" | cmp - "$A/a2-rec3/getopt-writes.tsv"
  for file in "$A/a2-rec3/"{argv_proof,argv_controls}.py "$D/"{options,handoff,overlap}.py; do
    python3.12 -B -c 'import subprocess,sys
subprocess.run([sys.executable, "-B", "-Werror", *sys.argv[1:]], check=True, timeout=30)' $opt "$file"
  done
done
```

* Both modes reproduced the 8,170-byte [ledger](../a2-rec3/getopt-writes.tsv)
  (`13895e138b8cf8d1104fae3ad6170710f443d3b449b3ddd4cc53d79dfa405ec3`),
  136 earlier solver checks (75 SAT, 61 UNSAT) and five control groups.
* [Option checks](options.py) covered 308 spellings in two modes,
  46 exact outcomes, 228 prefixes, 15 ambiguities and 327 misses.
  All 4,928 combinations of selection, pointer presence, following slot
  and attached argument agreed. Seven malformed relocation sets failed.
* [Handoff checks](handoff.py) rejected 17 operand edits and three extra
  predecessors. The structural graph still admits a path with a lost index
  guard. See the [selection argument](stores.md#selection-and-d85e).
* [Overlap checks](overlap.py) used 108 solver answers (64 SAT, 44 UNSAT)
  in 15.08 and 15.33 seconds. Each implication requires feasible premises
  and no counterexample. Three inconsistent scan paths are separate from
  the 41 implications and 23 satisfiable controls. The reused
  [solver driver](../a2-rec3/argv_proof.py) limits Z3 to 20 seconds and
  256 MiB, with a 25-second subprocess timeout. The byte tests are
  independent of the interval predicates.

## Local checks

Use a clean checkout with the measured compiler, runtime and tests,
the absolute existing `LLVM_CONFIG` path, and cleared private `build/tmp`
outside all other reservations, active markers and quarantines. Stop on
failure. Do not provision. These commands produce host tests and static
fixtures. No PE, lifted code or application is launched.

```bash
export R="$PWD" LLVM_CONFIG
export B=7338bcf6262fe4d4a931df82251063538fbad463
export H=5cce8b13db9c9d35b8ca42a06b1cae1618a8900c
export FORGE_STYLE_BASE="$B" OMP_NUM_THREADS=1 CMAKE_BUILD_PARALLEL_LEVEL=1 FORGE_LINT_JOBS=1
test "$(git rev-parse "$H~2")" = "$B"
test "$(git rev-parse "$B^{tree}")" = 5c43a3306195285a35ba94ad29985f2db4e8bd5d
test "$(git rev-parse "$H^{tree}")" = 08eb5652a12bc1b6cf0f7c82c065c16555202f2a
git diff --exit-code "$H" -- AGENTS.md compiler runtime tests cmake "$A/a2-rec3"
test "$("$LLVM_CONFIG" --version)" = 23.1.5
L=$("$LLVM_CONFIG" --bindir)
SDKROOT=$(xcrun --sdk macosx --show-sdk-path)
CXX=$(xcrun -f clang++)
MACOSX_DEPLOYMENT_TARGET=$(sw_vers -productVersion | cut -d. -f1-2)
T=$(mktemp -d "$R/build/tmp/crt4-XXXXXXXX")
export L SDKROOT CXX MACOSX_DEPLOYMENT_TARGET T TMPDIR="$T"
export ASAN_OPTIONS=halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
for mode in normal sanitized; do
  kind=Release
  san=OFF
  if [[ "$mode" = sanitized ]]; then kind=Debug; san=ON; fi
  dest="$T/$mode"
  cmake -S . -B "$dest" -G "Unix Makefiles" -DFORGE_RUNTIME_ONLY=ON \
    -DCMAKE_BUILD_TYPE="$kind" -DBUILD_TESTING=ON -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
    -DFORGE_ENABLE_SANITIZERS="$san" -DFORGE_RUNTIME_IR_TOOLS_DIR="$L"
  cmake --build "$dest" --parallel 1 --target forge_runtime forge_startup \
    runtime_process_admission runtime_startup_contract runtime_c_smoke runtime_ir_smoke runtime_transfer_probe
  ctest --test-dir "$dest" -j1 --timeout 30 --no-tests=error --output-on-failure \
    -R '^(runtime_process_admission|runtime_startup_contract|runtime_c_smoke|runtime_ir_smoke)$'
done
python3.12 -B tests/integration/test_process_inventory.py Admission -v
```

All four selected CTests passed per configuration. The eight inventory
tests passed. The two host drivers below exercise the real unit functions
with matching instrumented objects. The transfer probe target supplies the
guest-memory object for the memory driver. The large aggregate suite and
commitment experiments were outside this slot.

```bash
cat > "$T/memory.cpp" <<'CPP'
#include "runtime_memory.cpp"
int main() {
    testMsvcrtBytes();
    testByteSearch();
    testStringLimitAndOverflow();
    testStringStackAndPermissions();
    testBoundedServiceBuffer();
    testSegments();
    testRangeBoundaries();
}
CPP
cat > "$T/process.cpp" <<'CPP'
#include "runtime_process.cpp"
int main() {
    checkRegistration();
    checkParameters();
    checkComparison();
    integers::checkImports();
    checkHeap();
    checkCrtArguments();
    checkManagedMargins();
    checkFunctionImports();
    checkCrtInputConsumers();
    checkIsolation();
    checkFaultCleanup();
}
CPP
for mode in normal sanitized; do
    flags=(-O1 -g)
    if [[ $mode == sanitized ]]; then flags+=(-fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all); fi
    dest="$T/$mode"
    for test in memory process; do
        set --
        if [[ $test == memory ]]; then set -- "$dest/tests/CMakeFiles/runtime_transfer_probe.dir/__/runtime/src/core/guest_memory.cpp.o"; fi
        "$CXX" -std=c++20 -arch arm64 -Wall -Wextra -Wpedantic -Wconversion -Wshadow -Werror "${flags[@]}" -Itests/unit -Iruntime/include "$T/$test.cpp" "$@" "$dest/libforge_runtime.a" -o "$dest/$test"
        ASAN_OPTIONS=halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 python3.12 -B -c 'import subprocess,sys,time; t=time.monotonic(); subprocess.run([sys.argv[1]],timeout=30,check=True); print(sys.argv[1].split("/")[-2:],round(time.monotonic()-t,3),"PASS")' "$dest/$test"
    done
done
```

Both drivers passed in both modes. The process case includes simultaneous
occurrences with equal VAs, rejection from the wrong invocation and after
return, a borrowed heap hit, two-way aliasing, release and two checked
faults before reuse. The [memory cases](../../../../tests/unit/runtime_memory.cpp)
cover the last VA, page crossing, permission and range faults, the final
permitted byte, exhaustion and unchanged output sentinels. `testSegments`
also checks that a four-byte write partially intersecting read-only storage
leaves the writable prefix unchanged.

### Compiler and ABI

Use the [A2.REC.3 focused host build](../a2-rec3/replay.md#check-recovery-and-unoptimized-ir)
with `frame_store` and the matching LLVM linker. The following takes just
the pinned build recipe. Keep `D` as the research path in the outer shell.

```bash
test "$(shasum -a 256 "$A/a2-rec3/replay.md" | cut -d' ' -f1)" = \
  d443ef28ff860958ef9c37d3f685552ceb1eb2429e8aa13e778bc3e53a3d0f28
sed -n '/^cat > "\$T\/focus.bash" /,/^BASH$/p' "$A/a2-rec3/replay.md" |
  sed '1d;$d;s/integer,local_call}/integer,local_call,frame_store}/;s/-fuse-ld=/--ld-path=/' > "$T/focus.bash"
for mode in focus san; do
  /usr/bin/time -l bash "$T/focus.bash" "$mode"
  "$L/opt" -passes=verify -disable-output "$T/$mode/native-abi.ll"
  python3.12 -B tests/integration/test_local_call.py "$T/$mode/out/contract" "$L/llvm-mc" "$L/lld-link" "$L/llvm-dlltool" -v
done
```

All 27 cases passed in each build. ASan and UBSan covered the host
analysis, recovery, lifting, IR generation, ABI and test units compiled by
this recipe. The prebuilt LLVM libraries and guest instructions were
outside instrumentation. The existing signedness warning at
`operands.cpp:179` remained. The two focused builds took 50.03 and 52.88
seconds. These are build times, separate from the observer limit.

The target C probes compared equal for all 24 layouts and all 55 prior
declarations. Only `forge_rt_msvcrt_strchr` was added. Of 376 contract
words only header digest words 2–5 changed. Every runtime and startup
member carried the matching record in both modes (35 and 3 members,
respectively). Read members by offset because two have the same name.

```bash
mkdir -p "$T/abi/base" "$T/abi/head"
git archive "$B" runtime/include runtime/src compiler/probes compiler/targets cmake/native_target.cmake cmake/native_target.h.in | tar -xf - -C "$T/abi/base"
for label in base head; do (
    export SRC="$R"; if [ "$label" = base ]; then export SRC="$T/abi/base"; fi
    dest="$T/abi/$label"
    cd "$SRC"
    sed -e 's/ENV{R}/ENV{SRC}/g' "$T/focus/profile.cmake" > "$dest/profile.cmake"
    cmake -P "$dest/profile.cmake"
    "$L/opt" -passes=verify -disable-output "$dest/native-abi.ll"
); done
python3.12 -B - <<'PY'
import os,re,struct,subprocess
from pathlib import Path
T,L=map(lambda s:Path(os.environ[s]),["T","L"])
def probe(file):
 text=file.read_text()
 funcs={x.split("@")[1].split("(")[0]:x for x in text.splitlines() if x.startswith("declare ") and "@forge_" in x}
 layouts=[x for x in text.splitlines() if x.startswith("@forge_native_layout_")]
 record,=re.findall(r"^@forge_probe_native_contract = constant \[376 x i64\] \[([^\]]+)\]",text,re.M)
 words=[int(v)%(1<<64) for v in re.findall(r'i64 (-?\d+)',record)]
 assert len(words)==376 and len(layouts)==24 and len(set(layouts))==24
 return funcs,layouts,words
a,b,c=probe(T/"abi/base/native-abi.ll")
d,e,f=probe(T/"abi/head/native-abi.ll")
assert (d,e,f)==probe(T/"focus/native-abi.ll")==probe(T/"san/native-abi.ll")
assert len(a)==55 and b==e and set(a.items()) < set(d.items()) and d.keys()-a.keys()=={"forge_rt_msvcrt_strchr"}
assert [i for i in range(376) if c[i]!=f[i]]==[2,3,4,5]
print("55 old declarations, 24 layouts, 376 words diff only 2-5",d["forge_rt_msvcrt_strchr"])
blob=struct.pack("<376Q",*f)
for build in ["normal","sanitized"]:
 for name in ["runtime","startup"]:
  p=T/build/("libforge_"+name+".a")
  def ar(*args):
   return subprocess.run([L/"llvm-ar",args[0],p,*args[1:]],capture_output=True,timeout=30,check=True).stdout
  names=ar("t").decode().splitlines()
  print(build,name,p.read_bytes().count(blob),"records",len(names),"members")
  members=[line.rsplit(" ",1) for line in ar("tO").decode().splitlines()]
  assert [m[0] for m in members]==names
  buf=p.read_bytes()
  offsets=[int(m[1],16) for m in members]+[len(buf)]
  for i,n in enumerate(names):
   data=buf[offsets[i]:offsets[i+1]]
   assert data[:4]==bytes.fromhex("cffaedfe"),(n,data[:4])
   assert data.count(blob)==(2 if n=="native_contract.cpp.o" else 1),(n,data.count(blob))
  syms=subprocess.run([L/"llvm-nm","--defined-only",p],capture_output=True,text=True,check=True,timeout=30).stdout
  assert syms.count(" T _forge_rt_msvcrt_strchr\n")==int(name=="runtime")
  assert syms.count(" S _forge_"+name+"_native_contract\n")==1
PY
```

### Windows fixture build and managed comparison

```bash
F=$(mktemp -d "$T/probes-XXXXXXXX")
python3.12 -B -Werror tests/integration/crt_search.py build "$F/plain" "$L" "$T/normal/libforge_runtime.a"
python3.12 -B -Werror tests/integration/crt_search.py build "$F/sanitized" "$L" "$T/sanitized/libforge_runtime.a" --sanitized
cmp "$F/plain/search.exe" "$F/sanitized/search.exe"
cmp "$F/plain/managed.bin" "$F/sanitized/managed.bin"
python3.12 -B -Werror tests/integration/crt_integers.py build "$F/integers" "$L" "$T/normal/libforge_runtime.a"
```

The [driver](../../../../tests/integration/crt_search.py) gives both
[observers](../../../../tests/fixtures/crt-search.c) just input bytes and
I32 values. It checks independent literal expectations. Two clean builds
per mode produced the same PE. The x64 target uses no SDK libraries or
builtins. The decoded load from slot `2380` into RAX immediately precedes
the call at `10b4`. Normal and instrumented host observers matched on 21
records and rejected 13 corrupt streams. The shared integer probe still
passed 144 cases and eight controls. Four additional in-memory changes
to the synthetic load/call pair were rejected on disposable PE copies.
An offline harness checked nine mismatches in metadata, stderr and records
with synthetic inputs. Its non-Windows capture gate refused before
creating a directory.

| Local output | SHA-256 |
| --- | --- |
| `search.exe` | `706039c3605dd772e77f40614cd256718a16ba4de340194de742bd4b06fc2501` |
| `managed.bin` | `d135a6ba74004ec4de9b1a6ea158887d7b674816b10c62cecf96e13ba2a0ba73` |

### Opt-in Windows comparison

**Deferred.** No Windows or translated capture was made. Only in a
separately approved native Windows x64 reference environment with a
64-bit Python, an isolated trusted directory and the locally verified
fixture, run the capture subcommand. Keep the driver, `crt_integers.py`
and `pe_layout.py` together. Use a new output directory. Verify the
system DLL identity and OS provenance independently. A receipt alone
does not authenticate the machine.

```powershell
py -3.12 -B crt_search.py capture .\search.exe 706039c3605dd772e77f40614cd256718a16ba4de340194de742bd4b06fc2501 .\capture
```

With authorized access to the complete capture and the matching private
host build, compare using the following command.

```bash
python3.12 -B tests/integration/crt_search.py compare "$F/plain" "$CAPTURE"
```

Require exit 0, empty stderr, the same PE digest, capture length and
hash, AMD64 identity, OS and system CRT metadata and the entire 1,680-byte
stream. Each 80-byte little-endian record has the case and character,
initial and final errno and LastError, offset, front guard, 32-byte window
and back guard. Only address identity is normalized to a window-relative
offset. Null is `UINT64_MAX` and a non-null out-of-window result is
`UINT64_MAX−1`, which must fail. No invalid or unterminated input is
submitted to a system CRT. High-byte narrowing and error-state
expectations remain provisional pending real measurements.

### Formatting and lint

```bash
make format-check LLVM_CONFIG="$LLVM_CONFIG"
"$L/clang-format" --dry-run --Werror tests/fixtures/crt-search.c compiler/probes/native_abi.c "$D/snapshot.inc"
PYTHONPATH=cmake python3.12 -B -c 'import lint_scope as l; u=l.first_party_units(); print(len(l.ownership(u)),len(u))'
DB=$(mktemp -d "$T/lint-XXXXXXXX")
export DB
"$L/clang-tidy" --verify-config "--config-file=$R/.clang-tidy"
INC=$("$LLVM_CONFIG" --includedir)
command=("$CXX" -std=c++20 -O0 -arch arm64 -fno-rtti -fexceptions -Wall -Wextra -Wpedantic -Wconversion -Wshadow -Icompiler/src -Iruntime/include -Iruntime/src -I"$T/focus/generated" -isystem "$INC" -fno-omit-frame-pointer -isysroot "$SDKROOT" -c tests/unit/local_call.cpp -o "$DB/contract.o")
"${command[@]}"
python3.12 -B - "${command[@]}" <<'PY'
import os,json,sys
from pathlib import Path
base=Path(os.environ['T'],'normal/compile_commands.json')
db=Path(os.environ['DB'])
entries=json.loads(base.read_bytes())
entries.append(dict(file='tests/unit/local_call.cpp',directory=str(Path.cwd()),arguments=sys.argv[1:]))
(db/'compile_commands.json').write_text(json.dumps(entries))
PY
export FORGE_LINT_EVIDENCE="$DB/check"
python3.12 -B cmake/lint.py "$INC" "$L/clang-tidy" -p "$DB" runtime/src/compat/crt/msvcrt.cpp tests/unit/runtime_memory.cpp tests/unit/runtime_process.cpp tests/unit/local_call.cpp >"$DB/driver.log" 2>&1 || { tail -35 "$DB/driver.log"; exit 1; }
head -1 "$DB/driver.log"
python3.12 -B - <<'PY'
import json,os
from pathlib import Path
a=json.loads(Path(os.environ['FORGE_LINT_EVIDENCE'],'analysis.json').read_bytes())
print(a['complete'],a['base'],a['workers'],{k:len(v) for k,v in a['phases'].items()})
PY
for f in tests/fixtures/crt-search.c compiler/probes/native_abi.c; do
  "$L/clang-tidy" --config-file="$R/.clang-tidy" "$f" -- -std=c11 -arch arm64 -isysroot "$SDKROOT" -I"$F/plain" -Iruntime/include -Iruntime/src -I"$T/focus/generated" > "$DB/$(basename "$f").log" 2>&1 || { tail -30 "$DB/$(basename "$f").log"; exit 1; }
done
git diff --check "$B"
```

Formatting, 161/161 ownership checks, the four explicit units in both
lint phases, separate C checks and whitespace checks passed. The new
swappable-parameters advisory is inherent to the C bridge's adjacent
64-bit thread token and guest address. The binding type and tests check
their use. The declaration retains the existing C symbol convention.
The driver invocation uses the original compiler argv. Apple Clang's
expanded `-MJ` record introduced private frontend switches rejected by
LLVM 23. No warning configuration was changed. Full `make lint`, the
full build, broad sanitization, hosted gates and qualification remain
outside the focused allocation.

## Private entry observations

Use only previously cleared read-only inputs outside managed or unsettled
test roots. Set `Q` to the approved absolute parent of `Debug-1` and
`Release-1`. [Input checks](private_input.py) reject indirect paths,
reservation markers, nonregular or multiply linked files and size or hash
drift. They check metadata and the [pinned SHA-256 values](../../../../tests/differential/workloads/qrencode/images.json)
before and after observation. Both inputs also matched prior private
device, inode, size and mtime receipts here. Marker checks alone confer
no clearance.

The [Debug byte check](table_image.py) matched 1,243 instruction texts,
all 99 DIR64 positions, section extents, permissions, literal bytes and
records at two bases. It rejected eleven changes in memory and one
overflowing base. The input file was never edited.

The [original recipe](../a2-rec3/replay.md#rebuild-both-pe-entry-observers)
pins the binding observer and supplemental report. Use both proof units
on both revisions. The only extra measurement uses a disposable copy
including [snapshot.inc](snapshot.inc) immediately before the local
proof and after the first return discovery on the notifying pass. Fresh
`FrameStores` queries borrow the same graph lookup. They supply no result
to discovery. [The comparison](entry.py) checks two runs each of the
unmodified binding observer, partial report and snapshot report. After
removing only the added log lines it requires identical ordinary streams.
The working tree's compiler sources stay untouched.

```bash
export Q
test -n "$Q"
python3.12 -B -Werror "$D/table_image.py"
for variant in ordinary instrumented; do (
  T=$(mktemp -d "$T/entry-$variant-XXXXXXXX")
  export T TMPDIR="$T"
  echo "$T"
  if [[ "$variant" = instrumented ]]; then
    export DRIVER="$CXX"
    cat > "$T/clangxx" <<'BASH'
#!/bin/bash
exec "$DRIVER" -fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all "$@"
BASH
    chmod 700 "$T/clangxx"
    export CXX="$T/clangxx"
  fi
python3.12 -B - <<'PY'
from pathlib import Path
import re, os
from hashlib import sha256
replay = Path(os.environ["A"],"a2-rec3/replay.md").read_text()
if sha256(replay.encode()).hexdigest() != "d443ef28ff860958ef9c37d3f685552ceb1eb2429e8aa13e778bc3e53a3d0f28":
    raise ValueError("unexpected recipe")
region = replay.split("## Rebuild both PE-entry observers\n")[1].split("## Repeat the private observations\n")[0]
blocks = re.findall(r'\x60{3}bash\n(.*?)\n\x60{3}', region, re.S)
assert len(blocks)==2
s = "\n".join(blocks).replace('if [[ "$label" = head ]]; then core+=(lift/local_call); fi','core+=(lift/local_call lift/frame_store)').replace('-fuse-ld=', '--ld-path=')
assert "core+=(lift/local_call lift/frame_store)" in s
t=Path(os.environ["T"])
(t/"observe.bash").write_text("set -euo pipefail\n"+s+"\n")
PY
/usr/bin/time -l bash "$T/observe.bash"
export SNAPSHOT="$R/$D/snapshot.inc"
cd "$T"
python3.12 -B - <<'PY'
from pathlib import Path
from hashlib import sha256
import os
for label in ("base", "head"):
    p = Path(label)
    text = (p/"src/compiler/src/lift/recovery.cpp").read_text()
    assert sha256(text.encode()).hexdigest() == "b9be425401fe047e7d8dc6f66337104789b01ab2c8d9332bd4e60999f5ef704c"
    before = "            proveLocalCall(candidate, call,"
    after = "            recheckLocalCalls();"
    assert text.count(before) == text.count(after) == 1
    graph = text[text.index("            const auto graph =", text.index("void GroupDiscovery::proveCell(")):text.index(before)]
    def trace(when, phase, lookup=""):
        return (f'            if (onImportBinding && {when}) {{\n' + lookup +
                f'                const auto phase = "{phase}";\n#include "snapshot.inc"\n            }}\n')
    text = text.replace(before, trace("call.rva == 0x3c88", "attempt") + before)
    text = text.replace(after, trace("true", "staged", graph) + after)
    (p/"trace.cpp").write_text('#include "lift/frame_store.h"\n#include "llvm/Support/raw_ostream.h"\n'+text)
    (p/"snapshot.inc").write_bytes(Path(os.environ["SNAPSHOT"]).read_bytes())
PY
sed -n '/^core=(/,/^for label in base head; do (/p' observe.bash | sed '$d' >link-trace.bash
cat >>link-trace.bash <<'BASH'
for label in base head; do (
  cd "$label"
  export TMPDIR="$PWD/tmp"
  objs=()
  for unit in "${core[@]}" lift/local_call lift/frame_store; do
    if [[ "$unit" != lift/recovery ]]; then objs+=("obj/${unit##*/}.o"); fi
  done
  "$CXX" "${flags[@]}" -c trace.cpp -o obj/trace.o
  "$CXX" -arch arm64 --ld-path="$L/ld64.lld" \
    -Wl,--threads=1,--thinlto-jobs=1,--lto-O0,--lto-CGO0,-dead_strip,-cache_path_lto,"$PWD/tmp/lto" \
    obj/report.o obj/trace.o "${objs[@]}" -L"$SDKROOT/usr/lib" -lc++ -lc++abi \
    $("$LLVM_CONFIG" --link-static --ldflags --libs debuginfodwarf object \
      x86disassembler x86desc x86info --system-libs) -o out/trace
  shasum -a 256 out/trace trace.cpp snapshot.inc
); done
BASH
bash -euo pipefail link-trace.bash
cd "$R"
python3.12 -B -Werror "$D/entry.py"
); done
```

For the original build, every archived path matched its Git blob (87 per
revision). Dependency files identified 45 first-party inputs per side.
All 48 stdout and stderr files matched byte for byte between ordinary
and instrumented observers. Rebuilding both sets in fresh scratch
reproduced every file. In separate copies of each image's logs, changing
the unknown-effect flag, changing the adapter name, adding a guest edge
or changing the refused opcode triggered all eight expected rejections.
The SHA-256 pairs below are identical at baseline and candidate. They
cover the binding rows and the suffix from `group ` through the final LF.

| Input | Callbacks | Partial group |
| --- | --- | --- |
| Debug | `3e877c7a7b7c7153200c209e4f6987b06b8404f3dc95723482017fd2d51de445` | `68c9e31e533619424b8375ed749863bf2869801f649b27fad32914b622dee1e3` |
| Release | `0d3ed257a4a90385e57e11338b733fbb930e6c323c40ed2dfd07a1c9f2e162f5` | `1cc3fc86700ab0981674df1e626d86b713154eed09573de08825283070c40768` |

| Six invocations per cell | Ordinary wall (s) | Instrumented wall (s) |
| --- | ---: | ---: |
| #148 Debug | 1.099 | 3.271 |
| Candidate Debug | 0.972 | 3.152 |
| #148 Release | 0.312 | 0.689 |
| Candidate Release | 0.312 | 0.687 |

In the original measurement the longest observer took 0.764 s rounded
up. Child CPU time including
LLVM inspection was 2.548 and 5.801 s, peak child RSS 12,632,064 and
51,511,296 bytes. The two pairs of original binding and report builds
took 46.93 and 50.86 s, peak RSS 401,506,304 and 650,526,720 bytes.
These costs exclude the extra snapshot builds, development iterations,
runtime tests and lint. No performance or qualification claim follows.
