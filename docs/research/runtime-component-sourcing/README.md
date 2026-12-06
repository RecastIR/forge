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

## Fresh Windows reference

The bounded [reference script](windows_reference.py) ran successfully in
[run 47585960386](https://github.com/RecastIR/forge/actions/runs/47585960386),
job [145880907825](https://github.com/RecastIR/forge/actions/runs/47585960386/job/145880907825),
against source head `974bdc9dc90e5314474dc10bf013d503d69b3f58`. Its temporary PR
workflow used Windows Server 2022 and Python 3.12.10. The workflow entry is removed
from the final `.github` diff; its exact [opt-in recipe](windows-reference-workflow.yml)
remains here. The capture did not alter Forge CI, reference fixtures or gates.

[windows-reference.json](windows-reference.json) retains the complete textual
receipt extracted from the job's `RTP1A_WINDOWS_JSON=` line. The uploaded artifact
is [15960123379](https://github.com/RecastIR/forge/actions/runs/47585960386/artifacts/15960123379),
with ZIP SHA-256 `d00fc8554276b37335ccb2feb28fef80885969077140c4b27d355012bd57b65f`.
Only JSON was uploaded; no proprietary DLL or implementation bytes were retained.
The script verified the actual loaded System32 module path/hash, its file version,
the resolved export RVA, the OS edition/build and the actual source head.

The script's recorded input hash is for the Windows CRLF worktree. The committed
LF source has SHA-256 `176c1f2e8e88d17f41137073b45bc01e8e1c10a1a24f5afb3ca07b4d42946a6e`;
its explicitly reconstructed CRLF form has the captured SHA-256
`72caaf5d9fcf11b8313204b8989cb7ca12df335386cb46796dcea787cf9f9bc3`.
No semantic code change or output normalization was used to reconcile them.

To compare already built Linux source variants with the retained Windows receipt:

```sh
python3 -B docs/research/runtime-component-sourcing/compare_windows.py \
  --artifacts build/tmp/rtp1a/reproduce-leaf \
  --windows-reference docs/research/runtime-component-sourcing/windows-reference.json \
  --output build/tmp/rtp1a/reproduce-windows-comparison.json
```

The [comparison receipt](windows-comparison.json) verifies the source-input vector,
the entire recorded Windows result digest and every ELF identity before loading
the source variants. Raw musl and unsigned ReactOS differ from the Windows return
values on 64,797 cases; explicitly sign-normalized results match the complete
recorded vector. This is a bounded algorithm/result finding. Faults, errno, last
error, provider Windows execution, other CRT families and Forge/Darwin integration
remain unqualified. The original local leaf receipt keeps its original stage
statuses; this new Windows receipt is separate evidence.

## Observations and verification

| Check | Result and scope |
| --- | --- |
| Probe A and clean replay | Passed as an experiment; unsigned ReactOS and musl agree with the byte oracle, signed ReactOS differences are retained. Host observations and PE/ELF/Mach-O hashes match between clean outputs. |
| Probe B and clean replay | Passed for both pinned implementation revisions; ordinary/failure/lifecycle observations and provider object/PE hashes match. |
| ASan/UBSan | Passed for the provider source and both table host harnesses with LSan disabled; earlier LSan fatal attempt retained. |
| External-artifact replay | Passed; copied digests, actual machines/exports and architectural outcomes match. A mislabeled x64 file supplied under the ARM64 control name is rejected by the research input validator. This is not a production resolver test. |
| Windows legacy `strcmp` capture and source comparison | Passed; 65,590 valid-string observations, exact system/runtime/source identity, raw result differences retained, complete sign-normalized vector agreement for musl and unsigned ReactOS. |
| JSON, Python syntax, local links and whitespace | Checked before publication; exact final results are reported with the PR head. |
| `make format-check` | Blocked locally: `cmake` is unavailable (`make` exits 2 after command error 127). |
| `make lint` | Blocked locally: the required `build/lint` environment is not provisioned; workflow prints the exact `make provision PRESET=lint` prerequisite. |
| `make test CONFIG=Debug` | Blocked locally: `build/dev` is not provisioned; no local Forge production test pass is claimed. |

The ordinary hosted Forge workflow runs its existing Windows/Wine/macOS/quality
checks. It does **not** automatically execute these opt-in research scripts.
Report its final-head results separately from this probe coverage. A passing
ordinary Windows job is not a fresh reference receipt for the new source
components. The dedicated research reference above identifies its own producing
head, environment and run. Its original script and recipe are unchanged at the
final head; the final ordinary CI run does not repeat that opt-in capture.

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
