# Original MSVCRT fatal-error observations

These captures use the same seven AMD64 console PEs on Windows Server 2022 and pinned Wine 8. The four fatal probes call an ordinary linker thunk for `msvcrt.dll!_amsg_exit` and contain a return of 42 immediately afterwards. An unused import control returns 42. A second pair puts a one-byte stdout write after the fatal call and exercises that write in the control. On both references the control wrote `M` and returned 42. The fatal variant produced no marker and exited 255. [PE source](../../../../fixtures/crt-amsg-exit.s) · [Fixture generator](../../../../fixtures/generate.py)

## Windows Server 2022

The original reference used Microsoft Windows Server 2022 Datacenter AMD64, build 20348, with English (United States) system MSVCRT version `7.0.20348.5756`, DLL SHA-256 `dde047f12a6b954773284e058631d9939ed1ef1d0f853d4343c320774129ab6e`. Runner image `win22` version `20261112.366.7` produced Actions artifact 14477504752, SHA-256 `d2781aae0442c28d4ea9e2ccb479f19811a28e2090403c35ea7d36b4e6e53379`. [Original Windows run](https://github.com/RecastIR/forge/actions/runs/44414787210) · [Microsoft CRT contract](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/amsg-exit)

| Argument | Status | Stderr with pipe or file redirection |
| --- | ---: | --- |
| 31 | 255 | R6031 with two explanatory lines |
| 8 | 255 | R6008 with one explanatory line |
| −1 and −2147483648 | 255 | `b"\r\nruntime error "` |
| Unused import | 42 | Empty |

The fatal PEs emit no stdout. Invalid handles and closed pipe readers also yield 255. In the attached-console cases, redirecting both streams to pipes leaves the screen unchanged. Routing both streams to the console changes the screen and cursor. The independent `CONOUT$` control writes its own marker and moves the cursor to (15, 0). The observer also calls the system DLL for IDs 0 through 256, 32767, and 2147483647.

[The historical summary](windows-observations.json) derives from the original archive. It retains the original Windows and MSVCRT version records, runner metadata, PE and observer hashes, exit DWORDs, readable-stream presence, exact fixture-owned stdout, stderr byte counts and hashes, framing, and console geometry, cursor positions, and cell hashes. Sweep arguments sharing the same observation are grouped. Its PE hashes identify the current PEs, which end through the generator's process-exit entry. Every other field records the original capture of the PEs that returned from their entry. The Windows CI job re-observes the current PEs and requires the same observations. The original archive is no longer part of the current tree. To reproduce the summary from a separately retained original archive, use `python3 -B tests/differential/reference/amsg_exit.py historical-summary PATH_TO_ARCHIVE`. The conversion checks the original archive digest and cross-checks its byte fields against the separate capture files.

## Wine 8

Debian Wine `8.0~repack-4` ran under the repository’s Linux/amd64 reference image on an aarch64 Docker Desktop engine. In detached pipe and file runs, Wine returned 255 with zero bytes on both streams. It also returned 255 with invalid handles or disconnected output pipes. When a controlling terminal was present, it displayed its own shorter `R60` plus the signed numeric argument, including for negative numbers. The terminal received that output with both guest streams redirected to separate pipes. The unused import control returned 42 with an empty terminal. [Wine 8 fatal service](https://github.com/wine-mirror/wine/blob/wine-8.0/dlls/msvcrt/exit.c) · [Wine 8 console writes](https://github.com/wine-mirror/wine/blob/wine-8.0/dlls/msvcrt/console.c)

For 31, both attached configurations produced the same 47 terminal bytes. Linux PTY output translation was disabled. The archive preserves Wine's cursor-control bytes and CRLFs.

```python
b"\r\n\x1b[?25lruntime error R60\x1b[?25h\x1b[?25l31\x1b[?25h\r\n"
```

The direct console control succeeded in both attached setups, including when the guest's own stdout and stderr pipes remained empty. In a detached run it reported the absence of a working console (status 78). The archive's `results.json` records all terminal bytes, exact guest stream bytes when readable, exit status, PE hashes and environment. The current archive was captured for the PEs that end through the generator's process-exit entry, with the current observer and Wine image ID `sha256:69c3d827cca86e63d75c40fbed7e6eea6c42c9af3488256d71fc8f85d2d01c61`. Its SHA-256 is `93effcae0cc659a457567a66501c0c831b672ca116e84a13a3cf51e38bfe9819`. Every observation equals the earlier capture of the PEs that returned from their entry, archive SHA-256 `21402d5b79e7ed2d4912a98136583faed89b1fbb02017ad3b0febd255f2acf82`. [Raw Wine captures](wine-raw.zip)

## Exact and semantic compatibility

| Check | Coverage |
| --- | --- |
| Exit code, stdout and stderr for all 261 signed inputs | The managed runtime checks each exit, empty stdout and complete Forge stderr. The reference test compares the same expectations against Windows, including exact stderr size and SHA-256 for the 243 inputs outside the reworded set. |
| Explanatory fields for IDs 2, 8, 9, 10, 16–19, 24–28, 30–34 | All 18 use explicit Forge wording. The reference test checks the header, identifier, separators, CRLF and bare LF against Windows. |
| Standalone execution | The original PEs exercise IDs 8, 31 and both negative inputs, marker and unused-import controls, exit status, stream routing and redirected handles. |
| Partial writes and invalid invocations | The managed tests check the termination result and the already-written prefix. |

The standalone checks exercise the original PEs at their preferred and a rebased guest address. The managed and standalone suites share the same Forge stderr fixture. The managed tests also exercise process isolation, descriptor lifetime, signal policy and the ordering of pending CRT stream data relative to the diagnostic. [Forge expectations](forge-stderr.json) · [Executable tests](../../../../integration/test_executable.py) · [Managed tests](../../../../unit/runtime_console_process.cpp)

Hosted Windows CI reruns the original probes and the sweep on the recorded MSVCRT identity. It checks the macOS producer's PE manifest, the observer transfer, and every observed result against the historical summary. The Windows stream observer requires a new output directory. For cases 36 and 37 it verifies the entire binary record prefix before reporting fields and retains only stream fingerprints alongside the verified records. Raw bytes stay in memory or temporary files. The aggregate is written after every comparison passes. The pinned Wine executable tests compare against the separate Wine observations exactly. [Distribution policy](../../../../../docs/licensing.md#third-party-runtime-source-and-distribution)

## Reproduce

Build the PEs from the Forge repository root with the pinned LLVM 23.1.5 tools. The generator uses `llvm-mc` for x86_64-pc-windows-msvc, `llvm-dlltool` for the import library, and `lld-link` with a console entry, `/nodefaultlib` and `/timestamp:0`. For the four direct fatal probes, the import lookup and address tables are at RVAs 0x2028 and 0x2038. Their sole import is `msvcrt.dll!_amsg_exit`. The unused control retains that import at IAT RVA 0x2040. The two marker variants additionally import `KERNEL32.dll!GetStdHandle` and `WriteFile`. The reference records the SHA-256 of every original PE and the observer. The shared observer gained abort modes after the original capture. The hosted verifier records the current observer's source and binary digests separately from the historical identity. [Observer source](../../../reference/amsg-exit/capture.c) · [Capture script](../../../reference/amsg-exit/observe.py)

```sh
make fixtures
make provision-fixtures
probe_dir=$(mktemp -d)
chmod 755 "$probe_dir"
cp build/dev/fixtures/Debug/crt-amsg-*.exe "$probe_dir/"
cp tests/differential/reference/amsg-exit/{capture.c,observe.py} "$probe_dir/"
toolchain=$(python3 -B tests/differential/fixture_images.py --id toolchain)
docker run --rm --network none --platform linux/amd64 --user "$(id -u):$(id -g)" \
  -v "$probe_dir:/probe" -w /probe \
  "$toolchain" x86_64-w64-mingw32-gcc-win32 -std=c11 -O2 -Wall -Wextra -Werror \
  -static -Wl,--no-insert-timestamp capture.c -o capture.exe
shasum -a 256 "$probe_dir"/*.exe
```

For a private raw capture, copy the probe directory onto a Windows AMD64 host with the recorded MSVCRT and run `python -B observe.py --sweep` from that directory. Use a fresh directory each time and check the PE hashes against the historical summary. The command keeps pipe and file payloads, screen cells, and exact exit observations under `raw/` with the original capture layout. Keep this directory out of commits, public logs, and distributable artifacts. The hosted `amsg_exit.py verify-windows` command runs the same observer in temporary storage and writes only the checked summary.

For the Wine capture, use the same PE directory and prepared reference image. The startup command warms the Wine prefix before timed observations. The child inherits a controlling PTY only in the two terminal scenarios. Use a fresh container name for each run.

```sh
reference=$(python3 -B tests/differential/fixture_images.py --id reference)
engine_arch=$(docker info --format '{{.Architecture}}')
container=forge-amsg-reference
docker run --name "$container" --network none --platform linux/amd64 \
  -e FORGE_REFERENCE_IMAGE="$reference" -e FORGE_DOCKER_ARCH="$engine_arch" \
  -v "$probe_dir:/probes:ro" --entrypoint /bin/sh "$reference" -c \
  'mkdir /tmp/probes && cd /tmp/probes && cp /probes/*.exe /probes/observe.py . && /usr/lib/wine/wineserver64 -p300 && /usr/lib/wine/wine64 cmd /c ver && python3 observe.py --wine /usr/lib/wine/wine64'
docker cp "$container:/tmp/probes/raw" "$probe_dir/wine-raw"
docker rm "$container"
```

Run `./tools/test-forge.sh --executable-reference` to verify the original PEs under Wine. On Apple Silicon, run `make` followed by `ctest --test-dir build/dev -C Debug -R '^(native_executable|native_console|runtime_contract)$' --output-on-failure` for the standalone comparisons and the managed-process sweep.
