# A2.REC.2b.1 historical evidence replay

On December 13, 2026, the offline checks below passed from the Forge worktree
based on `827e96d753a96bbbc25a75735c802431c7b38947`. The retained
applications, binaries and observations were read as data. No hosted job or
application ran. These results preserve each earlier producer’s scope. They
supply no new qualification for the saved-import implementation.

| Record and original producer | Local result |
| --- | --- |
| [A2.1](../a2-1/README.md#replay-and-controls) at publication `137e807786a8c94cd017415fd80c4fbf3cadbdb3` | 4 top-level hashes, 209 archived files, 21 producer inputs and 10 workload provenance hashes matched. All 18 Debug/Release Wine stream pairs matched. |
| [A1.2a](../a1-2/fresh-campaign/README.md#retained-evidence-and-replay) `49004487761-1-cc1416f44c92030be9462cae783b0302219727fa` | 2 top-level hashes and 47 members matched. All 12 synthetic controls passed. Hosted summary, source, Windows and product reports matched byte for byte, including 40 retained comparisons. |
| [A2.REC.1](../a2-rec1/hosted/README.md#evidence-and-replay) `49019439309-1-eea828987befec3327db63cbe03960076b18e428` | 7 top-level hashes, 6,239 members, artifact index and result matched. The original `all_16_succeeded: false` remains. There were 14 successes and two policy skips. |
| [A2.REC.2a](../a2-rec2a/hosted/README.md#scope-and-replay) `49041155141-1-c8eb38a8771b94e9851532f9d7c9035eab4ec362` | 7 top-level hashes, 6,086 members, artifact index and result matched. All five gate reports reproduced. There were 14 successes and two policy skips. |
| [A2.CRT.1 Windows](../a2-crt1/stage1/README.md#offline-reproduction) run `49121648299`, attempt 1, artifact `16679198058` | 13 producer and 6 publication hashes matched. Replay of 36 ZIP members reproduced the result. Both mutation tests and actionlint passed. |
| [A2.CRT.1c](../a2-crt1/hosted/README.md#offline-replay) `49135161482-1-c85788f7a2f16b909932153f09c5f0c56c07cc8b` | 9 top-level hashes, 145 checksummed files plus the member manifest, 37 original ZIPs and 16 successful jobs. All five gate reports and the result matched. Each Dev and Sanitize receipt retained 4,120 exact returns and four checked faults. |

The three hosted Forge CI records each showed 19 ordinary and five managed
claims qualified and 26 negative controls passed. The A2.CRT.1c replay
retained its intentional CPU control exit 2 and prior local timeout.

[CI.6 binding checks](../a2-rec1/bindings.py) matched 134 source and 15
workload hashes, both frozen Adler PEs and nine objects at
`4229677841f8036888e3594e48a7541e592ee59c`. Eight objects still matched
the integrated base. The sole difference was the previously documented
`a1-exec1/qualification-closure.md` addition. All 459 contracts remained,
including 29 active. The earlier A1 documentation-only premise does not
cover the compiler changes here.

The separate local A2.1 commits `ad2e4f7` and `9342ac3` were unavailable in
the local object store. All 21 archived producer hashes matched both the
squashed publication and integrated base independently.

## Reproduction

Use Bash, Forge’s Python 3.12 environment (3.12.16 here), `actionlint` and a
full-history checkout with the A1.2a trigger and CI.6 producer. From the
project root, use each linked replay procedure with the scratch locations
and disposable clone substitutions below. The measured run copied local
extractions for A2.1, A1.2a and the two REC runs after checking the published
archives and matching their member manifests. Fresh extraction gives the
same inputs. Check each archive’s own SHA-256 list and, for split archives,
the concatenated digest in `archive.json` before using the members.

```bash
set -euo pipefail
umask 077
D="$PWD/docs/research/application-workloads"
H="$PWD/build/tmp/rec2b1/history"
mkdir -p "$PWD/build/tmp/rec2b1"
mkdir "$H"
for name in a1-2 a2-1 a2-rec1 a2-rec2a a2-crt1; do
  mkdir -p "$H/$name/evidence"
done
```

* For A2.1 set `receipts=$H/a2-1/evidence`. Stop after the stream comparisons.
  Compare the SHA-256 of each `git show "$revision:$path"` with
  `producer.sha256` at both revisions above. Check the workload-relative files
  in [provenance.json](../a2-1/evidence/provenance.json) against its `sha256` map.
* For A1.2a set `out=$H/a1-2/evidence`. Replace the linked worktree step with
  `git clone --shared --no-checkout "$PWD" "$H/a1-2/checkout"` and
  `git -C "$H/a1-2/checkout" switch --detach cc1416f44c92030be9462cae783b0302219727fa`.
  Run its ZIP and comparison block from that clone. Back at the project root,
  run `python3 -B "$D/a2-rec1/bindings.py" "$H/a1-2/checkout/build/inputs"`.
* Use the A2.CRT.1 Windows offline reproduction block unchanged. For the
  three hosted Forge CI records use the following after extraction into
  `$H/$name/evidence` and member verification. Only the disposable clones
  receive restored merge objects. Each starts without a build directory.

```bash
for name in a2-rec1 a2-rec2a a2-crt1; do
  d="$D/$name/hosted"
  w="$H/$name"
  repo="$w/checkout"
  git clone --shared --no-checkout "$PWD" "$repo"
  merge="$w/evidence/campaign/merge.commit"
  case "$name" in
    a2-rec1) tested=eea828987befec3327db63cbe03960076b18e428 ;;
    a2-rec2a) tested=c8eb38a8771b94e9851532f9d7c9035eab4ec362 ;;
    a2-crt1) tested=c85788f7a2f16b909932153f09c5f0c56c07cc8b
             merge="$w/evidence/github/tested-merge.commit" ;;
  esac
  test "$(git -C "$repo" hash-object -t commit -w "$merge")" = "$tested"
  git -C "$repo" switch --detach "$tested"
  test -z "$(git -C "$repo" status --porcelain)"
  test ! -e "$repo/build"
  if [[ $name == a2-crt1 ]]; then
    (cd "$repo" && python3 -B "$d/replay.py" "$w/evidence" "$w/reports")
    cmp "$d/result.json" "$w/reports/result.json"
  else
    cmp "$d/artifacts.json" "$w/evidence/campaign/verified.json"
    (cd "$repo" && python3 -B "$d/verify.py" "$w/evidence") >"$w/result.json"
    cmp "$d/result.json" "$w/result.json"
  fi
done
```
