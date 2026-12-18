# Reproduce the Release guard audit

[Result](README.md) · [Protocol](protocol.md) · [Ledger](audit.txt)

Use Bash at the repository root with the listed Git objects already
available locally. [The protocol][protocol] precedes [the experiment][code]
(tree `b7bd85daf8f2a4924b9e1b367255bf6edf210cf6`). The base is
`521bf0f8`. Run serially with existing tools. Local checks used arm64
macOS 26.7.3, Python 3.12.16 and Z3 5.5.0. No checkout of the frozen
branches or private image is needed. Stop on missing inputs, timeout,
unknown, disagreement or a nonzero exit. Treat an open premise as
inconclusive.

## Evidence and replay

```bash
set -euo pipefail
umask 077
ulimit -c 0
export A=docs/research/application-workloads
export P="$A/a2-rec3" S="$A/a2-rec4" G="$A/a2-rec4-guard"
export B=521bf0f88e30a78f4af013bc8ef122d3cde7d6a5
export H=828095c8554852159a90d307a2edf708375686f3
export F=7f29434e5780cad7e36ef69deb12dcde00f3ceba
export GIT_NO_LAZY_FETCH=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1
export FORGE_STYLE_BASE="$B" FORGE_LINT_JOBS=1 CMAKE_BUILD_PARALLEL_LEVEL=1
unset PYTHONOPTIMIZE
mkdir -p "$PWD/build/tmp"
T=$(mktemp -d "$PWD/build/tmp/rec4-guard-XXXXXXXX")
export T TMPDIR="$T"
check_python() {
  python3.12 -B -c 'import subprocess,sys
subprocess.run([sys.executable, "-B", "-Werror", *sys.argv[1:]], timeout=30, check=True)' "$@"
}
(cd "$A/a2-1/evidence" && shasum -a 256 -c SHA256SUMS)
test "$(git rev-parse "$B^{tree}")" = 4b513f413627f21de801f9bacad32c948a2d8e0c
test "$(git rev-parse "$H^{tree}")" = 097899a40662114a755ef1e11c981cd70abf687f
test "$(git rev-parse "$F^{tree}")" = ac930a5602dbf746ff027a82fde52b8256f9fc37
git merge-base --is-ancestor "$F" "$H"
git merge-base --is-ancestor "$B" HEAD
git diff --exit-code "$B" -- AGENTS.md compiler runtime tests cmake .github "$S" "$P"
test "$(git cat-file -s "$H:$A/a2-rec2c/tables.csv")" = 16205
test "$(git cat-file -s "$F:$A/a2-rec2b1/follow-up/trace.json")" = 263909
git show "$H:$A/a2-rec2c/tables.csv" > "$T/tables.csv"
git show "$F:$A/a2-rec2b1/follow-up/trace.json" > "$T/f1.json"
shasum -a 256 "$T/tables.csv" "$T/f1.json"
check_python -m tabnanny "$G"
for flag in '' -O; do
  check_python $flag "$G/audit.py" < "$T/tables.csv" | cmp - "$G/audit.txt"
  check_python $flag "$G/bounds.py"
  check_python $flag "$G/challenges.py" < "$T/tables.csv"
  check_python $flag "$S/controls.py"
  check_python $flag "$S/historical.py" < "$T/f1.json"
done
shasum -a 256 "$G/audit.txt"
```

The four [A2.1 digests](../a2-1/evidence/SHA256SUMS) passed. The
[Release image](../../../../tests/differential/workloads/qrencode/images.json)
identity is `3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca`.
No private PE bytes were read. Both modes produced identical output
for the ledger and the checks below passed.

| Record | SHA-256 |
| --- | --- |
| [Independent signed entries][csv] | `611339108a231bb40a9a456b377afa386a7025df395130991314744923770678` |
| [Historical F1 evidence][trace] | `115a0d3aaa21656ac3a898f815cbbb73536c88353bd0aba916ed41c2c4a77c87` |
| [New ledger](audit.txt) | `0123b9965cd21aef37bc3d5c789304acaaba12c64002df818a69e7d323e4542f` |

* [Switch checks](switches.py) compare the recorded operands, memory
  effects, mappings and ordered targets with the frozen signed fields.
  [Caller checks](audit.py) rebuild ordinary edges without importing
  the inventory reader's cached graph. They reuse the [frame and value
  queries](../a2-rec4/application.py), with the independently checked
  predecessors. Query order, table insertion order and withheld returns
  are sensitivity tests, never additional compiler attempts.
* [Solver](bounds.py) returned **23 sat, 4 unsat**. Each of four claims
  has a satisfiable premise and no counterexample. Five unsafe variants
  have witnesses. Each of 14 indices is possible for unconstrained bytes
  in the stable window. No application input is inferred. The two arrays
  represent memory at successful reads. Equality is the no-writer
  premise justified in the [report](README.md#why-the-memory-guard-holds-here).
  The solver also permits an arbitrary disjoint single-byte store in a
  separate check.
* [Seven new groups](challenges.py) passed. They cover synthetic read
  failures at each access, unsigned defaults, operand changes, independent
  entry and late edges at all 17 suffix instructions, late RDI loss,
  corrupt or incomplete records, each of 175 changed signed entries,
  a permutation preserving multiplicities, layout and loader conflicts,
  an outside origin, partial save, wrong import and each lost service
  effect. A return to CMP remains valid for the local guard. An extra input
  to any of the 13 reloads or CALLs breaks this unique-path proof.
* [Eleven inherited groups](../a2-rec4/controls.py) passed, including
  IAT precedence, same-address reuse, full-width guards before frame
  mutation, fault and protected-return order, 255/256/257 bounds and
  the eight-replay limit. [Historical check](../a2-rec4/historical.py)
  matched 663 provisional edges across 93 PC pairs. Its input never
  enters the new audit.
* In the ledger, the last two columns for each call describe the frame
  slice back from the **producer** with that CALL and all later register
  continuations cut. They count graph inputs. The preceding two columns
  charge one saved query from the CALL. On this single chain F1 counts
  the target state and finishes on the edge to the source. REC.4 starts
  at the reload, counts the source as a position and omits the CALL to
  reload edge. Hence equal state counts and one extra F1 edge. The
  663/663 total covers one full pass only, excluding repeated challenges.

## Repository checks

Set `LLVM_CONFIG` to an existing LLVM 23.1.5 executable for the formatter.
Use the same shell as above.

```bash
export LLVM_CONFIG
test "$("$LLVM_CONFIG" --version)" = 23.1.5
python3.12 -B - <<'PY'
import os, signal, subprocess
with subprocess.Popen(["make", "-j1", "format-check", "LLVM_CONFIG=" + os.environ["LLVM_CONFIG"]],
                      start_new_session=True) as proc:
    try:
        raise SystemExit(proc.wait(timeout=30))
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGTERM)
        raise
PY
PYTHONPATH=cmake check_python -c 'import lint_scope as l; u=l.first_party_units(); print(len(l.ownership(u)),len(u))'
git diff --check "$B"
```

Formatting, the first-party ownership inventory (161/161), Python
indentation and whitespace passed. All 48 file and section references
resolved. The final link check in [REC.4](../a2-rec4/replay.md) applies
with three substitutions. Change `os.environ["S"]` to `os.environ["G"]`,
`/a2-rec4/` to `/a2-rec4-guard/` and `pull/1(49|50)` to `pull/151`.
Verify that PR separately.

## Memory and Resource Safety

One ordinary slot, 30 seconds per observer. The [solver driver][solver]
uses `-T:20 -memory:256` and a 25-second subprocess timeout. The
[archive reader](../a2-rec4/inventory.py) bounds the compressed input
at 425,528 bytes and regular members at 3,000,000 bytes, verifies the
archive digest before reading members and extracts nothing to disk.
The signed CSV and F1 input have independent size and digest checks.
Only the two public records are copied to a fresh private temporary
directory. Python owns the records and the graph of each trial, retaining
no native memory or service borrow. A failed check supplies no authority.

These tests model checked events. They cannot verify emitted code,
runtime behavior or a Windows reference. Self-review only. Full
`make lint` needs a configured database in this checkout. Provisioning,
compilation, sanitizer runs, guest execution, native products, CI and
qualification were outside scope. No change to the [distribution
hold](../../../../tests/differential/workloads/qrencode/README.md#distribution-hold).

[protocol]: https://github.com/RecastIR/forge/commit/ae200ae340fc06230c19a870f84a6cb56db42ec2
[code]: https://github.com/RecastIR/forge/commit/7428be1324b1cb7db0582222f3078953b2890275
[csv]: https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/tables.csv
[trace]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/trace.json
[solver]: ../a2-rec3/argv_proof.py#L22-L53
