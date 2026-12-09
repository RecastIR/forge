# CPU.3e.1 validation and retained reference captures

This directory retains final correction validation, independent reference
captures, the exact tested local Git source and its publication relationship.
It does not replace the [original CPU.3e target evidence](../cpu3e-memory-events/README.md)
or provide a new native qualification campaign.

The published source is `d7a3210111ad47937a67504e2ee68472e9f31f3b`. It integrates
accepted HOST.1 main `bcf919aa1ada8b0bf2d7a351b4733ba2110ad061` and preserves all
CPU.3e observations. The [correction report](../cpu3e1-evidence-integrity.md)
explains stage binding, dependency scope, failure accounting and observer
succession.

## Files

| File | Meaning |
| --- | --- |
| [validation.json](validation.json) | 472 tests passed, zero skips; exact commands, environment, streams, quality/preset outcomes and source-publication relationship |
| [validation-logs.zip](validation-logs.zip) | Eleven suite logs, both local and published-source reference command outputs, structural/accounting/acceptance reports, quality diagnostics and original reference fixture bytes |
| [evidence-validation.json](evidence-validation.json) | Historical byte preservation, actual original-archive replay, sample-level REP mismatches, committed source checks and published reference outcomes |
| [reference.json](reference.json) | Public reference capture from the published source: seventeen original cases and five mutations pass |
| [reference-mismatch.json](reference-mismatch.json) | Separate declared prior-write mutation: actual reference execution exits 1 and remains failed, retaining preceding and subsequent observations |
| [producer.bundle](producer.bundle) | Exact local merge commit used by the 472-test run; required parent commits are listed below |
| [validation-tools.json](validation-tools.json) | Verified pinned LLVM 23.1.5 tool identities and official archive provenance |

The normal and deliberately mismatched reference captures have their own raw
source identities and digests. The mismatch is a testing control and cannot
qualify. No successful reference substitutes for missing native target execution.

## Source publication

Direct Git push was not authenticated in the execution environment. Publication
used the connected GitHub Git-data API. Its resulting commit identity differs
from the local Git identity, while the complete Git tree is exactly equal:

| Identity | Value |
| --- | --- |
| Tested local commit | `2181f5129dc4e49a10616432e7b5edbb9e84ec1a` |
| Published source commit | `d7a3210111ad47937a67504e2ee68472e9f31f3b` |
| Complete tree of both commits | `1b2649d3ac5a52a1f0c6437d88a0b44d531b9b6d` |
| First parent | `ef713e1cfbe7e7e7955c39bf49c854380b83bac1` |
| Second parent | `bcf919aa1ada8b0bf2d7a351b4733ba2110ad061` |

Every newly uploaded Git blob and the resulting root tree were checked against
the tested local identities. The published commit was fetched and compared with
the local tree before publication validation. The original test report retains
its actual local commit identity. The source bundle preserves that commit, so
historical source inspection does not depend on substituting current files.
The public reference CLI was subsequently executed from the published commit.

To import the local test source into a clone with the two required parents:

```sh
git fetch --no-tags origin \
  ef713e1cfbe7e7e7955c39bf49c854380b83bac1 \
  bcf919aa1ada8b0bf2d7a351b4733ba2110ad061
git bundle verify docs/research/cpu3e1-memory-events/producer.bundle
git fetch docs/research/cpu3e1-memory-events/producer.bundle \
  refs/qualifications/cpu3e1-tested-local:refs/qualifications/cpu3e1-tested-local
```

## Reproducing focused validation

Use pinned Unicorn 2.1.4 and LLVM 23.1.5. Provide the actual installed tool paths:

```sh
export FORGE_MEMORY_REFERENCE_READOBJ=/path/to/llvm-23.1.5/bin/llvm-readobj
export FORGE_TEST_OPT=/path/to/llvm-23.1.5/bin/opt
python3 -B tests/differential/test_memory_qualification.py
python3 -B tests/differential/test_memory_dependencies.py
python3 -B tests/integration/test_memory_events.py
python3 -B tests/integration/test_memory_variants.py
```

The retained `reference.json` belongs to the published source above. Pure replay
can validate its exact committed dependencies, and the reference test suite can
use it from a checkout with those same source identities:

```sh
python3 -B tests/integration/test_memory_event_reference.py \
  --capture docs/research/cpu3e1-memory-events/reference.json
```

For a later observer revision, produce a fresh capture into a different output
path instead of rewriting this file. The complete commands for fresh ordinary
and mismatch captures are in `evidence-validation.json`, and fixture bytes are
available inside `validation-logs.zip` under `reference-fixtures/`.

The full eleven-suite command list and actual results are in `validation.json`.
Structural baseline comparisons cover the reviewed head, earlier integration,
old main, first v2 producer and accepted HOST.1 main. All eighteen active
contracts are source-applicable at the published revision. Named supplemental
and absent-native acceptance controls return 2 as required.

## Historical evidence and limitations

The final audit verifies 104 original research files (16,475,776 bytes) unchanged
from the reviewed CPU.3e head. It includes the qualification design/source
catalogue; the future supplemental capture script is explicitly excluded because
this correction updates its recording/link behavior. All 1,070 original archive
payload files and 266 recorded experiment source identities were checked.

Historical v1 replay retains **34/38 baseline and 38/38 O2**, including all four
original zero-count REP ABI guard 3 outcomes. Its newly required stage facts are
reported as unavailable, never manufactured. Its current-source applicability is
changed. Historical pre-HOST.1 v2 source scope remains readable, while fresh
hosted receipts require the current complete dependency scope.

`make format-check` passes. The pinned LLVM component inventory recognizes all
HOST.1 additions. The validation-only extracted LLVM subset contains no static
libraries, so the full link-flag query returns 1 with explicit missing-library
diagnostics; no new link or build is inferred. `make lint`, `make test
CONFIG=Debug` and `make sanitize` return 2 before execution because their presets
are unprovisioned.

No complete native target capture or sanitizer-instrumented Darwin execution was
performed for these corrections. Existing native Dev/Sanitize, ordinary
Debug/Release/Wine, fresh CPU.3c v3 execution evidence and combined hosted
acceptance remain outstanding. All eighteen named requirements and existing
runner allocations remain intact.
