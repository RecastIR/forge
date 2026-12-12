# TOOL.2d.2s · Shared CTest selections

**Historical review.** See [integrated authority and current controls](reconciliation.md) for A1.EXEC.1. Replay earlier 54-name expectations at the accepted 2b.1 revision.

The candidate starts at integrated [main after PR #111](https://github.com/RecastIR/forge/commit/cd3a0bbe59dfc94000d8213194b713c0bbe07333). The incumbent Python tuples and original generated Go lists agree there. The 54 native, seven Release, three behavior and three lift group entries were extracted from those tuples in order. The two additional native names on the separate [A1.EXEC.1 draft](https://github.com/RecastIR/forge/pull/106) are absent from this baseline.

[The four ordered arrays](../../../../tools/ctest-junit/selections.json) now own mandatory selection. Native contains the complete list, including the contiguous lift block. [Python](../../../../tests/integration/ctest_selections.py) acquires the same file once when the private module is imported and supplies the existing tuples. [Go](../../../../tools/ctest-junit/selections.go) embeds those bytes and validates them when policy, filter or evidence is first requested. Missing embedded data prevents compilation. Invalid embedded data returns status 5 with diagnostic code `selection_data` and empty stdout. Facts-only parsing also works with an invalid embed. Python resolves the file from its own module location and raises an error before emitting policy or filter output.

Both loaders check the reviewed behavior identities and order, the lift block and the proper Release subset without consulting registration or reading [the lift case inventory](../../../../tests/integration/lift-inventory.json). Python decodes bytes explicitly as UTF-8, detects duplicate decoded object keys, rejects nonstandard constants and rejects unpaired surrogate escapes after decoding string values. Go's JSON v2 decoder enforces strict JSON, UTF-8 and unique decoded keys. The shared controls exercise both readers, including a valid surrogate pair. Ordinary native or Release reordering is structurally valid and changes output order. The independent incumbent comparison detects that drift. Future name punctuation requires a fresh comparison across both regex quoting libraries and CTest.

## Portable validation

The [control driver](../junit-policy/selection_checks.py) checks the live Python tuples, exact Go and Python filters, isolated packaging, Make export and CTest discovery. Run it with Go 1.27.4 and Python 3.12 in the [reviewed offline build environment](validation.md#reviewed-commands), omitting the historical generator invocation. Use CMake/CTest 4.5.1 and the standard-library executable built from the candidate.

```sh
p=docs/research/tooling-architecture/junit-policy
d=docs/research/tooling-architecture/junit-integration
binary="$PWD/build/tools/bin/ctest-junit"
python3.12 -B "$p/selection_checks.py" --binary "$binary"
python3.12 -B "$p/compare.py" --binary "$binary" --record build/equivalence-current.json \
  --inventory-record build/inventory-current.json
python3.12 -B "$p/mutations.py" --binary "$binary" --record build/mutations-current.json \
  --inventory-record build/inventory-mutations-current.json
python3.12 -B "$d/test_probe.py" -v
```

- The offline build, full Go module tests, vet, gofmt, reader race test and bounded parser, mandatory and lift fuzz tests passed. Both languages matched all 40 independently declared selection controls. The controls rejected a weakened Python Release check and a weakened Go unknown-field check. The candidate rejected missing, misplaced or invalid selection files at the applicable build or policy boundary. Current Python shell fixtures package the loader and JSON in their original relative paths. Worker validation, nested trial evidence and all 11 integration probes passed, including positive and negative producer admission.
- Native and Release filters matched the integrated Python bytes with one terminal LF. The Release shell probe observed the escaped terminal dollar in the raw Make assignment. GNU Make export and CTest discovery selected the exact names from a disposable project based on authenticated configured names plus decoys. Auto-added fixture setup appeared separately from regex matches. Both filters matched their expected intersections in an actual runtime-only CTest configuration. Full fresh Darwin preset registration was unavailable in the portable environment.
- All 53 frozen cases, 29 parser/XML controls, 87 policy controls, 34 inventory/precedence controls, 14 original lazy controls, 29 existing mutation rejections and three retained A1.CPU.2 comparisons matched declared outcomes. The 14 lazy controls also passed with the current packaged Python owner. Comparison and mutation records matched the retained records. The inventory record differed only in executable digest and previously documented Go JSON diagnostic wording. The integer-only fixture count remains enforced by the candidate, with the incumbent results retained for replay. Historical Python uses its pinned relative source closure, including the original lift module. The temporary generator remains usable at the integrated baseline and has no role in candidate verification.
- The portable Python regressions ran on the candidate. Eight suites passed with 17 optional skips total. The coverage and qualification-evidence suites had nine and four stale-source assertion failures respectively. Both passed in full on the integrated checkout with their original expectations. The stale-source assertions expect current qualification from selected contracts whose source hashes this revision changes.

## Applicability and provisioning handoff

[The combined transition proposal](transitions.json) recomputes the union from 29 selected contracts, 29 affected forms and 109 projected source paths. It records both old and current SHA-256 for changed source identities and distinguishes evidence fixtures from projected successor bindings. The original contracts, protected associations and baseline digests remain as reviewed. The current assessment reports two changed source identities for each selected contract, `tools/native_oracles.py` and `tests/integration/lift_inventory.py`. The original unchanged-source footprint check rejects the intentionally unactivated checkout. The structural qualification report completes and exposes source drift. Historical qualification completed on both checkouts, including the original pilot evidence and support audit. No current qualification follows from historical replay.

The proposal requires a separate baseline checkout at the reviewed integrated revision. Run the unchanged-source and historical checks against that checkout. Reproduce candidate source assessment and the proposal from this checkout using the original history objects.

```sh
base=cd3a0bbe59dfc94000d8213194b713c0bbe07333
d=docs/research/tooling-architecture/junit-integration
python3.12 -B "$d/proposal.py" "$base" --baseline-checkout /path/to/integrated-forge >build/transitions.json
cmp "$d/transitions.json" build/transitions.json
python3.12 -B tests/differential/qualification.py --base-ref "$base" --structural-only --format json
python3.12 -B tests/differential/qualification.py --base-ref "$base" --format json
```

After separate 2s approval and authorization for provisioning, start 2b on this candidate branch. Use the [build-once design](integration.md#build-once) to bind the exact canonical JSON bytes and embedded inputs reported by Go, both loader identities, the unchanged module pin and the actual source manifest. The observed selection file SHA-256 is `2c8c7999ee88d49dca7010309501933ab9b43cb885481575dee161d7f1ef30a4`. The installed executable, distribution, session receipt, Darwin provisioning evidence and final gate, filter and successor identities remain unresolved.
