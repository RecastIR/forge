# PATCH.0 validation and review record

This record accompanies the [architecture report](binary-modification-preservation.md).
Research baseline: `800a1d745473c676c4ab978b728bf84ac67e60b2`.
Committed experiment producer: `b6b73f563a9b8921a256526b09217b259a3f64ba`.
Inspection and execution date: December 8, 2026.

## Scope and invariants

All changes are research documents, original synthetic fixtures, an opt-in Go
experiment producer/verifier and retained evidence. The production compiler,
runtime, build configuration, workflows, public schemas and CPU support
associations are unchanged. No upstream implementation code, commercial binary,
game asset or proprietary runtime is included. The retained C executable and
synthetic PE files were produced from independently authored fixtures.

The evidence separates offline PE modification, host-native C explicit-state
observations, executable architecture models and unavailable Windows/Forge/Darwin
integration. Existing BUILD and CPU evidence authorities are unchanged.

## Commands and results

The Go commands ran from `docs/research/binary-modification` with:

```sh
export GO111MODULE=off
export GOTOOLCHAIN=local
export GOPROXY=off
export GOSUMDB=off
PATCH0_GO=/workspace/scratch/70f382e54468/toolchains/go/bin/go
```

That path identifies the actually installed Go 1.27.4 used for this capture;
another machine must supply its own executable path for that toolchain. No
dependency downloads occur. Reproduction instructions are in the
[experiment README](binary-modification/README.md).

| Check | Result and evidence |
| --- | --- |
| `"$PATCH0_GO" run . capture -out evidence/linux-x86_64-v1 -go "$PATCH0_GO"` | **Passed.** Eight retained commands completed with exit status 0; original/derived PE, native executable, raw observations, source archive and blocked-lane inventory retained in the [capture](binary-modification/evidence/linux-x86_64-v1/receipt.json). |
| `"$PATCH0_GO" run . verify -out evidence/linux-x86_64-v1` | **Passed**, including a separate independent replay. Verification reconstructs byte changes, target decisions, model traces and native observer results; it does not execute the retained binary. |
| `"$PATCH0_GO" test -count=1 -v .` | **Passed:** 7 top-level tests and 11 retained-evidence mutation subtests, no skips. Independent review also ran `test -v .` successfully. |
| `"$PATCH0_GO" vet .` | **Passed.** Go source was formatted with the same toolchain's `gofmt`. |
| Recorded `gcc -std=c11 -O2 -Wall -Wextra -Werror -pedantic ... -o ...` | **Passed.** Exact paths/arguments, compiler identity, stdout/stderr, generated executable identity and execution observation are in the receipt. |
| `git diff --check` / staged equivalent | **Passed.** Final publication also checks the complete change against the baseline. |
| Local Markdown reference and heading-anchor validation | **Passed.** Checked relative document/source destinations and local heading anchors in the new reports and experiment instructions. |
| Upstream source register verification | **Passed.** All 36 inspected file SHA-256 digests and sizes matched their pinned checkouts; 33 immutable source-file links, including cited line ranges, were checked. No upstream execution is claimed. |
| Existing `evidence_revisions.History` / `compare` | **Passed.** The shared historical mechanism independently read all 7 producer files from recorded Git objects, matched archive bytes/digests/sizes, checked baseline ancestry and reported source applicability `unchanged` at HEAD. This is historical/source binding, not native qualification. |
| `git bundle verify docs/research/binary-modification/producer.bundle` | **Passed.** Retains exact producer `b6b73f5` with baseline `800a1d7` as prerequisite. Fresh checkouts import this history before evidence replay; API publication uses a different outer commit identity. |
| Fresh clone of published branch history, bundle import and retained replay | **Passed.** A `--no-local --single-branch` clone initially lacked producer `b6b73f5`. Importing the bundle by absolute path supplied the exact objects, and the retained Go verifier passed. |
| `make format-check` from repository root | **Unavailable / exit 2.** Exact failure: `make: cmake: No such file or directory`, followed by Makefile line 15 error 127. No production C++ source is changed. This is not reported as a format pass. |
| `make lint` from repository root | **Unavailable / exit 2.** Workflow requested `make provision PRESET=lint BUILD_DIR=/workspace/scratch/2a961974d331/forge/build/lint` first. The required provisioned lint toolchain/database is absent; no lint result is claimed. |
| Production CTest / native macOS checks | **Not run.** Production code is unchanged and the pinned native build environment is absent. The isolated research tests above are the applicable executable checks available locally. |

The initial producer-development run visibly skipped the retained-evidence test
before a capture existed. The final run and independent replay include it and
have **no skips**. No failed or incomplete capture was promoted to success.

GCC's exact retained `--version` stdout ends with a blank line. A capture-specific
`.gitattributes` entry exempts that one raw file from Git's `blank-at-eof` warning;
the capture and its digest were not rewritten to satisfy a prose formatting
rule. Other whitespace checks remain enabled.

The first fresh-clone replay exposed a documentation error: `git fetch
producer.bundle` did not resolve the bundle from the nested experiment directory
and exited 128. The instructions now use `git fetch "$PWD/producer.bundle" ...`.
The corrected import and retained replay passed; no producer or observation was
changed. This failed setup attempt is distinct from the successful experiment
capture.

The additional shared-mechanism corroboration uses the existing API directly;
no new history helper or ledger is introduced. Import the retained producer as
described in the experiment README, then run from the repository root:

```sh
PYTHONPATH=docs/research python3 -B - <<'PY'
from pathlib import Path
import json
from evidence_revisions import History, Observation, compare, sha256

root = Path.cwd()
folder = root / 'docs/research/binary-modification/evidence/linux-x86_64-v1'
receipt = json.loads((folder / 'receipt.json').read_text())
history = History(root)
assert history.is_ancestor(receipt['baseline'], receipt['producer_commit'])
files = {}
for name, identity in receipt['producer_files'].items():
    path = 'docs/research/binary-modification/' + name
    raw = history.read(receipt['producer_commit'], path)
    assert len(raw) == identity['size']
    assert sha256(raw) == identity['sha256']
    assert raw == (folder / 'producer' / name).read_bytes()
    files[path] = identity['sha256']
result = compare(history, Observation('PATCH.0 bounded experiment producer',
    receipt['producer_commit'], files=files), 'HEAD')
print(result)
PY
```

Missing Git objects remain missing history; fetch the named revision instead of
substituting current source. Later applicability changes do not invalidate the
historical capture or constitute requalification.

## Independent review and corrections

The contract assessment and ecosystem assessment were prepared independently of
the main report. Additional read-only reviews checked the main architectural
claims and the experiment implementation/retained evidence. These are independent
agent reviews, not a claim of external maintainer approval.

| Finding | Correction and verification |
| --- | --- |
| A rehashed transformation description could contradict the actual byte edit while remaining internally digest-consistent | Bind exact transformation text to the original digest, offset 513, expected `28` and replacement `2a`; a rehashed contradictory-description control now rejects. |
| An empty command argument vector could be indexed before validation | Validate nonempty command arguments before constructing expected invocations; retained-evidence empty-argument control rejects without panic. |
| A rehashed garbage wrong-version fixture could still produce the expected identity rejection | Bind every retained target variant to the independently authored producer fixture, preserving the valid-PE/same-code wrong-version control; malformed-variant mutation rejects. |
| The initial coherence illustration selected outcomes from scenario labels | Replace it with an actual byte/identity-based policy function. Controls vary names, requested bytes and compiled identity to establish that the modeled decision depends on inputs. |
| E1's initial direct derived-byte edit relied on separate E2 rejection examples | Add an explicit fixture-only transformation operation with digest and expected-byte guards; retain wrong-version and unexpected-byte rejections with no published result or source mutation. |

All corrections preceded the committed producer and final capture. No failed
production integration is hidden behind those model checks. The final independent
review read the raw native rows, exact PE difference, target outcomes and all five
unavailable lanes, then reran the retained verifier and complete test suite.

## Memory and resource safety

The research-only Go transformations own cloned candidate byte slices; original
fixtures remain unchanged on successful and failed transformations. Composition
publishes only a completed candidate or the original model result. The tests
exercise late failure, invalid bounds, overlap and source preservation. This is
an in-memory transaction model, not production filesystem atomicity.

The original C probe owns one stack-local explicit state record per case. The
selected function borrows it synchronously and retains no pointer or resource;
invalid signature selection never invokes the function. Exact memory-cell and
guard observations are checked by the separate Go oracle. Modeled RBX, RSP and
flags are ordinary struct fields, not physical register captures or Forge's ABI.

The collector owns its fresh evidence directory, generated fixture files and
bounded subprocesses. Verification reads retained artifacts and Git objects; it
does not load an extension or execute retained native code. No sanitizer run was
performed, and no production memory/runtime component was instrumented or
exercised by these probes.

## Remaining limits and implementation handoff

The five unavailable lanes remain explicit: original and derived Forge
admission/lifting; original Windows execution; and unmodified/modified translated
macOS ARM64 execution. These are prerequisites for downstream production
qualification, not successes of PATCH.0.

G10's incomplete executable-code sealing outside PE-entry admission remains
unfixed and prominently documented. Runtime detours/ASI loading, general guest
DLL execution, structural rewriting, function substitution, native extension
isolation and incremental compilation remain downstream capabilities. The
[decision register and roadmap](binary-modification-preservation.md#14-proposed-decisions-and-unresolved-questions)
assign their owners and evidence gates without changing current admission.
