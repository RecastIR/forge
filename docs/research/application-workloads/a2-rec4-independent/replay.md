# Reproducing the independent A2.REC.4 study

[Decision](README.md) · [Application evidence](application.md) ·
[Strategy comparison](comparison.md) · [Criteria fixed first](protocol.md)

Use Bash at the repository root. The base is
[draft #150](https://github.com/RecastIR/forge/pull/150) at
`31ee52a3ab5435cd0833cc8ba72d7efca48f7332`, tree
`d1ea807f5152240c56dda8f72e56f3d846e6132a`. The study used one ordinary
slot with serial checks, and Python 3.12.16 from an existing installation
on arm64 macOS 26.7.3. It needs no application binary, private output,
solver, download, build or network.

## Setup

Each observer has a 30-second timeout. A timeout, a failed assertion or a
difference from the committed table fails the check.

```bash
set -euo pipefail
umask 077
ulimit -c 0
export R="$PWD" S=docs/research/application-workloads/a2-rec4-independent
export B=31ee52a3ab5435cd0833cc8ba72d7efca48f7332
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
test "$(git rev-parse "$B^{tree}")" = d1ea807f5152240c56dda8f72e56f3d846e6132a
git diff --exit-code "$B" -- . ":!$S" ':!docs/README.md'
(cd docs/research/application-workloads/a2-1/evidence && shasum -a 256 -c SHA256SUMS)
mkdir -p "$R/build/tmp"
T=$(mktemp -d "$R/build/tmp/rec4-independent-XXXXXXXX")
export T TMPDIR="$T"
python3.12 --version
check_python() {
  python3.12 -B -c 'import subprocess,sys
subprocess.run([sys.executable, "-B", "-Werror", *sys.argv[1:]], timeout=30, check=True)' "$@"
}
```

The second `git diff` shows that the branch changes nothing outside this
directory and the documentation index.

## Tables

Every committed table except the timing observation is regenerated in
normal and optimized mode and compared byte for byte. There are 14.

```bash
while read -r script flag table; do
  [[ "$flag" == - ]] && flag=()
  check_python "$S/$script" ${flag[@]+"${flag[@]}"} > "$T/$table"
  check_python -O "$S/$script" ${flag[@]+"${flag[@]}"} | cmp - "$T/$table"
  cmp "$T/$table" "$S/$table"
  echo "matched $table"
done <<'TABLES'
census.py - census.tsv
census.py --sites sites.tsv
obligations.py --sites obligations.tsv
obligations.py --summary summary.tsv
obligations.py --reloads reloads.tsv
obligations.py --anchors anchors.tsv
obligations.py --services services.tsv
obligations.py --switches switches.tsv
targets.py - targets.tsv
targets.py --sets sets.tsv
targets.py --cells cells.tsv
controls.py - controls.tsv
controls.py --named named-controls.tsv
scale.py - scale.tsv
TABLES
python3.12 -B -m tabnanny "$S"
```

| Check built into the script | Fails when |
| --- | --- |
| `ledger.py` | The archive digest or size differs, a member exceeds 3 MB, a row that no edge enters is anything but padding, or the inventory leaves a gap inside the code section |
| `census.py` | The totals are not 134 and 126, or a site disagrees with its reviewed A2.1 edge label |
| `obligations.py` | The modelled walk for Debug `3c88` does not stop at `42a3` after 24 positions and 23 edges, the settled walk through `main` is not 282 positions and 318 edge visits, or a computed jump has an edge list that differs from its guard bound plus one |
| `targets.py` | A known candidate lies outside the image-closed set, or a table slot disagrees with its recorded value |
| `controls.py` | A studied or degraded variant continues at a wrong body, a studied strategy depends on discovery order, or a broken variant is never wrong |
| `scale.py` | Nothing. Every position is clean by design, so it compares cost only. |

Most `controls.py` results for the studied strategies follow from how the
strategies are defined. [What the controls show](comparison.md#controls)

`controls.py` takes about five seconds. The others take under two.

## Timing observation

[`timing-observed.tsv`](timing-observed.tsv) is one run on an Apple M2 Max.
It is not reproducible byte for byte and is not compared.

```bash
check_python "$S/scale.py" --timing > "$T/timing.tsv"
cut -f1-12 "$T/timing.tsv" | cmp - "$S/scale.tsv"
cut -f1-5,13- "$T/timing.tsv"
```

The second line checks that the counts in a timing run equal the committed
counts. Five alternating serial trials give the median and range. Peak
memory comes from one separate traced run per case.

## Inherited checks

The parent study's public checks are unchanged. Run them from
[its replay](../qrencode-argv/replay.md#public-checks).

## Cleanup

```bash
case "$T" in "$R"/build/tmp/rec4-independent-*) rm -rf -- "$T" ;; esac
```

## Limits

* The scripts model the documented walk on a recorded graph. They are not
  the compiler. Agreement is calibrated at two recorded figures only.
* The census follows register and frame definitions along recorded paths.
  It derives no candidate for calls through a cursor, a list node, a
  second pointer or a service result.
* The archive does not record the initial value of 42 Debug and 41 Release
  relocated cells. The image-closed set is reported with that upper bound.
* The control machine has one cell, two paths and two operations per path.
  Its cases reduce to 17 live values at the call. It does not model import
  precedence, protected returns or a fact that depends on its own edge.
* `obligations.py` does not model callee bodies with deferred failures,
  the frame analysis budgets or callback origins.
* Two Release switch guards in `main` match no documented form. The reload
  argument holds on the recorded graph and inherits their acceptance.
* No guest executed. No compiler, sanitizer, lint or hosted check ran,
  because nothing they cover changed.
