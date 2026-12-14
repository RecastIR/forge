# Q3b.1 offline verification record

**Measured revision:** [`d57e97664733b7e38f62697f30a04ea5d1c4fb1f`](https://github.com/RecastIR/forge/commit/d57e97664733b7e38f62697f30a04ea5d1c4fb1f).

| Item | Value |
| --- | --- |
| Tree | `e1a8bf007e6bedec8b7bd4bcab3554f6e2e456e8` |
| Tools subtree | `359f57f8e59a0511464d92b31fbb1ae7f492f1ba` |
| `.github` subtree | `ad956d65625cc4ece06e0277dc24081571e15ad3` |

- **Clean tree.** Every run started from a clean working tree at that revision.
- **Frozen expectations.** [Expected observations](expected.tsv), [windows](windows.tsv) and the [boundary contract](boundary.md) were frozen in `c19826c56bf0ff730bd8b0d8285e0ded3fcd3521` before any correction. The runner refuses to start if any of those three files differs from that commit.
- **Superseded campaign.** The [Q3b campaign](../tool-r7-q3b/verification.md) at `e522ad4` is superseded. It is not repeated or recounted here. Every figure below belongs to this campaign alone.

## Results

### Selected tests

The [full log](evidence/commands.log.gz) contains two passes of **28 selected top-level tests**, with 160 passing test and subtest entries per pass. No test was skipped or failed.

| Package | New tests | What they cover |
| --- | --- | --- |
| reservedwait | `TestQ3b1Admission`, `TestQ3b1Bounded` | Admission windows and refusal of lifecycle calls at the boundary |
| cteststage | `TestQ3b1Settlement` | Handle cleanup versus settlement |
| cteststage | `TestQ3b1Routing`, `TestQ3b1Drain` | Stream routing and the drain |
| cteststage | `TestQ3b1ExpiryWitness` | The F1 witness |

### Process records

- **Records.** The [BUILD](evidence/BUILD.json) and [R7](evidence/R7.json) records contain 67 scripts:
  - 28 common scripts in each consumer;
  - two extra BUILD scenarios;
  - nine boundary controls that replace `R7-expiry`.
- **Retirement.** Nine BUILD rows and thirteen R7 rows confirm process retirement.
- **Byte-identical repeats.** [Repeated and relocated hashes](evidence/repeat.txt) match byte for byte. This covers the producer input map and the reader verdict.

### Parity with the superseded campaign

| Record | Result |
| --- | --- |
| `BUILD.json` | Byte-identical to the superseded record, SHA-256 `5d78a629…` |
| The 28 shared R7 rows | Equal after one key is removed. `Retiring` is present exactly when a process was launched. |
| `R7-expiry` | The only superseded row with no counterpart |

[Verdicts](evidence/verdicts.json) record this parity result.

### Independent replay

[reader.py](reader.py) rejected:
- every one-step deletion: 224 BUILD and 279 R7;
- 62 semantic mutations. The 27 Q3b mutations reappear, and 35 are new boundary mutations across eight boundary rows. The new mutations are of five kinds, each applied where it applies:
  - claimed retirement;
  - extended window;
  - earlier boundary;
  - late cutoff;
  - hidden refusal.

For every boundary row it checks:
- `cutoff + 5 s ≤ boundary`;
- `retirement start + budget ≤ boundary`;
- the full, capped or expired window class;
- that after the boundary there is no wait, observation or absence call, and only a release follows.

| Control | Input and frozen expectation | Observed and independently checked |
| --- | --- | --- |
| R7-no-room | Boundary 2 ms after the origin. The 5 s allowance cannot fit. | `owner_failure`, no launch, calls `open,close` only |
| R7-cutoff | Running child. Poll reaches the cutoff exactly. | Timeout, one stop, settlement and reap within the full 5 s window, retired |
| R7-early-cancel | Cancel at the first poll, boundary one hour away | Cancelled, full 5 s window, retired |
| R7-delayed | First observation returns 3 ms after the cutoff | Timeout, window capped at 4.997 s, retired |
| R7-race | Exit zero observed at the cutoff | Exit zero remains primary with `TimedOut`, retired, not eligible |
| R7-acquire | Launch crosses the cutoff but not the boundary | Timeout, window capped at 4.99899 s, retired |
| R7-acquire-expiry | Launch crosses the boundary | No lifecycle call after launch. Observation, membership, settlement and reap refused. Handle released. Unresolved. |
| R7-exhausted | Group member persists | One stop. Settlement and reap refused at the boundary. Handle released. Unresolved. |
| R7-stalled | Observation after the stop arrives after the boundary | Settlement and reap refused. Handle released. Unresolved. |

In `TestQ3b1Settlement`, each unresolved record keeps quarantine, refuses Make acknowledgement and refuses admission, with and without the run error. Released handles do not count as settlement there. The normal record releases.

### F1 witness

[witness.py](witness.py) builds a Go overlay. It restores the four changed non-test files of `reservedwait` and `cteststage` to their `e522ad4` blobs and checks their hashes. It removes the newer tests and keeps the corrected test kit and the witness test.

`TestQ3b1ExpiryWitness` drives the R7 adapter through `R7-cutoff`:

| Implementation | Exit | Result |
| --- | --- | --- |
| Corrected | 0 | Passes |
| Original | 1 | Fails with "enclosing boundary ignored", issued by the test kit when a lifecycle call reaches the boundary |

[Witness record](evidence/witness.json).

### Implementation omissions

[omissions.py](omissions.py) removed 18 checks, each in a separate disposable overlay. In every case the intact selection passed and the mutant failed for its named reason. The harness rejects a skip, build failure, panic or unrelated diagnostic.

The ten checks carried over from Q3b are:
- terminal binding;
- seal;
- final absence;
- lost authority;
- one-shot budget;
- partial files;
- drain;
- enclosing expiry;
- worker subset;
- committed inventory.

The enclosing-expiry check now targets `R7-cutoff`.

The eight new checks are:

| Check | What is removed |
| --- | --- |
| Allowance reservation | The retirement allowance is no longer reserved |
| Admission refusal | Acquisition is no longer refused |
| Bounded lifecycle | Calls at the boundary are no longer refused |
| Cutoff transition | The transition at the cutoff |
| Quarantine | Settlement in the quarantine decision |
| Acknowledgement | Settlement in the acknowledgement decision |
| Registration acknowledgement | The registration-only acknowledgement guard |
| Routing | Routing of the full registration listing |

[Overlay hashes and logs](evidence/omissions.json).

### Native workflow reconciliation (F2)

[inventory.py](inventory.py) reads Go test declarations, build constraints and file-name platforms from Git blobs. It also reads the workflow's `go -C … test|vet` selections at three revisions. The runner tags are `darwin`, `arm64` and `unix`.

| Revision | Darwin tests selected | Missing |
| --- | ---: | --- |
| Base `482f269` | 68 | — |
| Extraction `700b679` | 66 | The five relocated observer tests (negative control) |
| Measured | 76 | None |

- **Relocated tests.** `TestObserveAmbiguity`, `TestObserveDarwinInvalidMembership`, `TestObserveDarwinParity`, `TestObserveImmediate` and `TestObserveStopped` moved to `tools/internal/reservedwait`.
- **Vet coverage.** Every test is also vetted.
- **Linux-only test.** `TestObserveLinuxVisibility` does not apply to the runner.
- **Toolchain cross-check.** `go test -list .` lists the same 76 names.
- **Structural check.** It requires that the workflow diff only adds 25 lines: the path filter first, then two capture steps with failure propagation after the research vet step.
- **Unchanged settings.** Triggers, branches, manual dispatch, read-only contents, the `macos-26` runner, the 20-minute timeout, the Go 1.27.4 pin, `GOTOOLCHAIN=local` and concurrency are unchanged.

[Reconciliation record](evidence/inventory.json).

Static workflow checks outside the runner:
- **YAML lint.** Local yamllint 1.38.0 reported the same finding classes before and after the change, plus two new line-length entries at 100 characters. The longest existing line is 126.
- **Shell syntax.** `bash -n` accepted all ten run blocks.
- **Not executed.** The workflow was neither dispatched nor run.

### History and source impact

- **History.** The [original history.py](../tool-r7-q3b/history.py) ran unchanged. Its [result](evidence/history.json) is byte-identical to the superseded result.
- **Source impact.** [impact.py](impact.py) imports the original reconstruction unchanged and adds the `.github` delta. See [impact](impact.md) and [provenance](provenance.md).

## Commands, selection and limits

### Authorization

The maintainer authorized reuse of the Q3b-only offline environment for this campaign:
- Homebrew Go 1.27.4 matching the module toolchain directive;
- language version 1.27;
- the existing Python 3.12.16 standard library;
- the same resource limits.

That authorization covers this campaign only. The toolchain fingerprints in [resources](evidence/resources.json) equal the superseded campaign's.

### Runs

Each mode was run serially from the repository root:

```bash
/opt/homebrew/bin/python3.12 -I -B -S docs/research/tooling-architecture/tool-r7-q3b1/verify.py unit
```

```bash
/opt/homebrew/bin/python3.12 -I -B -S docs/research/tooling-architecture/tool-r7-q3b1/verify.py full
```

```bash
/opt/homebrew/bin/python3.12 -I -B -S docs/research/tooling-architecture/tool-r7-q3b1/verify.py omissions
```

`format` mode was not run because it rewrites sources. `gofmt -l` ran in every mode and reported nothing.

The [runner](verify.py) inherits the Q3b environment unchanged:
- a fresh private `/private/tmp` directory with separate home, temporary, Go path and cache directories;
- a local toolchain, with workspace and Go configuration off;
- proxy, checksum service and telemetry off;
- CGO disabled, `GOMAXPROCS=1` and `GOMEMLIMIT=240MiB`;
- vendored modules, `-count=1 -p=1 -parallel=1 -buildvcs=false` and anchored allowlists.

There was no download, dependency installation or persistent configuration change. The command vectors and exits are in these records:
- [unit](evidence/unit-resources.json);
- [full](evidence/resources.json);
- [omissions](evidence/omission-resources.json).

Every step exited zero.

### Resources

Sampling, stop margins and maxima are the same as in Q3b:
- maxima of 1,800 seconds, 1 GiB combined RSS and 512 MiB scratch;
- sampled roughly every 20 ms;
- short peaks can escape sampling.

| Run | Seconds | Peak combined resident bytes | Peak scratch bytes |
| --- | ---: | ---: | ---: |
| Unit | 25.004 | 323,715,072 | 185,628,224 |
| Full, including repeat, relocation, history, impact and reconciliation | 32.635 | 328,466,432 | 182,169,856 |
| Omissions: 18 paired overlays and the F1 witness | 42.815 | 341,671,936 | 173,435,872 |

### Not run

- live observers;
- native or hosted workflows;
- Make, CTest or sealed bootstrap;
- the worker or guest;
- application suites;
- race and sanitizer campaigns;
- tool-discovery tests;
- whole package suites.

During development only, `go test -race -count=50` covered the routing, drain and stream tests in `cteststage`. That run is not part of this campaign's evidence.

## Development failures

Q3b.1 development failed four times before the measured revision. These were terminal observations, recorded here. Their raw output was not saved to files, and none of these runs is counted above.

1. `go vet` rejected an existing `owner_test.go` call to `waitForOutcome` after its parameter was removed. The call was updated to the new signature without changing the assertion.
2. The first `TestQ3b1Routing` expectation assumed that a nonzero listing is unsettled. The implementation, unchanged from Q3b, settles a completed nonzero listing and fails it only by status. The test now asserts that status.
3. The first `inventory.py` keyed tests by name alone and took the "before" selection from the wrong revision. It was rewritten to key by package and name and to use the base selection.
4. `reader.py` parity raised `KeyError` on rows that never launched. It now requires `Retiring` to be present exactly when a process exists.

## Publication boundary

The publication commit follows the measured revision and adds only the following:
- this directory's documents;
- `evidence/`;
- `SHA256SUMS`;
- the [roadmap](../roadmap.md) entry.

Before and after committing, these checks passed:
- `git diff --name-only d57e976 HEAD` names no path under `tools/` or `.github/`, no verifier script and no frozen expectation file;
- `git diff 700b679 HEAD -- docs/research/tooling-architecture/tool-r7-q3b` is empty;
- `shasum -a 256 -c SHA256SUMS` passes in both bundles.
