# Reproduce A2.REC.4

[Decision](README.md) · [Prior criteria](protocol.md) · [Application](application.md) ·
[Comparison](comparison.md)

Run serially from the repository root in Bash. The base is
[`31ee52a3`](https://github.com/RecastIR/forge/commit/31ee52a3ab5435cd0833cc8ba72d7efca48f7332).
The [protocol commit](https://github.com/RecastIR/forge/commit/bafb61f203445695d0d9485206a979f5428c614c)
precedes the [model and evidence](https://github.com/RecastIR/forge/commit/fe473789ef50d7de4af71ca44897404b9a5e04ba)
(tree `c03912f43883c99381a0d650f7c6c0ea673ab3e0`). Local observations used
arm64 macOS 26.7.3, Python 3.12.16 and Z3 5.5.0. Use installed tools.
No network, guest, private binary or build is needed for the comparison.

## Checks on committed records

The first block repeats the [public replay](../qrencode-argv/replay.md#public-checks).
Use a fresh private temporary directory so the logs do not overwrite
another study's evidence.

```bash
set -euo pipefail
umask 077
ulimit -c 0
export R="$PWD" A=docs/research/application-workloads
export P="$A/a2-rec3" C="$A/a2-crt4" D="$A/qrencode-argv" S="$A/a2-rec4"
export B=31ee52a3ab5435cd0833cc8ba72d7efca48f7332
export FORGE_STYLE_BASE="$B" OMP_NUM_THREADS=1 CMAKE_BUILD_PARALLEL_LEVEL=1
export FORGE_LINT_JOBS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p "$R/build/tmp"
T=$(mktemp -d "$R/build/tmp/rec4-XXXXXXXX")
export T TMPDIR="$T"
unset PYTHONOPTIMIZE
check_python() {
  python3.12 -B -c 'import subprocess,sys
subprocess.run([sys.executable, "-B", "-Werror", *sys.argv[1:]], timeout=30, check=True)' "$@"
}
(cd "$A/a2-1/evidence"; shasum -a 256 -c SHA256SUMS)
for study in startup arrivals sentinel controls lifetime; do
  check_python "$D/$study.py" > "$T/$study.out"
  check_python -O "$D/$study.py" | cmp - "$T/$study.out"
  if [[ "$study" != arrivals ]]; then cat "$T/$study.out"; fi
done
wc -l "$T/arrivals.out"
shasum -a 256 "$T/arrivals.out"
check_python -m tabnanny "$D"
check_python "$P/getopt_footprint.py" | cmp - "$P/getopt-writes.tsv"
for casefile in "$P/argv_proof.py" "$P/argv_controls.py" "$C/options.py" "$C/handoff.py" "$C/overlap.py"; do
  echo "$casefile"
  check_python "$casefile" > "$T/${casefile##*/}.out"
  tail -4 "$T/${casefile##*/}.out"
done
```

All four hashes matched. The two Python modes agreed. Startup counted
164 positions and 38 references, arrivals produced 31 rows plus header
(SHA-256 `118b0ed7d6d066431c38a8552ba61ff65ae88c19cd72d9b257f97351c33729d0`),
the sentinel checks covered 40,920 small rotations and 556,512 exchanges,
and 63 operand and seven other edits were rejected. Lifetime returned
33 sat / 17 unsat. The 134-site ledger matched. The argv checks gave
75 sat / 61 unsat and five tests passed. The 4,928 option cases, 20
handoff rejections and 64 sat / 44 unsat overlap checks passed.

## Comparison and controls

```bash
test "$(git rev-parse "$B^{tree}")" = d1ea807f5152240c56dda8f72e56f3d846e6132a
PARENT=3029d610076f6ceb0926470d7dfadbe5abbe8746
test "$(git rev-parse "$PARENT^{tree}")" = 0ff9b43d137c7e71599deb583d8ca33c21d112a9
git merge-base --is-ancestor "$PARENT" "$B"
git diff --exit-code "$PARENT" "$B" -- AGENTS.md compiler runtime tests cmake .github
git diff --exit-code 5cce8b13db9c9d35b8ca42a06b1cae1618a8900c "$B" -- compiler runtime tests
git diff --exit-code "$B" -- AGENTS.md compiler runtime tests cmake .github "$P" "$C" "$D"
check_python -m tabnanny "$S"
for flag in '' -O; do
  check_python $flag "$S/controls.py"
  check_python $flag "$S/inventory.py" | cmp - "$S/census.tsv"
  for study in effects application; do
    check_python $flag "$S/$study.py" > "$T/$study$flag.out"
  done
  for suite in app 1 4 13 37; do
    check_python $flag "$S/compare.py" work "$suite"
  done | awk 'NR == 1 || $1 != "case"' | cmp - "$S/work.tsv"
done
for study in effects application; do
  cmp "$T/$study.out" "$T/$study-O.out"
  shasum -a 256 "$T/$study.out"
done
cat "$T/effects.out"
tail -17 "$T/application.out"
```

Passed in both modes. The [census](census.tsv) and [167 work rows](work.tsv)
matched byte for byte. Expected SHA-256 for `effects.out` is
`fb4f2ce55238c0b541ab31e61f4e0ab7ab8833fece3056529eb3d4e7323456b3`,
with 7 sat / 2 unsat. For `application.out` it is
`46c38aa6c77ef935f03302657ae27dac7263329cc84014822c0245ac9ed3b262`.
Read that file for the intermediate snapshots, budget changes, body totals
and each of the 13 load and call pairs.

All eleven [control groups](controls.py) passed. A forward least fixed
point provides an independent algorithm for 256 ways to connect two joins
to each other and two roots, with agreeing, differing or unknown definitions.
Of 768 inputs, 576 grounded graphs agreed under two demand orders, repeated
queries and three retention modes. The remaining 192 were refused. Cases
include a grounded positive loop, ungrounded recursion, an independent
origin, changed ownership or reaching definition, and a late conflict
affecting a downstream consumer. The recorded edits and synthetic spill
vary effect availability, width, displacement, registers, spacing, incoming
paths, depth and writes. No production success is inferred.

### Historical cross-check

Optional for a checkout with the frozen commit already present. Read only
the committed F1 JSON and Git metadata. Neither branch participates in a
build. The historical [#129 report][prior] has separate acceptance limits.

```bash
H=7f29434e5780cad7e36ef69deb12dcde00f3ceba
F="$A/a2-rec2b1/follow-up/trace.json"
git show "$H:$F" | check_python "$S/historical.py"
git show "$H:$F" | check_python -O "$S/historical.py"
git diff --shortstat 827e96d753a96bbbc25a75735c802431c7b38947 "$H" -- compiler/src/lift runtime/include/forge runtime/src
git diff --shortstat 827e96d753a96bbbc25a75735c802431c7b38947 "$H" -- tests
```

Both modes matched 13 walks in order, 663 edges, 93 PC pairs, 105
phase-sensitive transitions, 426 frame states and 557 evaluated edges.
An early replay incorrectly treated the 688-byte first payload as invariant.
The trace increases it by 48 bytes per state. [The check](historical.py)
accounts for the 256-byte fixed term and separate 144-byte scratch field.
The original declaration, service effect and first failure are pinned by
the trace hash.

### Timing and work sensitivity

```bash
compare_rows() {
  local part=$1 suite
  for suite in app 1 4 13 37; do
    check_python "$S/compare.py" "$part" "$suite"
  done | awk 'NR == 1 || $1 != "case"'
}
compare_rows time > "$T/repeat.tsv"
check_python - <<'PY'
from pathlib import Path
import csv, os
def validate(p):
    with p.open() as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    keys = [(r["case"], r["mode"], r["scope"]) for r in rows]
    if len(keys) != len(set(keys)) or len(keys) != 334:
        raise ValueError("timing coverage")
    for r in rows:
        lo,mid,hi = (float(r[k + "_us"]) for k in ("min","median","max"))
        if not (0 < lo <= mid <= hi < 30_000_000 and int(r["peak_python_bytes"]) > 0):
            raise ValueError(r)
    return keys
if validate(Path(os.environ["S"])/"timing.tsv") != validate(Path(os.environ["T"])/"repeat.tsv"):
    raise ValueError("missing pair")
print("timing coverage matches")
PY
check_python - <<'PY'
import csv,os
from pathlib import Path
from collections import defaultdict
folder = Path(os.environ["S"])
results=defaultdict(dict)
with (folder/"work.tsv").open() as src:
    for row in csv.DictReader(src, delimiter="\t"):
        name,mode = row.pop("case"),row.pop("mode")
        r = {k:int(v) for k,v in row.items()}
        if not (r["positions"]+r["edges"]==r["visits"] and r["charged"]==r["visits"] + 2*r["built"]+r["backlinks"] and r["peak"]<=256):
            raise ValueError((name, mode))
        results[name][mode] = [r["visits"],r["charged"],r["charged"]+r["input_positions"]+r["input_edges"]]
for mode in ("shared","last"):
    print(mode,[sum(r[mode][i]*2<=r["fresh"][i] for case,r in results.items() if case[0].isdigit()) for i in range(3)])
for case,r in results.items():
    if not case[0].isdigit(): print(case, r)
PY
```

Repeat timings vary. The check compares coverage and validates the trial
summaries, without testing for a particular speed. All 334 rows passed.
The last block prints counts reaching 2× by visits, charged work and
charged work plus a common graph scan. See [accounting](comparison.md#construction-memory-and-elapsed-time).

### Longer chain

As an extra sensitivity check, extend the observed stride to 37 demands on
a fixed synthetic graph. The last two columns are charged work and fresh
fallbacks. Expect 9,946/0, 1,579/1 and 1,143/1 respectively.

```bash
check_python - "$S" <<'PY'
import sys
sys.path.insert(0,sys.argv[1])
from model import Graph, Walker, Target, exact, UNKNOWN
site = exact(Target("iat", 0x4000))
graph = Graph({p: (p-1,) if p else () for p in range(261)}, {0: site})
for shared,last in ((False,False), (True,False), (True,True)):
    w = Walker(shared, last_only=last)
    w.begin(graph)
    results = [w.query(p) for p in range(8,261,7)]
    if not (len(results) == 37 and all(x.value == site for x in results[:-1])
            and results[-1].value == UNKNOWN and results[-1].reason == "budget"):
        raise ValueError("limit bypass")
    print(shared,last,results[-2].positions,results[-1].reason,
          w.cost.visits,w.cost.charged,w.cost.fallback)
PY
```

## Quality checks

For the formatter only, set `LLVM_CONFIG` to the existing Forge LLVM
23.1.5 executable. The formatter and first-party ownership inventory
passed (161/161). Full `make lint` requires a configured compilation
database. No such configuration was created for this research change.
No C/C++ source or instruction form changed. No build, sanitizers,
differential, Windows, native product, workload execution, hosted job
or qualification was run.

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
```

Check the new local paths, heading and line references and historical
Git objects. Verify the PR links and branch state separately on GitHub.

```bash
check_python - <<'PY'
from pathlib import Path
import os, re, subprocess, unicodedata
d = Path(os.environ["S"])
index = Path("docs/README.md")
count = 0
for doc in [*sorted(d.glob("*.md")), index]:
    s = re.sub(r"\x60{3}.*?\x60{3}", "", doc.read_text(), flags=re.S)
    links = re.findall(r"\]\(([^)]+)\)", s)
    refs = dict(re.findall(r"^\[([^\]]+)\]: (\S+)", s, re.M))
    if doc != index:
        for ref in re.findall(r"\]\[([\w-]+)\]", s):
            links.append(refs[ref])
    for link in links:
        if doc == index and "/a2-rec4/" not in link:
            continue
        path, _, frag = link.partition("#")
        if path.startswith("https://"):
            if re.fullmatch(r"https://github.com/RecastIR/forge/pull/1(49|50)", path):
                continue
            m = re.fullmatch(r"https://github.com/RecastIR/forge/(?:blob/([a-f0-9]{40})/(.+)|commit/([a-f0-9]{40}))", path)
            if m is None:
                raise ValueError(link)
            if m[3]:
                subprocess.run(["git", "cat-file", "-e", m[3] + "^{commit}"], check=True)
                continue
            data = subprocess.check_output(["git", "show", m[1] + ":" + m[2]], text=True)
        else:
            target = doc.parent / path if path else doc
            if not target.is_file():
                raise ValueError((doc, link))
            data = target.read_text() if frag else ""
        if frag.startswith("L") and re.fullmatch(r"L\d+(-L\d+)?", frag):
            if max(map(int, re.findall(r"\d+", frag))) > len(data.splitlines()):
                raise ValueError(link)
        elif frag:
            slugs = {"".join(c for c in h.lower() if c in "-_ " or
                     unicodedata.category(c)[0] in "LN").replace(" ", "-")
                     for h in re.findall(r"^#+ (.+)$", data, re.M)}
            if frag not in slugs:
                raise ValueError((doc, link))
        count += 1
print(count, "file and section references")
PY
git diff --check "$B"
```

## Memory and Resource Safety

* The archive reader checks the compressed size bound and SHA-256 before
  opening the public records in memory. Named regular members have a
  3,000,000-byte bound. There is no filesystem extraction. The optional
  F1 input is size-bounded and hash-checked. Only the isolated temporary
  directory holds logs. One ordinary slot, one observer at a time, 30 s
  per observer. The inherited solver uses `-T:20 -memory:256` with a 25 s
  subprocess timeout. Unknown, timeout or missing evidence is inconclusive.
* Python owns the decoded records, immutable graph copies and per-group
  scratch. Results hold typed scalar identities. Every revision either
  clears its memo or verifies the old dependency set against the stipulated
  same scope. Query limits and memo capacity are independent. No backing
  pointers, native buffers, runtime callbacks or private logs are borrowed.
  Retained inputs and diagnostic counters live outside the timed memory sample.
* The runtime continues to own guest mappings and allocation lifetimes.
  Controls cover overlapping partial stores, unknown aliases, same-address
  reuse, stack and argument overlap, incomplete target sets, IAT priority,
  checked-load and fault order, high-bit mismatch, protected returns, 255/256/257
  positions and parallel edges, an overlapping cached estimate and eight
  lost proofs. Source-order checks and symbolic event tests cannot certify
  generated code, actual permissions or a runtime execution. This was
  self-review. No separate reviewer or sanitizer evidence is claimed.

[prior]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/README.md
