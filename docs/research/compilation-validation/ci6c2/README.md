# CI.6c.2 — Focused Darwin verification

**F2 passed. F3 remains blocked.** The single authorized [macOS ARM64 run](https://github.com/RecastIR/forge/actions/runs/48949373156),
attempt 1, verified the framework command correction. The scalar probe stopped
at its SDK export check before compiling or linking. The reviewed transitions
remain inactive. [Draft PR #106](https://github.com/RecastIR/forge/pull/106)
retains the failed [CI.6c allocation](../ci6c/README.md) and earlier history.
F1 is accepted and the Sanitize scheduling-gap investigation is closed.

## Scope and provenance

| Boundary | Identity |
| --- | --- |
| Reviewed PR head | `25c569da2f1ae08f1984b6cf26fb3a1abe8a6be5` |
| Reviewed proposal blob | `2f8e10abed051657ef3c4bf990b62f4a151a0541` |
| Main | `cd3a0bbe59dfc94000d8213194b713c0bbe07333` |
| Isolated diagnostic commit | `b348caadf2c19bfba0a7dd9bea45d50d38321ce3` |
| Diagnostic tree | `e5b33685f7c41d3b53d459774619008808d83006` |
| Job and runner | [150552673733](https://github.com/RecastIR/forge/actions/runs/48949373156/job/150552673733), `macos-26` |
| Host | macOS 26.7.2 build `25G332`, Darwin 25.6.0 ARM64, image `20261130.0538.1` |

The [isolated workflow](https://github.com/RecastIR/forge/blob/b348caadf2c19bfba0a7dd9bea45d50d38321ce3/.github/workflows/ci6c2-darwin-probe.yml)
contained one five-minute job at branch creation. The job verified the draft
head, main, proposal blob and unchanged tests and scalar inputs before probing.

## F2 — Framework launcher

Real CTest ran five framework invocations with CPython 3.12.10 and the
`forge-python/bin/python` venv launcher. Dev and Sanitize each exercised
the ordinary and managed command, and Release exercised the ordinary command.
The direct Python.app control also passed. In each framework invocation,
`sys.orig_argv[0]` was the framework's Python.app binary and
`sys.executable` was the configured venv launcher. The venv launcher and
`sys._base_executable` resolved to the same versioned framework launcher.
The corrected terminal digest equaled the independently configured CTest digest
after replacing only `argv[0]`. Every other argument matched exactly,
including the Sanitize flag and paths containing spaces.

A conflicting `PYTHONEXECUTABLE` was rejected by the producer before a
terminal receipt or artifact was written. A separately executed CTest command
with one altered token was rejected against the original command. The strict
reader also rejected token edits, omission, insertion, reordering and wrong
run or preset identities using actual CTest receipts. The archived raw
receipts were replayed locally with the original reader. All five failed
the same command binding. [Historical replay](evidence/historical-command.json)

The raw configured vectors, interpreter identities, argument vectors, terminal
digests and CTest JUnit are in [the diagnostic ZIP](evidence/darwin-probe.zip).

## F3 — Link controls were not reached

The probe verified the retained fixture digests, the pinned LLVM 23.1.5
binaries, Apple Clang 21.0.0 and linker 1267. It selected Xcode 26.6 build
`17F113` and macOS SDK 26.5 build `25F70`. The preprocessor probe used
`arm64-apple-macosx11.0.0` and reported `_LIBCPP_VERSION=230105`.
The archived vectors and inputs are retained on the
[diagnostic ref](https://github.com/RecastIR/forge/blob/b348caadf2c19bfba0a7dd9bea45d50d38321ce3/docs/research/compilation-validation/ci6c2/scalar-input.json).

The export precheck required at least one line containing `__atomic_`
in the resolved SDK `libc++.1.tbd` and retained an empty filtered listing.
It exited with `SDK atomic exports differ`. That listing does not establish
the SDK's complete exports or why the original link failed. The fresh
object inspection, original relink, matching-header selection and candidate
link were not reached. No scalar implementation or qualification registry
change followed.

## Evidence and local checks

The [run record](evidence/run.json) binds the original artifact ZIP and all
114 member SHA-256 identities. The ZIP matches GitHub artifact `16606181843`
at 46,290 bytes. One macOS job consumed **78 assigned seconds**, including
setup and teardown. Queue time was 3 seconds and workflow elapsed time was
83 seconds. There was no retry, Forge build, workload execution, or ordinary
qualification. Full O0/O2 observations remain required.

Local checks passed with 30 reference-runner tests, 15 process-inventory tests,
six CTest qualification-reader tests and 44 execution-observation tests.
The local CTest harness admitted six positive receipts and rejected the changed
command. All 134 reviewed source hashes and all 430 retained object identities
matched. The CI.6c archive digest and its 1,834 member checksums matched, with
the checksum manifest bringing the retained file count to 1,835. No bound
source or registry was edited. Main's advancement since the old integration
base consists of merged TOOL.2d.1 research outside the approved sources.
