# RTP.1a evidence and reproduction

Start with [the report](../runtime-component-sourcing-research.md). The
[candidate inventory](candidates.json) owns shortlist IDs, selection depth,
decisions and links. File-level grants/closures belong to
[leaf provenance](provenance-leaf.json) and
[table provenance](provenance-stateful.json); numerical observations and producer
commands belong to the linked evidence JSON. These research records are not a
Blueprint/provider schema or production registration mechanism.

## Inputs and environment

The Linux probes use explicit, already acquired source and toolchain paths. The
implementation pins and actual header/import dependencies are recorded in the
provenance records. They are selected reproducibility inputs, not assertions
about the latest upstream releases or supported Windows versions.

Reuse [RTP.1's pinned acquisition recipe](../runtime-provider-bootstrap/experiments.md#reproduction)
for musl, MinGW v12 and LLVM-mingw 20240619. Verify the archive digest recorded
there before executing its tools. [Probe A](leaf.md#reproduction) gives ReactOS
acquisition; [Probe B](stateful.md#reproduction) gives the v13 update checkout.
Generated binaries and upstream source trees stay beneath disposable `build/tmp`
directories and are not committed. The source checkouts used for the table
experiment must have the exact pinned commits and clean working trees. The leaf
experiment verifies every incorporated upstream file by hash, so a matching
minimal source snapshot is also usable.

The measured host is Linux x86_64 with glibc 2.41 and GCC 14.2.0. The experimental
cross-compiler is Clang 18.1.8. This is separate from Forge's LLVM 23.1.5 production
toolchain. A Darwin object cross-compile needs no SDK in this freestanding probe;
it supplies neither a Darwin link nor a native execution result.

## Replay the probes

Run from the repository root. Set these task-specific variables to existing
verified inputs. They are shell shorthand, not new repository configuration.

```sh
RTP_TOOLCHAIN=/absolute/path/to/llvm-mingw-20240619-ucrt-ubuntu-20.04-x86_64
RTP_REACTOS=/absolute/path/to/pinned-reactos
RTP_MUSL=/absolute/path/to/pinned-musl
RTP_MINGW_V12=/absolute/path/to/mingw-v12
RTP_MINGW_V13=/absolute/path/to/mingw-v13

python3 -B docs/research/runtime-component-sourcing/leaf_probe.py \
  --reactos "$RTP_REACTOS" --musl "$RTP_MUSL" \
  --toolchain "$RTP_TOOLCHAIN" \
  --output build/tmp/rtp1a/reproduce-leaf

python3 -B docs/research/runtime-component-sourcing/stateful_probe.py \
  --mingw "$RTP_MINGW_V12" --update-mingw "$RTP_MINGW_V13" \
  --toolchain "$RTP_TOOLCHAIN" \
  --output build/tmp/rtp1a/reproduce-stateful

python3 -B docs/research/runtime-component-sourcing/external_probe.py \
  --artifacts build/tmp/rtp1a/reproduce-leaf \
  --llvm-readobj "$RTP_TOOLCHAIN/bin/llvm-readobj" \
  --output build/tmp/rtp1a/reproduce-external
```

Use another new output path for each clean replay. The external walk checks its
input digests against the retained leaf receipt, verifies copied bytes, and reads
the actual PE machine/exports through LLVM. `--leaf-evidence <results.json>` can
select a newly produced leaf receipt for a deliberate producer change; that
change requires separate qualification. It does not make the new artifact an
approved provider.

The recorded successful table sanitizer runs explicitly use
`--asan-disable-leak-detection` because the earlier leak-enabled attempt emitted
a LeakSanitizer fatal error. This flag selects ASan/UBSan without LSan; it is not
a successful leak-sanitizer result. The original failed attempt remains in
[stateful-evidence.json](stateful-evidence.json), with the observed diagnostic and
no inferred root cause. On a host where LSan works, use the default command above.
Both provider source and the two host harnesses are instrumented in the sanitizer
build; glibc and guest/Darwin execution are not.

The scripts record commands and full disposable transcripts. Compact committed
evidence retains the important outputs, hashes and interpretations. Source and
artifact hashes are meaningful across clean builds with the same declared
configuration. Absolute output paths and runtime addresses are not deterministic
artifact properties.

## Observations and verification

| Check | Result and scope |
| --- | --- |
| Probe A and clean replay | Passed as an experiment; unsigned ReactOS and musl agree with the byte oracle, signed ReactOS differences are retained. Host observations and PE/ELF/Mach-O hashes match between clean outputs. |
| Probe B and clean replay | Passed for both pinned implementation revisions; ordinary/failure/lifecycle observations and provider object/PE hashes match. |
| ASan/UBSan | Passed for the provider source and both table host harnesses with LSan disabled; earlier LSan fatal attempt retained. |
| External-artifact replay | Passed; copied digests, actual machines/exports and architectural outcomes match. A mislabeled x64 file supplied under the ARM64 control name is rejected by the research input validator. This is not a production resolver test. |
| JSON, Python syntax, local links and whitespace | Checked before publication; exact final results are reported with the PR head. |
| `make format-check` | Blocked locally: `cmake` is unavailable (`make` exits 2 after command error 127). |
| `make lint` | Blocked locally: the required `build/lint` environment is not provisioned; workflow prints the exact `make provision PRESET=lint` prerequisite. |
| `make test CONFIG=Debug` | Blocked locally: `build/dev` is not provisioned; no local Forge production test pass is claimed. |

The ordinary hosted Forge workflow runs its existing Windows/Wine/macOS/quality
checks. It does **not** automatically execute these opt-in research scripts.
Report its final-head results separately from this probe coverage. A passing
ordinary Windows job is not a fresh reference receipt for the new source
components. New research reference captures, if present, identify their own
producing head, environment and run.

## Review and scope

The final diff must contain only research/report/recipe/evidence files and the
documentation links. No existing fixture expectation, executable publication
gate, production memory/state implementation, runtime service or permanent CI
configuration is changed. No upstream implementation, generated binary, runtime
DLL or raw proprietary diagnostic text is included.

Independent source/architecture review checked the main report and proposed
provider walkthrough. Its two composition issues were corrected: default choices
receive the same validation as explicit ones, including the completed ownership
composition; stateless leaf call requirements are separate from table callback
requirements. A subsequent reproducer review found the external negative outcome
was initially based on a filename. The final script now verifies the selected
receipt and observed machine/exports before describing that outcome. The negative
input validation control exercises the corrected path.

Memory and Resource Safety is discussed in the main report and each component
record. Host-only buffer/table ownership observations must not be promoted into
guest-memory, Windows ABI, callback, concurrent execution or Darwin qualification.
