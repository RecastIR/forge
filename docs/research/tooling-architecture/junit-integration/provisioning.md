# TOOL.2d.2b.1 · Provisioning and session verification

The explicit target builds and verifies a native reader from the embedded canonical selections. Python retains active gate, filter and producer authority. The combined candidate remains unqualified pending its later authority reviews and fresh evidence. [Accepted decisions](decisions.md) · [Selection review](selection.md) · [Prospective transition](transitions.json)

[Accepted D14 amendment](decisions.md#accepted-tool-d14-amendment-for-2b1) · [Responsibility matrix](boundary.md) · [Original 2b specification](https://github.com/RecastIR/forge/blob/633a533ff57ff335d38abb880dd3b5ffdaf7641c/docs/research/tooling-architecture/junit-integration/provisioning.md)

## Developer interface

Install the native official Go release declared in [tools/go.mod](../../../../tools/go.mod). Use the same physical Go installation for the life of the session. Build and consume with Python 3.12, Git, Make and the host's `file`.

```sh
export FORGE_CTEST_JUNIT_GO=/absolute/path/to/go/bin/go
export BUILD_ROOT='build'
receipt=$(make --no-print-directory tools-ctest-junit) || exit "$?"
executable=$(python3 -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["executable"]["path"])' "$receipt") || exit "$?"
./tools/build-ctest-junit.sh run --receipt "$receipt" --executable "$executable" -- \
  --policy --suite release --ctest-regex
```

The executable lives at the physical `<BUILD_ROOT>/tools/bin/ctest-junit`. The receipt lives at `<BUILD_ROOT>/tools/ctest-junit-provisioning/receipts/<session>.json`. The default root is `build`. Relative roots are resolved from the physical checkout. Paths can contain spaces. The direct shell entry point works under the same contract and emits just the absolute receipt path on success.

Each explicit build invokes the compiler, which can reuse its isolated compilation cache. The successful command substitution is the session boundary. Retain its explicit pair and use `run` for a gate or filter operation. `verify` prints the absolute executable path after checking the session. For explicit full revalidation use `./tools/build-ctest-junit.sh verify --receipt "$receipt" --executable "$executable"`. Its check ends when it returns. A caller invoking an independently verified path needs exclusive control over replacement during that gap. `run` holds a shared lock through the reader invocation and preserves its arguments, streams and status.

A missing pair at a new developer session calls for one explicit build. An invalid pair, failed rebuild or changed input is a failure of that selected session. Repair the diagnosed input and provision a new session. Use another build root when an existing destination cannot be established as a Forge reader or when working in another checkout. An earlier receipt remains applicable only if its own pair still passes verification. CI callers require the pair from their provisioning step.

## Identity and receipt schema v2

Provisioning parses the single exact toolchain directive, verifies native host and target, checks the selected Go driver before executing it and matches the installed tree to the [archive-derived identities](../../../../tools/ctest-junit-go-distributions.json). Checksums came from the [official Go release catalog](https://go.dev/dl/?mode=json&include=all). The table gives the verified archive identity, normalized extracted tree identity and driver SHA-256 separately. The normalized tree hashes the sorted JSON array of `[relative_path, any_execute_bit, file_sha256]` entries, followed by LF. The verified archives contain only regular files and directories. Directory entries, timestamps and non-execute permission bits do not contribute. To reproduce each record after checking the official archive SHA-256, run `tools/build-ctest-junit.sh archive-identity /path/to/go1.27.4.OS-ARCH.tar.gz`. Version output alone cannot establish distribution provenance.

Both Go discovery and compilation use the pinned host build settings with read-only module mode, trimpath and VCS stamping disabled. The clean environment fixes the native target, disables CGO and ignores ambient workspaces, toolchain upgrades, proxies, Go environment files and build flags. The private compiler cache is scoped by pin, target and installation-tree digest. The reader accepts standard-library imports and repository-local sources in the main module. External dependencies and replacement directives fail provisioning. Go's native `go list -deps -json` determines applicability. Any active `SFiles` in the reader or a repository-local dependency fail provisioning and full rediscovery. This [restriction](boundary.md#input-discovery-limits-and-owner-decision) applies only to the reader. Build-excluded assembly, unrelated Forge packages and assembly in the verified Go distribution are unaffected. [Provisioning implementation](../../../../tools/provision_ctest_junit.py)

| Receipt field | Required identity |
| --- | --- |
| `schema_version`, `state`, `session` | Integer `2`, string `published`, 32 lowercase hexadecimal characters matching the filename stem |
| `quick_sha256` | Null for full discovery only. Otherwise SHA-256 of compact, sorted-key Python JSON of the complete `inputs` object plus one LF, established by independent enumeration agreeing with compiler discovery before and after the build. |
| `build_root` | Absolute physical build root |
| `checkout` | Exactly `module`, `root`, `git_dir`, `device`, `inode`, `revision`. The paths are physical, device and inode are nonnegative integers, and the revision is the current full Git object ID. Dirty source identity comes from the content manifest. |
| `host`, `target` | Each has exactly `os` and `arch`, which must match the current native platform |
| `toolchain` | Exactly `version`, `go` and `distribution`. `go` is the absolute physical driver. Distribution has exactly `archive`, `archive_sha256`, `tree_sha256` and `driver_sha256`. |
| `flags` | Ordered strings `-mod=readonly`, `-trimpath`, `-buildvcs=false` |
| `inputs` | Exactly `compilation`, `selection_sha256`, `cross_language` and `provisioning`. The three manifests are sorted maps from repository-relative POSIX path to SHA-256. The selection digest matches its compilation manifest entry. |
| `executable` | Exactly `path` and `sha256` for the verified published binary |

SHA-256 values are lowercase hexadecimal strings with 64 characters. Receipt parsing rejects duplicate and unknown keys, invalid types, inconsistent paths and unsupported versions. Timing observations are separate. Applicability uses the original receipt, the current checkout and input discovery, and the digest of the current executable. Both commands verify the physical Go driver bytes without running a version probe. Explicit `verify` always repeats module and package discovery. Ordinary `run` independently enumerates and hashes the eligible source closure twice. A null guard, ambiguous layout or mismatch requires full discovery before a decision. A failed check never executes the reader. Rebuild once to move from schema 1. Replay old sessions using the original implementation and matching checkout. The initial full installation verification identifies the distribution that produced the executable. The receipt assumes a trusted checkout, compiler installation and build root.

The compilation manifest includes production inputs reported by `go list`, the automatic main-package PGO profile if present, the canonical embed and applicable module files. The cross-language manifest covers the Python loader, lift selection consumer and oracle consumer. The wider [qualification source closure](transitions.json) includes actions, caller and verification sources and controls. The private Go probe is the sole production amendment to 2s. It validates the Go embed and measures its exact bytes, which the existing regex surface cannot establish. The Python and Go selection loaders otherwise retain their reviewed contracts. The 2s footprint helper has a separate narrow amendment to account for the two explicitly changed action paths while verifying the remaining dynamic and historical sources.

## Filesystem, failure and concurrency contract

The builder carries forward the shared-scalar ownership checks, offline flags, unique sibling staging and final destination recheck. It owns its own receipt, lock, scratch and cache directories. A checkout identity in the provisioning directory prevents other worktrees from using the same root. The lock serializes writers and protects active consumers. Same-input builds can each complete with a different receipt for identical executable bytes. A later build of changed inputs in the same checkout requires a stable interval and invalidates earlier sessions when their inputs or bytes differ. [TOOL.1 builder](../../../../tools/build-shared-scalar.sh) · [Lifecycle controls](../../../../tests/integration/test_ctest_junit_provisioning.py)

The implementation assumes a stable, trusted checkout and build root on a local filesystem with reliable advisory locking and atomic same-directory rename. Separate checkouts need separate roots. A source edit racing compilation is unsupported. Comparing the manifests before and after compilation detects observed drift and provides no transactional snapshot guarantee. Uncoordinated writes during execution, hostile replacement and power-loss durability are outside the contract.

Compilation and verification finish before executable publication. Receipt publication follows executable replacement and owned staging cleanup. A failed compile or executable rename preserves the preceding output. A receipt rename failure or process termination between renames can leave a verified executable without a new usable pair. Interruption after the receipt rename can leave a complete receipt whose path was never returned. Callers take only the explicit path returned on success. Receipt discovery, per-report compilation and fallback are outside the interface. Normal exits and handled signals remove owned staging files. Abrupt termination can leave unique temporary paths for inspection. The builder does not sweep or recursively clean them.

Provisioning errors include the failed boundary and retain subprocess diagnostics on stderr. Failed commands emit no session path. A request with missing or invalid receipt data, stale input or executable bytes, or incompatible paths, checkout, toolchain or target cannot run the reader. Error exit status from provisioning or verification is 1. After verified launch, the reader owns its existing diagnostic and exit contract.

## CI boundary and 2g handoff

The [provisioning action](../../../../.github/actions/ctest-junit-provision/action.yml) is available through the optional `provision-ctest-junit` input on [native-test](../../../../.github/actions/native-test/action.yml) and [presets-quality](../../../../.github/actions/presets-quality/action.yml). Their existing callers, including the matched-host compatibility roles, leave it disabled. When explicitly exercised, the action validates a preinstalled native distribution or selects the exact release using the pinned setup action before network denial. It then builds under the native offline sandbox and emits job-local `ctest-junit-executable` and `ctest-junit-receipt` outputs on the enclosing action. Provisioning failure does not block the independent Python stages in 2b. The receipt joins the existing diagnostic artifacts when present.

**2b.1 is complete and F1 is closed.** The handoff is ready for separate 2g review. No gate or filter switch is authorized. Provision a new v2 pair after the verifier update. If the closure gains active local assembly, fail the affected operation, report the package and file, and require a supported source set before reprovisioning. A cached product or an earlier receipt cannot override the restriction.

Provision once per job and use only the successful step outputs. Do not insert a separate `verify` ahead of `run`. Revalidate under the shared lock for each operation through `run` itself. Preserve the earlier build or CTest failure without launching a reader. Do not query the compiler for a matching simple session or invoke Python policy after a failed Go launch or rejected result. The Python producer still performs its own admission. The optional hooks stay disabled here.

In 2g, opt in independently for Dev, Sanitize, Release and the corresponding matched-host roles. Pass the provision step's two paths explicitly to the gate inside the existing sandbox. Keep them in the same checkout and job, including recursive shell calls. Use the protected `run` command above after the relevant Make or CTest operation succeeds. A supplied stale or missing pair fails that gate. Keep the producer's independent Python admission, configured inventory checks and failed-report retention. Activation, required gate status and filter integration remain separate reviews.

## Validation record

See [2b.1 results and reproduction](boundary-validation.md) and [historical 2b measurements](provisioning-validation.md). Current portable evidence is Linux amd64. Combined qualification still requires native Darwin arm64 installed provenance, Rosetta rejection, physical aliases, native output inspection, atomic publication, concurrent writer and reader behavior, receipt replay, current preset registration and measured costs on the qualification host. Darwin amd64 and Linux arm64 archive identities are recorded, with native validation outstanding.
