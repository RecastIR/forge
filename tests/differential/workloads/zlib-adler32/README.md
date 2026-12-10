# A1 fixed-buffer Adler-32 workload

This experimental Windows x64 fixture builds the unmodified zlib 1.3.1 `adler32_z` and one Forge-owned driver. The [A1.1 inventory](../../../../docs/research/application-workloads/a1-1/README.md) identifies the resulting binaries, capabilities and open qualification work.

## Inputs

The [upstream manifest](upstream.json) records the Git blobs and SHA-256 of the files retained from [madler/zlib](https://github.com/madler/zlib/tree/51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf). The upstream directory contains original bytes including the [zlib license](upstream/LICENSE). The driver, corpus and target definition are Forge-owned. Acquire into a disposable directory to audit the copy:

```sh
set -eu
scratch="$(mktemp -d)"
workload="$(pwd)/tests/differential/workloads/zlib-adler32"
git clone --depth 1 --branch v1.3.1 https://github.com/madler/zlib.git "$scratch/zlib"
test "$(git -C "$scratch/zlib" rev-parse HEAD)" = 51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf
for f in adler32.c zutil.h zlib.h zconf.h LICENSE; do
    cmp "$scratch/zlib/$f" "$workload/upstream/$f" || exit 1
    git -C "$scratch/zlib" ls-tree HEAD "$f"
done
```

The actual three translation units consumed 40 distinct source/header paths in both configurations. Four of them are upstream. The remaining compiler inputs include the two driver translation units, their header and MinGW/GCC headers. The per-object Ninja dependencies and file hashes are in the receipts. The build uses the upstream `zconf.h` from the commit. No generated zlib configuration is needed.

## Rebuild

From the Forge root, use the repository's prepared fixture image and a new directory under the ignored build root. Explicit provisioning, if needed, is described in the [fixture guide](../../README.md#build-and-inspect). The build itself is offline.

```sh
set -eu
suite="$(pwd)/tests/differential"
workload="$suite/workloads/zlib-adler32"
mkdir -p build/tmp
output="$(mktemp -d "$(pwd)/build/tmp/a1-XXXXXX")"
image="$(python3 -B "$suite/fixture_images.py" --id toolchain)"
for config in Debug Release; do
    for pass in 1 2; do
        docker run --pull never --rm --network none --platform linux/amd64 \
          --user "$(id -u):$(id -g)" -v "$suite:/suite:ro" -v "$workload:/a1:ro" \
          -v "$output:/out" "$image" sh /a1/capture.sh "$config" "/out/$config-$pass"
    done
    cmp "$output/$config-1/bin/a1_adler32.exe" "$output/$config-2/bin/a1_adler32.exe"
done
python3 -B "$workload/corpus.py" | cmp - "$workload/corpus.json"
```

The opt-in CMake hook appends a single excluded target inside the existing fixture project after its directory policies are set. The original amd64 C11 compiler, native optimizer defaults, mapped source/build paths, static link and zero COFF timestamp apply. The workload records a map, verbose invocations and an additional stable source prefix. The only diagnostic exception is `-Wno-error=sign-conversion` on the original upstream translation unit. GCC reports two conversions in `adler32_combine_`, where the nonnegative signed length is reduced by unsigned `BASE`. The initial unmodified-policy failure and the subsequent warnings are retained. No upstream bytes or optimization settings were changed.

## Invocation and observation

The exported `a1_adler32_case(uint32_t case_id, A1Workspace *workspace)` borrows one valid, four-byte-aligned, initialized writable guest workspace for the entire call. The caller selects an immutable case-table row by ID. The root issues at least one upstream call, including for length zero. Each subsequent chunk starts at the previous end and receives the previous 32-bit checksum. The driver returns 0 and writes status 0 on completion. An out-of-range ID returns 1 and stores status 1 and checksum 0 without touching the payload or guards. A valid workspace pointer is required on both paths.

| Workspace byte offsets | Initialization and observation |
| --- | --- |
| 0–3, 4–7 | Little-endian 32-bit status and checksum, both initialized to `0xffffffff` |
| 8–39 | Leading guard, 32 bytes of `a5` |
| 40–11150 | Fixed 11,111-byte payload. Fill the used prefix from the case pattern. Initialize the suffix to `cc`. |
| 11151–11182 | Trailing guard, 32 bytes of `5a` |
| 11183 | Explicit alignment byte initialized to `cc`, outside the wire record |

The Windows process owns one static workspace and resets it before every case. It switches stdout to binary mode and writes ten records in ID order. Each record has exactly **11,195 bytes**. Bytes 0–3 are ASCII `A1V1`. At offsets 4, 8, 12 and 16 are the little-endian 32-bit case ID, returned status, stored status and checksum. From offset 20 follow the leading guard, whole payload and trailing guard, in that order. Scalars are serialized explicitly. Process exit 0 means all records and the final flush succeeded, 1 signals a driver rejection, and 2 signals an observer/output error. A short write or missing record invalidates the capture even when earlier records are complete.

[Corpus receipts](corpus.json) give case order, exact lengths, seeds, chunk boundaries, rationale, full checksums and byte hashes. [The byte generator](corpus.py) is the compact exact representation of the frozen inputs. Incremental starts at zero, alternating starts at `aa`, and the random pattern takes the low byte after each unsigned xorshift32 update (13, 17, 5) from `13579bdf`. Reset the generator for each case. The two long cases share the valid seed `024d0127` from the ASCII prefix `abc`. The oracle cross-checks chunked library checksums against a closed-form sum using unbounded integers. Its expected stream digest is a construction-time check. A1.2 requires actual captures on both platforms.
