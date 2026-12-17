# Replaying the A2.REC.3 checks

Use the [A2.REC.3a replay](atoi-replay.md) for the `atoi` comparison.
The original instructions below apply to the tree at `a9bb72f8`.

[Results and interpretation](README.md) · [PE identity manifest](../../../../tests/differential/workloads/qrencode/images.json)

Run the Bash blocks in order from the Forge root in one shell. Use a clean
checkout with the measured sources and an ordinary, private `build/tmp` free
of other owners, active markers and quarantines. Set `LLVM_CONFIG` to the
absolute existing LLVM 23.1.5 executable. Only the private observations
require `Q`, the approved absolute parent of `Debug-1` and `Release-1`.
Keep the inputs read-only, the results private and the slot serial. Stop
on any failed check. The commands build host analysis tools and disposable
synthetic PE files. They never launch a PE or emit a native guest product.

## Original measurement and limits

The host used one ordinary Apple M2 Max slot with macOS 26.7.3 (25G342), Xcode 27.3
(27C47), SDK 27.3, Apple Clang 21.0.0 (clang-2100.5.3.3), LLVM and LLD
23.1.5, Python 3.12.16 and CMake 4.5.1. Static LLVM archives used the
matching LLD with one link thread and one ThinLTO job. Source compilation,
linking, tests and observers were serial. Timing includes process launch.
These numbers describe cost on this host only.

| PE | Bytes | SHA-256 |
| --- | ---: | --- |
| Debug | 578,027 | `5fba75f735ad237dea9bfe3f68b1fb71a32420fc852203d53d65e6bf8b77a4d5` |
| Release | 483,138 | `3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca` |

| Four runs per row | Wall (s) | CPU (s) | Max child RSS (bytes) |
| --- | ---: | ---: | ---: |
| Baseline Debug | 1.021 | 0.432 | 12,238,848 |
| Baseline Release | 0.174 | 0.167 | 7,798,784 |
| Candidate Debug | 0.970 | 0.467 | 12,386,304 |
| Candidate Release | 0.153 | 0.149 | 7,847,936 |

All 16 original observations took 2.318 s wall and 1.215 s CPU in total.
The longest took 0.463 s rounded up. None timed out. Each ran in its own
directory with a fresh Python parent measuring `time.monotonic()` and
`resource.getrusage(RUSAGE_CHILDREN)`. Separate clean observer builds took
20.62 and 18.80 s wall with peak RSS of 386,826,240 and 397,082,624 bytes
(`/usr/bin/time -l`). This excludes development iterations, test builds,
source verification, lint and the documentation replay.

A clean second run of these instructions rebuilt all four observers and
the standalone synthetic input byte for byte. All 32 stdout and stderr
captures from that replay matched the original observations. All 12
published SHA-256 entries were checked again.

| Observer build | Local binary SHA-256 |
| --- | --- |
| Baseline original | `852567db5a1b227a40eed32c0ac58cdf2c3068d22bf7485472c46f8b52db4873` |
| Baseline supplemented | `d5dfcf71c3ec539e8dd345c9886527e4e0ca7ee3ce7edfe449981ea3b002dfeb` |
| Candidate original | `b12ab672077fe42f0350aea8f9b08489ec34320e87ab824e3c16c1f69dc5ed01` |
| Candidate supplemented | `4dcf0dec6d5072cdee643204e70922cd8888e3a407aa463260d4aa5ea0bebab4` |

Local link inputs can change binary hashes. Compare the original stdout
and the supplementary suffix beginning with `group ` including its final LF.
Both revisions produced these SHA-256 pairs.

| Image | Original | Partial group |
| --- | --- | --- |
| Debug | `3e877c7a7b7c7153200c209e4f6987b06b8404f3dc95723482017fd2d51de445` | `968a544e9f638ff0adbc5d81c8133889cbca7de7d74c0e63f490352ff13002ef` |
| Release | `0d3ed257a4a90385e57e11338b733fbb930e6c323c40ed2dfd07a1c9f2e162f5` | `1cc3fc86700ab0981674df1e626d86b713154eed09573de08825283070c40768` |

## Set up a fresh scratch directory

```bash
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
export R="$PWD" Q LLVM_CONFIG
test "$("$LLVM_CONFIG" --version)" = 23.1.5
L=$("$LLVM_CONFIG" --bindir)
SDKROOT=$(xcrun --sdk macosx --show-sdk-path)
CXX=$(xcrun -f clang++)
MACOSX_DEPLOYMENT_TARGET=$(sw_vers -productVersion | cut -d. -f1-2)
export L SDKROOT CXX MACOSX_DEPLOYMENT_TARGET
export OMP_NUM_THREADS=1 CMAKE_BUILD_PARALLEL_LEVEL=1 FORGE_LINT_JOBS=1
export A=docs/research/application-workloads W=tests/differential/workloads/qrencode
B=fab92031d5f4a6d3765a818e89fe86d8411b059b
H=0d69ff1e711ddd318d2c518af95763c6efb8a055
export FORGE_STYLE_BASE="$B"
test "$(git rev-parse "$H^")" = "$B"
test "$(git rev-parse "$B^{tree}")" = 5e9df846534a93c2418b14cf4cc6da8c85668f2a
test "$(git rev-parse "$H^{tree}")" = d07e552d68d9a2d23478eb821a63cddb82a63b67
git diff --exit-code "$H" -- AGENTS.md compiler cmake runtime tests tools/native_oracles.py
T=$(mktemp -d "$R/build/tmp/rec-XXXXXXXX")
export T TMPDIR="$T"
printf 'Private scratch %s\n' "$T"
```

## Check recovery and unoptimized IR

The target profile uses the repository CMake module and ABI probe in
IR-only mode. The test links a compiler subset without the CLI, runtime,
output pipeline or full Forge build. Its driver assembles each synthetic
case separately with a 30 s subprocess limit. To run only the refusal
reproducer, append `LocalCall.test_unknown_import_before_disjoint_store`
to the ordinary Python test command.

```bash
cat > "$T/focus.bash" <<'BASH'
set -euo pipefail
cd "$R"
mode=$1
D="$T/$mode"
mkdir -p "$D"/{obj,tmp/lto,out}
export TMPDIR="$D/tmp"
cat > "$D/profile.cmake" <<'CMAKE'
set(PROJECT_SOURCE_DIR "$ENV{R}")
set(PROJECT_BINARY_DIR "${CMAKE_CURRENT_LIST_DIR}")
include("${PROJECT_SOURCE_DIR}/cmake/native_target.cmake")
execute_process(COMMAND "$ENV{L}/clang" "--target=${FORGE_NATIVE_TARGET_TRIPLE}"
  "-mcpu=${FORGE_NATIVE_TARGET_CPU}" -std=c11 -ffreestanding -fno-lto -S -emit-llvm -O0
  -Wall -Wextra -Wpedantic -Wconversion -Wshadow -I runtime/include -I runtime/src
  -I "${FORGE_NATIVE_GENERATED_INCLUDE}" compiler/probes/native_abi.c
  -o "${PROJECT_BINARY_DIR}/native-abi.ll"
  COMMAND_ERROR_IS_FATAL ANY)
file(READ "${PROJECT_BINARY_DIR}/native-abi.ll" FORGE_NATIVE_ABI_IR)
configure_file(compiler/probes/native_abi_ir.h.in
  "${FORGE_NATIVE_GENERATED_INCLUDE}/forge/native_abi_ir.h" @ONLY)
CMAKE
cmake -P "$D/profile.cmake"
core=(diagnostic pe/input pe/pe analysis/analysis
      lift/{branch_proof,call_inputs,cfg,jump_table,guarded_call,initializer_table}
      lift/{bounded_table,recovery,leaf_recovery,operands,integer,local_call})
ir=(compilation_profile analysis/exception_scope target/{configuration,native_abi}
    lift/{address_fact,call_flow,group_analysis,memory,image_memory,execution_context,execution_checks,executable,lift})
flags=(-std=c++20 -O0 -arch arm64 -fno-rtti -fexceptions -Wall -Wextra -Wpedantic -Wconversion -Wshadow
       -Icompiler/src -Iruntime/include -Iruntime/src -I"$D/generated" -isystem "$("$LLVM_CONFIG" --includedir)")
san=(-fno-omit-frame-pointer)
if [[ "$mode" = san ]]; then san=(-fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all); fi
objs=()
for unit in "${core[@]}" "${ir[@]}"; do
    name=${unit##*/}
    "$CXX" "${flags[@]}" "${san[@]}" -MMD -MF "$D/obj/$name.d" \
      -c "compiler/src/$unit.cpp" -o "$D/obj/$name.o"
    objs+=("$D/obj/$name.o")
done
"$CXX" "${flags[@]}" "${san[@]}" -MMD -MF "$D/obj/contract.d" \
  -c tests/unit/local_call.cpp -o "$D/obj/contract.o"
libs=(debuginfodwarf object x86disassembler x86desc x86info
      core transformutils analysis irreader asmparser aarch64codegen aarch64desc aarch64info)
"$CXX" -arch arm64 "${san[@]}" -fuse-ld="$L/ld64.lld" \
  -Wl,--threads=1,--thinlto-jobs=1,--lto-O0,--lto-CGO0,-dead_strip,-cache_path_lto,"$D/tmp/lto" \
  "$D/obj/contract.o" "${objs[@]}" -L"$SDKROOT/usr/lib" -lc++ -lc++abi \
  $("$LLVM_CONFIG" --link-static --ldflags --libs "${libs[@]}" --system-libs) -o "$D/out/contract"
BASH
bash "$T/focus.bash" focus
python3.12 -B tests/integration/test_local_call.py "$T/focus/out/contract" "$L/llvm-mc" "$L/lld-link" "$L/llvm-dlltool" -v
bash "$T/focus.bash" san
ASAN_OPTIONS="halt_on_error=1" UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1" python3.12 -B tests/integration/test_local_call.py "$T/san/out/contract" "$L/llvm-mc" "$L/lld-link" "$L/llvm-dlltool" -v
python3.12 -B tests/integration/test_process_inventory.py Admission -v
```

All 16 synthetic test methods passed in each build. Eight offline selection
and receipt checks passed. `local_call_contract` is a separate entry in the
exact 90-test Dev and Sanitize inventory. The seven-test Release selection
and the required oracle list are unchanged. The following separate
configuration-only check found one compile entry for each new translation
unit, one Python command with the selected LLVM tools and a 90 s CTest
timeout. It did not build any CMake target or run tests via CTest.

```bash
cmake -S . -B "$T/configure" -G "Unix Makefiles" -DFORGE_BUILD_CLI=OFF -DBUILD_TESTING=ON \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON -DLLVM_CONFIG="$LLVM_CONFIG" -DPython3_EXECUTABLE="$(command -v python3.12)"
ctest --test-dir "$T/configure" --show-only=json-v1 -R '^local_call_contract$' > "$T/inventory.json"
```

## Check formatting, ownership and targeted lint

```bash
cat > "$T/tidy.bash" <<'BASH'
set -euo pipefail
INC=$("$LLVM_CONFIG" --includedir)
mkdir -p "$T/tidy"
if ! test -e "$T/tidy/llvm-operands.json"; then
  PYTHONPATH=cmake python3.12 -B -c 'import sys,lint; from pathlib import Path; print(lint.create_overlay(sys.argv[1], [], Path(sys.argv[2])))' "$INC" "$T/tidy"
fi
CXXFLAGS=(-std=c++20 -arch arm64 -O1 -fno-rtti -fexceptions -Wall -Wextra -Wpedantic -Wconversion -Wshadow -Werror -Icompiler/src -Iruntime/include -Iruntime/src -I"$T/focus/generated" -isystem "$INC")
if (( $# == 0 )); then set -- compiler/src/lift/{cfg,guarded_call,local_call,recovery,call_inputs}.cpp compiler/src/pe/pe.cpp tests/unit/local_call.cpp runtime/src/compat/win32/environment.cpp; fi
"$L/clang-tidy" --vfsoverlay="$T/tidy/llvm-operands.json" "$@" -- "${CXXFLAGS[@]}" -isysroot "$SDKROOT"
BASH
bash "$T/tidy.bash"
PYTHONPATH=cmake python3.12 -B -c 'import lint_scope as l; u=l.first_party_units(); print("ownership",len(l.ownership(u)),len(u))'
make format-check LLVM_CONFIG="$LLVM_CONFIG"
git diff --check
git diff --cached --check
git diff --check "$B" HEAD
```

Ownership covered all 160 first-party units. The original inventory omitted
`runtime/src/compat/win32/environment.cpp`. It now has the same platform
classification as its Win32 neighbors. No runtime code changed.
Formatting, targeted clang-tidy with the repository operand overlay, and
whitespace checks passed. Diagnostics remain advisory where configured.
Both observer builds retained the existing signedness warning at
`operands.cpp:179`. The dword range test still rejects negative values.
The existing optional-use and complexity warnings include the ordered
scan and recovery worklist. Keeping their diagnostic and destruction order
matters. The new header follows the repository’s `#pragma once` convention.
Full lint, provisioning, native qualification and hosted gates were outside
this check. On the pinned base,
`python3.12 -B docs/research/tooling-architecture/junit-policy/selections.py`
already failed the historical Go shadow’s selection provenance check.
That separate research snapshot was left untouched.

## Rebuild both PE-entry observers

The source snapshots replace the older main-versus-integration comparison
in A2.ADM.1. The original observer stays unmodified. The added code reads
the current group before its lifetime ends. Rows use decimal RVAs.
`guest` records caller, block, site, opcode, producer, target, continuation
and whether the body is present. `resolved` prefixes an ordinary service
row with its thunk RVA. A zero in an optional error field denotes absence.
The count of single-target guest calls excludes bounded table entries.

```bash
for label in base head; do
    rev=$B
    if [[ "$label" = head ]]; then rev=$H; fi
    git show -s --format='%H %T' "$rev"
    mkdir -p "$T/$label"/{src,obj,out,tmp/lto}
    git archive "$rev" AGENTS.md compiler/CMakeLists.txt compiler/src runtime/include "$W/images.json" \
      "$A/a2-crt1/binding.cpp" "$A/a2-crt1/native/admission.json" \
      "$A/a2-rec2b/evidence/candidate/"{Debug,Release}.jsonl \
      "$A/a2-rec2b/evidence/SHA256SUMS" | tar -xf - -C "$T/$label/src"
done
cd "$T"
python3.12 -B - <<'PY'
from pathlib import Path
from hashlib import sha256
supplement = r'''
        const auto inspect = [&](const x86::RecoveredFunctionGroup &g) {
            llvm::outs() << "group " << g.root() << ' ' << g.functions().size() << '\n';
            for (const auto &[rva, fn] : g.functions()) {
                for (const auto &[site, call] : fn.calls) {
                    const auto *step = fn.instructionContaining(site);
                    if (!step || step->rva != site || call.caller != rva) {
                        std::abort();
                    }

                    if (const auto *ext = call.external()) {
                        llvm::outs() << "resolved " << ext->thunkRva.value_or(0) << ' ';
                        report(rva, *step, *ext);
                    } else if (!call.table()) {
                        const auto &target = call.guest();
                        llvm::outs() << "guest " << rva << ' ' << call.block << ' ' << site << ' '
                                     << step->opcode << ' ' << target.evidenceRva << ' '
                                     << target.rva << ' ' << call.continuation.value_or(0) << ' '
                                     << g.functions().contains(target.rva) << '\n';
                    }
                }
            }
        };
        const auto failure = [&](const x86::RecoveredFunctionGroup &g, const InspectionError &e) {
            const auto &c = e.context;
            llvm::outs() << "failure " << failureKind(e.kind).stage << ' '
                         << c.functionRva.value_or(g.root()) << ' ' << c.blockRva.value_or(0)
                         << ' ' << c.instructionRva.value_or(0) << ' ' << c.opcode << ' '
                         << c.importSlot.value_or(0) << ' ' << c.branchTarget.value_or(0) << '\n';
            inspect(g);
        };
'''.lstrip("\n")
for label in ("base", "head"):
    p = Path(label)
    s = (p/"src/docs/research/application-workloads/a2-crt1/binding.cpp").read_text()
    assert sha256(s.encode()).hexdigest() == "9ec2d4a1aff221fe17c2d9f6eaf812b9b83c5de6a97bda34ead98a8bb3b1633d"
    anchor = "        const x86::RecoveredFunctionGroup group(entry, win64::services, nullptr,"
    assert s.count(anchor) == s.count("        return 0;") == 1
    s = s.replace(anchor, supplement + anchor.replace("nullptr", "failure"))
    s = "#include <cstdlib>\n" + s.replace("        return 0;", "        inspect(group);\n        return 0;")
    assert sha256(s.encode()).hexdigest() == "c3bdc9c1d8626c3620126d1d0464eb15e6407e072b34b8ad9af6f97b517f97fa"
    (p/"report.cpp").write_text(s)
PY
```

```bash
core=(diagnostic pe/input pe/pe analysis/analysis
      lift/{branch_proof,call_inputs,cfg,jump_table,guarded_call,initializer_table}
      lift/{bounded_table,recovery,leaf_recovery,operands,integer})
flags=(-std=c++20 -O0 -arch arm64 -fno-rtti -fexceptions
       -Wall -Wextra -Wpedantic -Wconversion -Wshadow
       -Isrc/compiler/src -Isrc/runtime/include -isystem "$("$LLVM_CONFIG" --includedir)")
for label in base head; do (
  cd "$label"
  if [[ "$label" = head ]]; then core+=(lift/local_call); fi
  export TMPDIR="$PWD/tmp"
  objs=()
  for unit in "${core[@]}"; do
    name=${unit##*/}
    "$CXX" "${flags[@]}" -MMD -MF "obj/$name.d" -c "src/compiler/src/$unit.cpp" -o "obj/$name.o"
    objs+=("obj/$name.o")
  done
  for t in binding report; do
    source="src/$A/a2-crt1/binding.cpp"
    if [[ "$t" = report ]]; then source=report.cpp; fi
    "$CXX" "${flags[@]}" -MMD -MF "obj/$t.d" -c "$source" -o "obj/$t.o"
    "$CXX" -arch arm64 -fuse-ld="$L/ld64.lld" \
      -Wl,--threads=1,--thinlto-jobs=1,--lto-O0,--lto-CGO0,-dead_strip,-cache_path_lto,"$PWD/tmp/lto" \
      "obj/$t.o" "${objs[@]}" -L"$SDKROOT/usr/lib" -lc++ -lc++abi \
      $("$LLVM_CONFIG" --link-static --ldflags --libs debuginfodwarf object \
        x86disassembler x86desc x86info --system-libs) -o "out/$t"
    shasum -a 256 "out/$t"
  done
); done
```

## Repeat the private observations

This compact replay groups the two passes by image. It checks both streams
and the recorded sites. The original measurements used a fresh parent per
invocation for resource accounting. Quarantine clearance is a prerequisite
independent of the marker checks below.

```bash
python3.12 -B - <<'PY'
import hashlib, json, os, re, stat, subprocess, time
from pathlib import Path

root = Path(os.environ["Q"])
tools = Path(os.environ["L"])
pins = Path("src/tests/differential/workloads/qrencode/images.json")
assert root.is_absolute() and tools.is_absolute()
assert (Path("base")/pins).read_bytes() == (Path(os.environ["R"])/"tests/differential/workloads/qrencode/images.json").read_bytes()
assert (Path("base")/pins).read_bytes() == (Path("head")/pins).read_bytes()
manifest = json.loads((Path("base")/pins).read_text())

def checked(config):
    p = root/(config + "-1")/"bin/qrencode.exe"
    for d in p.parents:
        assert stat.S_ISDIR(d.lstat().st_mode)
        for name in (".forge-ctest-managed", "guest-process.active", ".ctest-unsettled", ".forge-ctest-active"):
            assert not os.path.lexists(d/name)
    s = p.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1
    assert s.st_size == manifest[config]["bytes"]
    with os.fdopen(os.open(p, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
        assert os.path.samestat(s, os.fstat(f.fileno()))
        assert hashlib.file_digest(f, "sha256").hexdigest() == manifest[config]["sha256"]
    return p

previous = {}
for label in ("base", "head"):
    out = Path(label, "out").absolute()
    for image in ("Debug", "Release"):
        debug = image == "Debug"
        pe = checked(image)
        hdr = subprocess.run([tools/"llvm-readobj", "--file-headers", pe], check=True,
                             text=True, capture_output=True, timeout=30).stdout
        assert "IMAGE_FILE_MACHINE_AMD64" in hdr
        for key, value in (("ImageBase", 0x140000000), ("AddressOfEntryPoint", 0x14d0)):
            assert int(re.search(r"^\s*"+key+r": (\S+)$", hdr, re.M)[1], 0) == value

        def observe(tool, n):
            d = out/f"{image}-{tool}-{n}"
            d.mkdir()
            env = dict(os.environ, TMPDIR=str(Path(label,"tmp").absolute()))
            path = checked(image)
            start = time.monotonic()
            p = subprocess.run([out/tool, path, "0x140000000"], cwd=d, env=env,
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
            elapsed = time.monotonic()-start
            checked(image)
            print(label, image, tool, n, p.returncode, round(elapsed,4))
            (d/"stdout").write_bytes(p.stdout)
            (d/"stderr").write_bytes(p.stderr)
            assert p.returncode == 1 and p.stderr.startswith(b"LIFT_UNSUPPORTED_CONTROL_FLOW ")
            return p.stdout, p.stderr

        raw, diag = observe("binding", 1)
        report, err = observe("report", 1)
        assert (raw, diag) == observe("binding", 2)
        assert (report, err) == observe("report", 2)
        assert diag == err and report.startswith(raw)
        failure, group = report[len(raw):].split(b"\n", 1)
        events = raw.decode().splitlines()
        rows = group.decode().splitlines()
        assert len(events) == (48 if debug else 4)
        assert rows[0] == ("group 5328 5" if debug else "group 5328 18")
        assert sum(r.startswith("guest ") for r in rows) == (15 if debug else 16)
        assert sum(r.startswith("resolved ") for r in rows) == 17
        site = 0x3c88 if debug else 0x17901
        assert all(int(r.split()[1]) != site for r in events)
        assert all(int(r.split()[3]) != site for r in rows[1:])
        if debug:
            slot = 0x1c1e0 if label == "base" else 0
            assert failure.decode() == f"failure lifting 15230 15478 15496 CALL64r {slot} 0"
            assert "resolved 110584 15230 15453 168904 msvcrt.dll atoi forge_rt_msvcrt_atoi other" in rows
            expected = (b"no complete validated IAT slot at 0x1c1e0" if label == "base" else
                        b"cannot prove writable pointer cell 0x1c1e0 from load 0x3c81: unproved returning call effects at 0x3c5d")
            assert diag.rstrip().endswith(expected)
        else:
            assert failure == b"failure lifting 95232 96491 96513 CALL64r 0 0"
            assert "95232 95453 152496 msvcrt.dll _stricmp forge_rt_msvcrt_stricmp ReadOnlyInputsExceptErrno" in events
            assert all(int(r.split()[3]) != 0x174dd for r in rows[1:])
            assert b"expected a same-block RIP-relative LEA" in diag
        print(diag.decode().strip(), hashlib.sha256(raw).hexdigest(), hashlib.sha256(group).hexdigest())
        sample = (raw, group, None if debug else diag)
        if label == "base":
            previous[image] = sample
        else:
            assert sample == previous[image]
PY
cd "$R"
```

## Check the standalone positive control

```bash
(
set -euo pipefail
mkdir -p "$T/pe"
cd "$T/pe"
printf 'LIBRARY msvcrt.dll\nEXPORTS\n__iob_func\natoi\n_stricmp\n_onexit\nexit\n' > synthetic.def
"$L/llvm-dlltool" -m i386:x86-64 -d synthetic.def -l synthetic.lib
"$L/llvm-mc" -triple=x86_64-pc-windows-msvc -filetype=obj -o synthetic.obj "$R/tests/fixtures/executable-local-call.s"
"$L/lld-link" /threads:1 /nodefaultlib /timestamp:0 /entry:entry /subsystem:console /out:synthetic.exe synthetic.obj synthetic.lib \
  /export:entry /export:load_cell /export:invoke /export:resume /export:accessor /export:nested /export:cell
)
(
cd "$T"
python3.12 -B - <<'PY'
from pathlib import Path
import hashlib,subprocess
pe = Path("pe/synthetic.exe").absolute()
print(hashlib.sha256(pe.read_bytes()).hexdigest(),pe.name)
for n in ("base","head"):
    proc = subprocess.run([Path(n,"out/report").absolute(),pe,"0x140000000"],
        capture_output=True,text=True,timeout=30)
    print(n,proc.returncode,proc.stdout,proc.stderr)
    if n == "base":
        assert proc.returncode==1 and "no complete validated IAT slot at 0x3008" in proc.stderr
        assert "guest " not in proc.stdout
    else:
        assert proc.returncode==0 and not proc.stderr
        assert "guest 4096 4096 4122 CALL64r 4115 4129 4124 1" in proc.stdout
        assert "resolved 4160 4129 4136 8424 msvcrt.dll __iob_func forge_rt_msvcrt_iob_func other" in proc.stdout
PY
)
```

The baseline refused this synthetic PE. The candidate recovered both bodies
and resolved the nested import. As a separate regression check, the same
`llvm-mc` and `lld-link` flags without exports assembled
`executable-{guarded-call,import-register,import-thunk}.s` with a
`KERNEL32.dll` definition for `Sleep`, `SetLastError`, `GetLastError` and
`ExitProcess`. Both supplemented observers returned 0 and produced
byte-identical reports for all three. The existing
[recovery reader](../../../../tests/unit/recovery.cpp) was linked in place
of the driver above and invoked with `--discovery-bindings <synthetic-pe>`.
Only the register-import case reported bindings, both published at `0x100d`
and `0x1059`. Thunk calls use the ordered records.

Additional read-only checks in the measurement compared each archived blob
with `git ls-tree -r` and the compiler’s `-MMD` dependencies. For each
verified PE we used the tools below with 30 s limits. The slot comparison
checked the retained A2.REC.2b SHA-256 ledger, descriptor order, names
and each slot RVA against the active catalogue and data declarations.

- `llvm-readobj` with each of `--file-headers`, `--sections`, `--coff-imports` and `--coff-basereloc`
- `llvm-objdump -d --no-show-raw-insn --print-imm-hex --start-address=<va> --stop-address=<end> <pe>`
  for Debug RVA intervals `[0x3c50,0x3c9b)`, `[0x1aff8,0x1affe)`,
  `[0x1aa50,0x1aa75)` and `[0x1af98,0x1af9e)` and Release `[0x178eb,0x17903)`
- `llvm-nm -n <debug-pe>` and `llvm-addr2line -f -e <debug-pe> 0x140003c5d 0x140003c88`
  for an independent source check at `qrenc.c` lines 1270 and 1272.
  The preferred qword came from a bounded file read at the raw section
  offset plus `0x1c1e0` minus the section RVA. Production recovery uses
  neither these symbols nor workload-specific addresses.
