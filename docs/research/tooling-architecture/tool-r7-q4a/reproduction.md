# Reproduce Q4a offline

The measured implementation is `ffc1f66f68dd176c9a8e69d71cba2203884bc8d3`, tree `c1494ce5326dcac3f76c3d21bb59a131e0eedabd`. The candidate descends directly through the experiment commits from `ffecb4dd758630e1e1a0243cd1e334fdfaa97868`, tree `71f1b5b8d2de8ddbc246a196b59651acc9ddceb9`. Use a clean checkout of the publication. The publication also includes the isolated omission controls, retained evidence and documentation. Keep historical workspaces, scratch, markers, aliases and real reservation state out of this exercise.

## Toolchain decision

The maintainer authorized the installed Homebrew Go 1.27.4 distribution for private Q4a synthetic development and offline validation only. The exact module version governs these tests. The [measured provenance](evidence/resources.json) binds the resolved driver, driver SHA-256, Darwin ARM64 target, GOROOT, local installation digest, Homebrew version, package receipt, formula and Python 3.12.16. The local fingerprint uses the repository's sorted relative names, executable bits and file digests. The sealed CTest manifest, authentication checks and producer requirements remain unchanged. This authorization confers no sealed or platform qualification.

Run from the repository root in one development slot, with no heavy allocation. Use the existing offline installation. The harness sets a clean environment with `GOTOOLCHAIN=local`, `GOWORK=off`, `GOENV=off`, `GOPROXY=off`, `GOSUMDB=off`, empty GOFLAGS and GOEXPERIMENT, CGO disabled, GOMAXPROCS 1, a 240 MiB Go memory target per process and private caches. Every command runs serially. No toolchain, dependency or fixture download is permitted.

```sh
set -eu
Q=docs/research/tooling-architecture/tool-r7-q4a
(cd "$Q" && shasum -a 256 -c SHA256SUMS)
python3.12 -I -B -S "$Q/validate.py" full
```

The first output line names a new private directory. Retain it on failure. Set `O` to that directory. The harness runs gofmt listing, vendored go vet and two instances of `go test -mod=vendor -count=1 -p=1 ./internal/hostreservation` from the tools module. TestFrozen requires Q4A_PLAN, Q4A_PYTHON and private Q4A_OUT. An ordinary unit-only run without the export environment cannot satisfy this task. The `unit` mode excludes TestFrozen. TestCapturedSnapshots runs only when the first export is available. The harness then checks the repeated and relocated evidence, runs the deliberate [adverse tests](adverse.py), and evaluates source closure. Two deliberately resealed cases, a foreign identity and a boolean version, each print a refusal for C01-clean on stderr. Both must fail with trace-identity. The commands.log file in the private directory records the positive run outputs. Read the recorded exits, not the presence of this diagnostic alone.

```sh
cmp "$O/first/manifest.json" "$Q/evidence/manifest.json"
cmp "$O/impact.json" "$Q/evidence/impact.json"
cmp "$O/controls/adverse.json" "$Q/evidence/adverse.json"
gzip -dc "$Q/evidence/verdicts.jsonl.gz" | cmp - "$O/first.jsonl"
```

The [independent plan](plan.py) expands the committed streams before the writer is considered. It binds all four factors independently. Calling its freeze command is unnecessary for verification. To reopen just the retained evidence in a new private location, use the same pinned environment and limits.

```sh
D=$(mktemp -d /private/tmp/q4a-read.XXXXXXXX)
mkdir "$D/bundle"
cp "$Q/inputs.gz" "$Q/expected.gz" "$D/bundle/"
cp "$Q/evidence/manifest.json" "$Q/evidence/traces.gz" "$Q/evidence/writer.gz" "$D/bundle/"
python3.12 -I -B -S "$Q/reader.py" verify "$D/bundle" "$D/verdicts.jsonl"
gzip -dc "$Q/evidence/verdicts.jsonl.gz" | cmp - "$D/verdicts.jsonl"
```

## Reproduce the Q4a.1 comparisons

The [case generator](plan.py) appends 33 historical delivery cases, nine local admission cases and 14 dequeue cases. Keep the intact definitions and expected outcomes fixed. Use `validate.py review` at freeze commit `d499208f98e2b5afd5af1d1f26ceac5ed2f5d169` to reproduce the expected baseline failure. That commit changes the test harness and the reconstruction of synthetic perturbations only. The original [run](evidence/prior/q4a1/resources.json), [commands](evidence/prior/q4a1/commands.txt), [export manifest](evidence/prior/q4a1/manifest.json), [observations](evidence/prior/q4a1/observations.jsonl.gz) and [comparisons](evidence/prior/q4a1/comparisons.json) retain the failure. The compressed observations hold the 61 selected trace, writer and standalone Go records in plan order. The input and expected streams are the same as this publication.

The first export is sealed before the standalone test reopens its captures in Go without consulting Python. [compare.py](compare.py) checks the capture digest, inspects the same bytes in Python and compares both answers separately to the frozen disposition and prefix boundary. It then checks the complete trace and local refusal alterations. For each new row the three-element arrays give reason, generation and head. A blank reason means the snapshot passed inspection. The full reader separately reconstructs the exact journal bytes and compares the entire stream. In the corrected full run, also compare the selected observations with the retained results.

```sh
cmp "$O/comparisons.json" "$Q/evidence/comparisons.json"
python3.12 -I -B -S "$Q/validate.py" unit
python3.12 -I -B -S "$Q/validate.py" omissions
```

Run these modes serially. The [unit](evidence/unit.json) and [omission](evidence/omission-resources.json) runs used `e6b27a1b8b3f64a70fbbafd064771a1e8ea62ac9`, tree `f94b58c9585f492858571a53931611ff78bf9f46`. The omission revision adds only the isolated controls and runner selection to the measured implementation. [omissions.py](omissions.py) verifies the original export first, then uses private Go overlays and independent Python copies. Compare its output `omissions.json` to [the retained results](evidence/omissions.json). Each replacement must match one site and produce the specified observation. A build failure cannot satisfy a semantic control.

| Run | Seconds | Peak sampled combined RSS bytes | Peak scratch bytes |
| --- | ---: | ---: | ---: |
| Frozen review, expected failure | 26.660 | 318,717,952 | 122,918,912 |
| Corrected full | 54.179 | 321,912,832 | 123,072,192 |
| Corrected unit | 17.092 | 329,203,712 | 123,051,488 |
| Isolated omissions | 39.707 | 323,960,832 | 123,117,728 |

## Accounting and interpretation

The wall limit is 1,800 seconds per run. Combined working memory is limited to 1 GiB and disposable fixture scratch to 512 MiB. The [runner](validate.py) samples its own process tree with Darwin libproc, measures private cache, output and temporary tree sizes, and reserves margins at 1,740 seconds, 768 MiB and 448 MiB. Measurements include the validation driver and offline export and replay. The report retains elapsed times, sample count, maximum summed resident bytes, parent and child high-water marks and maximum scratch bytes. Sampling can miss short peaks. The Go memory target is advisory. These measurements cannot prove hard operating system quotas. A monitoring failure stops the isolated validation command group before the direct command is reaped. No live exhaustion, detached-process or shutdown qualification was performed. Stop on a resource or coverage failure. Preserve partial output and do not silently retry.

The source assessment reconstructs the 28 archived sets and checks current bytes. It enumerates the actual application roots and compiler-selected Go and embedded inputs, the complete tools tree, unchanged direct sources and workflow selectors. Other sets retain prior membership where their declarations and inputs are unchanged. The [result](evidence/impact.json) records static applicability and projected associations. No Forge executable, sealed job, qualification suite, native build, Make lint or hosted gate was run.

## Earlier runs

The reviewed Q4a publication `e1feb234634516626ca335e2af185d79ac4ba7ea`, tree `b0343fe45fa04ec1488fb66e5d7b41e6c81380cc`, preserves the 2,681-case run measured at `4e5635e1675e79d2fc4a94b9a7bf7ce8e8c468b4`.

[The first monitor](evidence/prior/sampler.json) stopped on a disappearing compiler temporary directory. The corrected sampler tolerates only a disappearing entry in its private scratch walk. The [focused run](evidence/prior/unit.json) and [original 2,652-case experiment](evidence/prior/first.json) preceded additional controls and package-level fencing.

An [intermediate run](evidence/prior/c22.json) at `d66171cdcb0efc97e292ca0af0e92d6f5dfa2aba` stopped at C22. The [retained failing row](evidence/prior/c22.json.gz) binds input, expectation, trace and writer summary. Binding a grant to its producer and plan had changed the obligations. The mutation changed the request without rebuilding those obligations, causing an earlier decision failure. The correction rebuilds the altered history while preserving the original commitment and expected anchor-link refusal. No expectation or coverage reduction followed.

The earlier measured implementation `542cf311b7e71135fedea475ba5f4cf938fdc433` and its evidence remain at `98da3ff76801eeb5924cce02eedf2fef3ae1550b`. The second review froze eight cases at `ce4e073126eb1b299d24e1b53110e30640fec68c` before changing either implementation. [The full run at that commit](evidence/prior/review2.json) stopped at C02-released-owner-lost with an independent replay disagreement. Each new case and the two changed readback cuts were then run alone against that implementation. The [per-case outcomes](evidence/prior/review2-cases.json) record where each failed: the Go export for the witness and receipt cases, the reader for the readback and malformed-request cases. The same record lists five one-line mutants of the corrected implementation and where the suite caught each one. These runs used the same pinned offline environment and are not part of the deterministic export.
