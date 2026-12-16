# Reproduce the offline result

Use the [frozen objects](sources.json), [cost contract](contract.md),
[case catalogue](cases.json), [Q5b.1 amendment](amendment.md) and
[Q5b.2 ownership supplement](ownership.md) and
[Q5b.3 claim controls](claims.md). The measured code is
`e5a72aeada8bb83236acb70b65681739ba48e502`, tree
`ccc1610112cc47fa8f2f883bd1787609f005b828`. A checkout of the evidence
commit also works. Its reader resolves the last change to the Python or Go
files here. It checks the five originals against `0304643`, the two amendment
files against `8dd8858`, the two ownership files against `ada7545`, the
two claim files against `196b901` and the reviewed publications against
`67992e1`, `9fb1bb2` and `681bd80`. Keep the two
checkouts clean. Use Git objects already present. Stop the affected
comparison on missing data, changed hashes or unexplained drift.

## Scope and guard

Only on the specified Mac, one development slot and zero heavy allocations.
Use installed Darwin arm64 Go 1.27.4 and Python 3.12.16 with the standard
library. The wrapper and children operate under network denial. The
[monitor](guard.py) gives each invocation a fresh owner-only temporary
root, environment, Go home, caches, module store and temporary paths. It
sets `GOTOOLCHAIN=local`, `GOPROXY=off`, `GOSUMDB=off`, `GOENV=off`,
`GOWORK=off`, `CGO_ENABLED=0`, `GOMAXPROCS=1` and `GOMEMLIMIT=240MiB`.
Go uses explicit test filenames, one build worker and one test at a time.
The Go memory setting is a soft runtime objective.

The limits per invocation are 1,800 s wall, 1 GiB combined RSS and
512 MiB incremental scratch including copies and decompression. Stop
margins are 1,740 s, 768 MiB and 448 MiB. The parent samples its Darwin
process tree approximately every 25 ms and walks the scratch tree every
tenth tick and at command boundaries. The scan charges at least the
larger of logical length and allocated data blocks. The last child
high-water check supplements the tree samples. The pinned Q5a guard uses
its own self plus serial child high-water method. No polling scheme proves
the absence of short peaks or a detached process. Keep logs and failed
roots. No interpreter, cache, measured duration or test result here
authorizes a workload.

## Required Q5a inputs

For Q5b.3 the verified immutable V, T, N, W, J and D roots from Q5b.1
were available. Their [upstream receipts](evidence/upstream.json) are
unchanged. Recheck the retained inputs through the existing bindings
on each invocation that consumes them. To reproduce the upstream roots
from the original deliveries follow the procedure below.

Start in the Q5b repository root. Set `Q5A` to the absolute path of a
separate, clean, read-only checkout at
`c3960bd1f9c29f973c7cf1eaadbd1dbe57ec7e4e`. Use the existing Q5a.2
[replay procedure](https://github.com/RecastIR/forge/blob/c3960bd1f9c29f973c7cf1eaadbd1dbe57ec7e4e/docs/research/tooling-architecture/tool-r7-q5a/replay.md)
only for the offline reader and byte comparison below. No prior campaign
is executed. Every invocation prints a new private root. Set the named
shell variables to those absolute paths as they appear. Use the real path
beginning under `/private/tmp/`. Never reuse a directory for output.

```sh
Q5B=$(pwd -P)
A_DIR=docs/research/tooling-architecture/tool-r7-q5a
B_DIR=docs/research/tooling-architecture/tool-r7-q5b
q5b_offline() {
    /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
        /opt/homebrew/bin/python3.12 -I -B -S "$@"
}
cd "$Q5A"
```

The measured combination used both existing full exercise exports (`U` and
`V`) and their retained C12 recheck (`K`). `V` is the delivery source.
If the deliveries are absent, this fixture-only command creates a new
private `V` from the pinned definitions, local historical records and Q5a
synthetic writer. The fallback is separate from the measured path.

```sh
q5b_offline "$Q5B/$B_DIR/fixtures.py" regenerate
```

Reopen the deliveries with the original generator-free reader. The fresh
`T` must match the published 31-file replay index, the full verdict including
LF and the uncompressed commitments. Where the original two complete
exports and recheck are present, run the second command as well and retain
`D`. This confirms all 34 original files and the existing 36 C12 results.
Missing original campaigns provide no new evidence about repeatability of
that campaign. The fallback does not fabricate those exports.

```sh
q5b_offline "$A_DIR/verify.py" replay "$V/relocated/bundles"        # T
q5b_offline "$A_DIR/verify.py" compare "$U" "$V" "$T" "$K"        # D
```

The negative fixture helper reopens each intact delivery before changing
one cause. Both checks must exit **1**, finish their resource reports and
agree with the original rejected verdict digests. Record `N`, `W` and `J`
from the printed roots. The evidence roots remain immutable.

```sh
q5b_offline "$Q5B/$B_DIR/fixtures.py" negatives "$V/relocated/bundles"  # N
q5b_offline "$A_DIR/verify.py" check witness "$N/relocated/bundles/witness"  # W
q5b_offline "$A_DIR/verify.py" check jump "$N/relocated/bundles/jump"        # J
cd "$Q5B"
```

## Q5b checks

Wait for each command to finish. `F`, `A`, `B`, `R`, `C` and `P` are the
private roots printed by the corresponding invocations. The two comparisons
use different source sets. `D` is required only for recreating the original
evidence package. Use `published` on the publication checkout.

```sh
q5b_check() {
    local q5b_mode=$1
    shift
    q5b_offline "$B_DIR/verify.py" "$q5b_mode" "$Q5A" "$V/relocated/bundles" \
        "$T" "$N/relocated/bundles" "$W" "$J" "$@"
}
q5b_check focused                                            # F
q5b_check full                                               # A
q5b_check full                                               # B
q5b_check replay "$B"                                        # R
q5b_offline "$B_DIR/verify.py" compare "$A" "$B" "$R"         # C
q5b_check package "$F" "$A" "$B" "$R" "$C" "$D"               # P
q5b_check published
```

* [L1 and L2](../../ci-local/README.md) each [copy and verify](q4.py)
  the retained Q4a records in scratch, check all 2,737 verdict lines and
  reopen 24 challenges with the existing readers. The script runs
  `gofmt -l`, `go vet -p=1` and
  `go test -v -p=1 -parallel=1 -count=1 -run PATTERN` against the sorted
  six `*_test.go` files. [Exact anchored selections](verify.py) must
  report every pass with no skips. L1 covers dispatch, closure, arithmetic,
  history, both witnesses, parent bindings and the planning controls.
  Each L2 run adds both complete planning graphs at both service levels
  with and without serialization. [Reviewed comparisons](baseline.py) check
  both reviewed manifests and dispatch streams directly at their immutable
  revisions. Require the original 37 decisions, all 144 Q5b.1 input lines,
  both graphs, the planning ledger, both witness summaries, planning
  controls and history. Check 46 named cases and 34 actual enqueues
  with zero unclassified. After accepting the intact waiter the reader
  must reject the privately repriced copy at `queue-ownership dev/guest_image#1473`.
  It must also reject the seven [frozen claim changes](claims.json) with
  their exact diagnostics. Dispatch, stimuli, history, graphs, the full
  ledger and every verdict decision apart from those controls must match
  the reviewed Q5b.2 publication.
* The producer writes `generated`. Its entire inventory is hashed, then
  renamed to `relocated/bundle`. A fresh [reader](audit.py) requires the
  original path absent before and after readback. `R` reopens `B` from
  another invocation without loading a writer or calling Go. Compare
  every producer byte across `A` and `B` and all canonical reader bytes
  across `A`, `B` and `R`. The [comparison](evidence/comparison.json)
  includes both compressed and expanded SHA-256 values.
* [Packaging and publication](publication.py) use fresh private scratch.
  Published verification checks file membership, hashes, source identity,
  links, whitespace, consumers, commit subjects and scope. It recopies
  only the committed calculation and stimuli, relocates them and demands
  byte-identical fresh ledger and verdict. GitHub metadata is checked
  separately from this network-denied procedure. A reader pass never
  upgrades an incomplete obligation or an unknown capacity bound.
