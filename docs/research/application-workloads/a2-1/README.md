# A2.1 · qrencode 4.1.1 at the PE header entry

**Both reproducible Windows x64 builds reach upstream main during static
recovery. Forge rejects its option switch.** Debug stops at RVA `0x3beb` and
Release at `0x17478` with `LIFT_UNSUPPORTED_CONTROL_FLOW`. Start with the two
bounded relative dispatches. Independent checks also expose static TLS, a
C-specific entry handler and 40 uncatalogued eager imports. No production
changes, executed translations or application compatibility claim accompany
this investigation.

[Candidate review](candidates.md) · [Workload, source and redistribution hold](../../../../tests/differential/workloads/qrencode/README.md) · [Inventory](inventory.md) · [Admission](readiness.md) · [Implementation sequence](handoff.md)

## Provenance and scope

Verified Forge main `1cc33fb916ac36853261f6abcadfb2fb3136cd81` (TOOL.R1, #114).
The fixture, observer and Wine adapter are preserved in `ad2e4f74562962d7c11ada40c66969e15460bde4`.
The final Go projection is preserved in `9342ac3aeab3232d1ae9849c5cfadbf7873b97c8`.
See `producer.sha256` in the [receipt archive](evidence/receipts.tar.xz)
for the actual inputs. These commits preserve local work and do not replace
the CI.6 or A1 producers. No #112 input or workflow change was consumed.

The [provenance record](evidence/provenance.json) binds the upstream tree, source list,
license, notices, build recipe and workload manifests.
The [approved release](https://github.com/fukuchi/libqrencode/tree/715e29fd4cd71b6e452ae0f4e36d917b43122ce8)
uses upstream's PNG-disabled configuration, no pthread dependency and the
original option parser. Each configuration matched byte for byte across two
fresh offline builds plus a separate timed rebuild. The [manifest](../../../../tests/differential/workloads/qrencode/images.json)
records 578,027 Debug bytes and 483,138 Release bytes and both SHA-256 identities.
The four pair receipts and the two timed receipts retain the actual linker maps,
commands, 89 input hashes per build, 32 distinct headers and toolchain options.
Only private working storage holds the executables. No macOS product exists.

## Observations

The [scenario corpus](../../../../tests/differential/workloads/qrencode/scenarios.json)
fixes all inputs. The existing Wine 8 Docker producer completed 18 observations.
The two configurations agree byte for byte for each scenario, including stderr
and the complete recorded status. Each capture represents one process.

| Case | Operation | stdout bytes | stderr bytes | Status |
|---|---|---:|---:|---:|
| S01 | Normal QR | 1740 | 0 | 0 |
| S02 | Numeric, margin zero | 924 | 0 | 0 |
| S03 | High correction and whitespace | 1512 | 0 | 0 |
| S04 | Byte mode | 1740 | 0 | 0 |
| S05 | Empty input | 0 | 51 | 1 |
| S06 | Invalid level | 0 | 18 | 1 |
| S07 | Negative margin | 0 | 20 | 1 |
| S08 | Missing arguments | 0 | 1834 | 1 |
| S09 | Version | 65 | 0 | 0 |

The four success streams contain 29, 21, 27 and 29 CRLF-terminated rows
respectively. Compare all spaces and characters. Equal lengths do not establish
equal QR data. The capture metadata binds the actual command, PE, corpus,
stream hashes and backend. These observations establish no native Windows
or macOS results and no dynamic coverage of individual imports.

## Replay and controls

The first lines of [Debug](evidence/Debug.jsonl) and [Release](evidence/Release.jsonl)
are the original structured diagnostics, followed by profiles. The archive
contains 209 checksummed files under `build`, `analysis`, `wine`, `initial`
and `checks` plus input and host-tool identities. Reopen with Bash from the
Forge root. Use a fresh private directory.

```bash
set -euo pipefail
A=docs/research/application-workloads/a2-1
W=tests/differential/workloads/qrencode
(cd "$A/evidence" && sha256sum -c SHA256SUMS)
mkdir -p build/tmp
receipts=$(mktemp -d "$PWD/build/tmp/qr-replay-XXXXXX")
tar xJf "$A/evidence/receipts.tar.xz" -C "$receipts"
(cd "$receipts" && sha256sum -c SHA256SUMS --quiet)
sha256sum -c "$receipts/producer.sha256" --quiet
for stream in "$receipts"/wine/Debug-*.std*; do
  cmp "$stream" "${stream/Debug-/Release-}"
done
```

For new measurements, follow the [offline recipe](../../../../tests/differential/workloads/qrencode/README.md#offline-builds)
first. Keep its `out` directory. The Linux x86-64 core build follows
[A1.2's procedure](../a1-2/validation.md) with Python 3.12.14, Unicorn 2.1.4,
GCC 14, CMake 4.5.1, Ninja 1.13.2 and verified LLVM 23.1.5. Set `LLVM_CONFIG`
and put the matching bin directory and Go 1.27.4 on PATH.

```bash
core=$(mktemp -d "$PWD/build/tmp/qr-core-XXXXXX")
cmake -S . -B "$core" -G Ninja -DFORGE_BUILD_CLI=OFF \
  -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_FLAGS=-fno-rtti \
  -DPython3_EXECUTABLE="$(command -v python)" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DCMAKE_PROJECT_Forge_INCLUDE="$PWD/$A/observe.cmake"
cmake --build "$core" --target qr_observer lift_contract runtime_contract runtime_memory_qualification -j3
(cd tools && go build -mod=readonly -o "$core/qr-inventory" ./qr-inventory)
script="$PWD/$A/inspect.sh"
for c in Debug Release; do
  tree="$out/$c-1"
  (cd "$tree" && sh "$script" "$core/qr_observer" >status.txt)
  "$core/qr-inventory" "$W/images.json" "$A/tables.tsv" "$c" "$tree" "$tree/inventory.tsv"
  cmp "$tree/inventory.tsv" "$receipts/analysis/$c/inventory.tsv"
  cmp "$tree/status.txt" "$receipts/analysis/$c/status.txt"
  cmp <(head -1 "$tree/lift.err") <(head -1 "$A/evidence/$c.jsonl")
done
```

The opt-in observer follows the existing parser-free lift command test.
The Go command consumes only local files. It supplies no admission or comparison
authority. Python retains the existing inspection, Wine execution and qualification
roles under [TOOL.R1](../../tooling-architecture/tool-r1/decisions.md).
The table addresses are specific to these two hashes. The static survey joins
LLVM's disassembly to the exact image, with GNU objdump, nm and linker receipts
as separate evidence. Full byte dumps stay private.

### Checks and limitations

* Verified all 32 retained upstream blobs and SHA-256 identities. The package
  notices include the MinGW getopt terms. All three builds per configuration
  matched on every recorded input hash and PE. Repeated Go generation matched.
  Wrong configuration, mutated PE, missing MC start, unmapped table and removed
  dispatch row were refused. The first ledger classified a local Release
  `__imp_` cell by spelling. Checking the actual IAT extent corrected 34 sites.
  Four Go tests include this regression. `go test -mod=readonly ./...` from
  `tools` and `go vet ./qr-inventory` passed.
* The [CI.6 closure](../../compilation-validation/ci6c3/attempt-2/README.md)
  remains bound to its original attempts. Ran `prepare.applicability()` from
  the A1.2 preparation module in a clean detached **base** checkout to verify
  its CI.6 tree, source bindings and 459 retained contracts. The unchanged
  [A1.2a replay](../a1-2/fresh-campaign/README.md) passed its archive hashes,
  12 controls, source, Windows and product comparisons against original producer
  `cc1416f44c92030be9462cae783b0302219727fa`. No old result was reattributed.
* Ran `python -B tests/differential/qualification.py --base-ref 1cc33fb916ac36853261f6abcadfb2fb3136cd81 --format json`
  with and without `--structural-only` on the source revision. Both returned
  zero, with 32 form/observation entries, 29 unchanged active associations,
  no validation failures and no changes requiring review. Historical prerequisites
  are listed in [A1.2 validation](../a1-2/validation.md#reproduce-from-source).
  The earlier A1 preparation gate intentionally requires its exact implementation
  baseline. No claim of fresh A1 qualification on the enlarged tree is made.
* `docker-init -s -- python -B tests/differential/test_differential.py` ran 73
  tests with one skip. The local 14-test CTest selection in `checks/ctest.log`
  covered lift, runtime, memory, workspace, Windows lifecycle, fixture shape,
  coverage, qualification and style. Thirteen passed. The sandboxed
  `runtime_contract` failed the signal-policy assertion at
  `runtime_console_process.cpp:1471`. The same binary passed a separate
  `ctest --test-dir build/tmp/core -R '^runtime_contract$' --output-on-failure`
  outside the sandbox. Root cause remains unconfirmed. Both logs are retained.
* `make format-check` passed. `make lint` lacked a provisioned lint preset,
  whose managed Linux profile requires ARM64. Using `LINT_DATABASE=build/tmp/core/compile_commands.json`
  correctly failed on missing commands. Focused `clang-tidy -p build/tmp/core`
  on both research translation units completed with existing header warnings
  only. No blanket lint pass. Verbatim upstream/notice whitespace is preserved.
* The initial deferred CMake subdirectory, warnings-as-errors attempts and
  command-count capture error are superseded by the six complete builds.
  Matching only actual compile commands avoids counting source path records
  twice. The first Wine image lacked readable Python modules. Reprovisioning
  also hit local disk exhaustion. After reclaiming task-local build layers
  and using readable copies of the same inputs the pinned recipe succeeded.
  No hosted workflow, retry, native job or follow-up implementation was run.

### Local resources

Seconds and maximum RSS in KiB from GNU time. User and system CPU include
waited-for children. Maximum RSS is the largest process high-water reading,
not an aggregate live-set measurement.

| Operation | Wall | User | System | Max RSS |
|---|---:|---:|---:|---:|
| Debug timed rebuild with capture inside image | 4.04 | 2.76 | 1.97 | 35,904 |
| Release timed rebuild with capture inside image | 2.08 | 2.65 | 0.65 | 42,184 |
| Initial Linux core, command adapter and selected tests build | 84.57 | 206.55 | 26.28 | 719,724 |
| Debug LLVM and Forge inspection | 0.22 | 0.15 | 0.06 | 17,108 |
| Release LLVM and Forge inspection | 0.17 | 0.14 | 0.02 | 15,632 |
| Debug Go inventory | 0.09 | 0.06 | 0.05 | 27,396 |
| Release Go inventory | 0.06 | 0.05 | 0.02 | 25,476 |
| Wine adapter and Docker client, 18 observations | 237.66 | 1.29 | 1.63 | 27,648 |

The first two clean pairs took 11.36 and 10.75 seconds for Debug and 17.18
and 12.34 seconds for Release including Docker. Their `time.txt` files measure
client costs only. The cgroup counters are shared with other processes, so
the table uses a third build of each with GNU time mounted read-only at
`/timer` and invoked as `/timer -v -o /out/$c-cost.time sh /workload/capture.sh "$c" "/out/$c-cost"`.
No container setup or extraction is charged to those internal readings.
The core build excludes incremental survey edits. Wine client measurements
exclude daemon and container resource consumption. No per-guest peak or
performance comparison between configurations is inferred.
