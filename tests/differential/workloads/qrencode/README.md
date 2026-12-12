# qrencode • Windows x64 research workload

[Investigation and admission evidence](../../../../docs/research/application-workloads/a2-1/README.md)

This opt-in fixture builds the original console entry of [qrencode v4.1.1](https://github.com/fukuchi/libqrencode/tree/715e29fd4cd71b6e452ae0f4e36d917b43122ce8).
The executable name is always `qrencode.exe`. [images.json](images.json) identifies the two
private artifacts. [scenarios.json](scenarios.json) defines the sole input corpus.

## Corresponding source

The separately licensed [upstream](upstream/) directory is a verbatim extraction of the
application, all library modules and headers, build definitions, templates, notices and
release documentation. This is the complete source for this build, not a mirror of unrelated
examples, tests or upstream CI. No patches, replacement main, exported root, entry override
or source transformations are involved. The [blob and SHA-256 inventory](upstream.tsv)
is relative to that directory. To audit against a fresh checkout from the repository root:

```bash
set -euo pipefail
W=tests/differential/workloads/qrencode
src=$(mktemp -d)
git clone --depth 1 --branch v4.1.1 https://github.com/fukuchi/libqrencode.git "$src"
test "$(git -C "$src" rev-parse HEAD)" = 715e29fd4cd71b6e452ae0f4e36d917b43122ce8
tail -n +2 "$W/upstream.tsv" | while read -r path blob hash; do
  test "$(git -C "$src" rev-parse "HEAD:$path")" = "$blob"
  cmp "$src/$path" "$W/upstream/$path"
  echo "$hash  $W/upstream/$path" | sha256sum -c -
done
```

## Offline builds

Use the [fixture prerequisites](../../README.md#build-and-inspect). Provision explicitly with
`make provision-fixtures` before disconnecting. Ensure the four Python inputs copied into the
Wine image are world-readable in the Docker build context, since its runner is unprivileged.
The following runs from the Forge root on Linux x64. Choose private storage for output.

```bash
set -euo pipefail
S="$PWD/tests/differential"
W="$S/workloads/qrencode"
out=$(mktemp -d)
image=$(python3 -B "$S/fixture_images.py" --id toolchain)
echo "$image" >"$out/image.txt"
for c in Debug Release; do
  for p in 1 2; do
    docker run --pull never --rm --network none --platform linux/amd64 \
      --user "$(id -u):$(id -g)" -v "$S:/suite:ro" -v "$W:/workload:ro" \
      -v "$out:/out" "$image" sh /workload/capture.sh "$c" "/out/$c-$p"
  done
  cmp "$out/$c-1/bin/qrencode.exe" "$out/$c-2/bin/qrencode.exe"
  cmp "$out/$c-1/inputs.sha256" "$out/$c-2/inputs.sha256"
  digest=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["sha256"])' "$W/images.json" "$c")
  echo "$digest  $out/$c-1/bin/qrencode.exe" | sha256sum -c -
done
```

The [hook](target.cmake) must create the upstream subdirectory at project entry because
CMake forbids deferred subdirectory creation. It selects the fixture optimization levels
before creating targets, then applies the directory compile and link policies after fixture
setup. Build only upstream target `qrenc`. The ten C11 units use the Win32-thread compiler,
static link, zero timestamp and mapped paths. PNG, Threads and Iconv package discovery are
disabled. Upstream `WITHOUT_PNG=ON` selects its own disabled-PNG implementation.
The compiled CLI still contains other output formats. Their presence matters for recovery.

The initial warnings-as-errors builds failed. The opt-in recipe preserves diagnostics but
demotes conversion warnings on qrinput and rsecc (byte packing, structured parity and
finite field table entries). For qrenc it also demotes unused disabled-PNG parameters,
floating conversions in vector output and Release string bounds warnings in terminal
output. The CLI length conversion is bounded by the short ASCII corpus. These exceptions
are confined to upstream sources. See the retained compiler logs for every site and the
toolchain MPFR header/library warning. No general safety claim follows for other inputs.

## Supplemental observation

With the same variables and the pinned reference image, run
`python3 -B "$W/wine.py" "$out" "$out/wine"`. The adapter calls the existing
`docker_wine.execute` owner in a fresh offline container per invocation. It preserves
separate raw files and per-case identity records. Never use a host QR encoder as an oracle.
The Wine Windows environment is loader-generated from the reference image and the existing
guest allowlist. The explicit Windows block in the corpus is for future native capture.
No files, registry values, providers or interactive input are supplied to the application.

## Distribution hold

The application and library remain under [LGPL-2.1-or-later](upstream/COPYING).
Retain each file's authorship and original notices, including the Reed–Solomon attribution.
Forge's repository license does not relicense this material. The workload is isolated
from production compiler, startup and runtime sources.

[Dependency notices](notices/) preserve the Debian MinGW-w64 and GCC notices, GCC Runtime
Library Exception, GPLv3 and cross-binutils notice from the build image. The dev/common
MinGW notices were identical, as were the GCC base, Win32 and Win32 runtime notices.
In particular MinGW getopt carries NetBSD two-clause and ISC terms. Review actual linked
archive members against these terms. No Microsoft or Wine DLL is included.

* **Original Windows PEs.** Hold privately. Before distribution, review LGPL sections
  1–6, preserve license and attribution with the binaries, supply the exact corresponding
  source and build scripts, and verify recipients can modify the library and rebuild or
  relink. Retain replaceable application objects if the chosen distribution route requires
  them. Review MinGW notices and eligibility for the GCC runtime exception independently.
* **Future macOS translations.** No product was generated here. Treat each translated
  executable as a separate research artifact. Review the transformed program, linked
  startup/runtime and toolchain terms together. Preserve the translation inputs, exact
  tool versions and scripts and any object or intermediate materials needed to reproduce
  and relink a modified version. Verify applicable modification and reverse-engineering
  rights for debugging. Windows-side review alone cannot clear this artifact.

Neither class is cleared for public distribution. Keep executable, object, IR and library
outputs and raw byte dumps out of commits, PR attachments, public CI artifacts and releases.
