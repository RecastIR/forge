# Multi-image reference fixture qualification (RTP.4a.0)

## Status and scope

**Status.** RTP.4a.0, reference-only qualification. This task authors the first multi-image fixture, the `provider-pair` composition that the [runtime provider architecture](../runtime-provider-architecture.md#the-first-additional-image) proposes for RTP.4a, and captures independent Windows and Wine references for it. It changes no compiler, runtime, CLI, ABI, admission or publication behavior. Forge does not translate the composition, and nothing here establishes Forge support for it.

Audited `main`: [`d291a0a20f0a46abf77f4e060b669fd4cf5c6b67`](https://github.com/RecastIR/forge/commit/d291a0a20f0a46abf77f4e060b669fd4cf5c6b67), RTP.3 (#52). The capture revision, run and artifacts are recorded in [`capture.json`](multi-image-reference-qualification/capture.json).

**Result in brief.**

- The fixture builds reproducibly. The hosted macOS ARM64 producer and an independent Linux x86_64 rebuild with the same LLVM 23.1.5 release produced byte-identical files.
- Its PE shape matches the contract. The provider holds one genuine `DIR64` relocation at `provider_total_ref`, whose file value is the preferred-base address of `provider_total`. Both images prefer `0x140000000`, and the application cannot be relocated.
- **Windows Server 2022** (build 20348.5870) and **pinned Wine 8.0** each loaded the provider away from its preferred base and ran the original entry to exit 42. In every run, five independent observations of the provider base agree: two import slots, the relocated pointer, a RIP-relative address and the loader's own record.
- Both decoy controls executed and exited 10 and 11 on both backends, before anything was written through the decoy.
- The three structural controls never wrote an observation on either backend. Windows ended each one in the loader, before its initial debugger breakpoint, with a distinct status. Wine differs for the missing export: it bound the import to a stub, ran the entry and ended at the stub with `0x80000100`.
- Forge still rejects translation. The application fails at its first cross-image call with `LIFT_UNSUPPORTED_CONTROL_FLOW`. The DLL fails with `ENTRY_DLL` as a function and `ENTRY_INVALID_START` as an executable. Nothing is published, and an existing output survives.

The reference qualification is **complete** for the specified contract. It is not Forge support.

**Validation follow-up.** A review found three ways the original harness and validator could pass invalid evidence. All three are closed, and a fresh Windows and Wine capture of the same fixture bytes under the corrected harness is retained separately. The original receipts are unchanged. Claims from four of their Wine runs cannot be replayed from the retained bytes and remain recorded observations. The fresh capture reproduces every outcome, and all of its claims replay. A second review found that the harness still accepted a loader run that contradicted its plain run. That is closed too, and a second fresh capture is retained. [Validation follow-up](#validation-follow-up) · [Second follow-up](#second-follow-up-complete-validation-of-each-run)

## The fixture

| File | Source | Role |
| --- | --- | --- |
| `provider-app.exe` | [`provider-app.s`](../../tests/fixtures/provider-app.s) | AMD64 console EXE. Fixed base `0x140000000`, relocations stripped, no ASLR. Imports `provider_add`, `provider_ref`, `provider_self` and the data object `provider_total` by name from `ForgeProvider.dll`, and `ExitProcess`, `GetStdHandle` and `WriteFile` from `KERNEL32.dll`. No CRT, TLS, exception handler or dynamic lookup. |
| `ForgeProvider.dll` | [`provider.s`](../../tests/fixtures/provider.s) | AMD64 DLL with the same preferred base, relocations kept and no ASLR. No entry point, imports, TLS, callbacks, forwarders or ordinal-only exports. |
| `provider-decoy-pointer.dll` | `provider.s`, `decoy_pointer = 1` | `provider_total_ref` names a private writable object. |
| `provider-decoy-self.dll` | `provider.s`, `decoy_self = 1` | `provider_self` returns another valid provider function. |
| `provider-missing-export.dll` | `provider.s` | `provider_ref` is not exported. |
| `provider-fixed.dll` | `provider.s`, linked `/fixed` | Relocations stripped at the conflicting base. |
| `provider-arm64.dll` | [`provider-arm64.s`](../../tests/fixtures/provider-arm64.s) | ARM64 machine, same exports and `DIR64` pointer. |

All sources are original Forge material under the project license. The [generator](../../tests/fixtures/generate.py) builds them with the pinned LLVM 23.1.5 `llvm-mc` and `lld-link` and `/timestamp:0`. Every control is linked under the name `ForgeProvider.dll`, because `lld-link` names the export directory after the output file, and then copied to its control name. [Build recipe](../../tests/fixtures/provider_pair.py)

### Provider contract

| Export | Kind | Implementation |
| --- | --- | --- |
| `provider_total` | Data | A writable DWORD in `.data`. One storage location. |
| `provider_add(value)` | Function | `mov rax, [rip + provider_total_ref]`, `add [rax], ecx`, `mov eax, [rax]`, `ret`. The update goes through the stored pointer. |
| `provider_ref()` | Function | Returns the value loaded from `provider_total_ref`. |
| `provider_self()` | Function | `lea rax, [rip + provider_add]`, `ret`. |

`provider_total_ref` is an unexported, initialized eight-byte pointer in `.data`. Its file value is the preferred-base address of `provider_total`, so it carries the provider's only `IMAGE_REL_BASED_DIR64` relocation. All three functions are Windows x64 leaves. They change no nonvolatile register and do not move RSP, so they need no unwind records.

### Application contract

The original entry reads the `provider_total` import slot, calls `provider_ref`, reads the `provider_add` import slot and calls `provider_self`. It writes one address line and only then compares the relocated pointer with the data slot and `provider_self` with the function slot. Nothing is stored before both comparisons pass. It then stores 40 through the data slot, calls `provider_add(2)`, reads `provider_total` through the data slot, writes one storage line, checks the sum and then the read, and exits through `ExitProcess`.

```text
provider-pair/1 app=<16 hex> total=<16 hex> ref=<16 hex> add=<16 hex> self=<16 hex>
provider-pair/1 sum=<8 hex> read=<8 hex>
```

`app` is the RIP-relative address of `entry`. `total` and `add` are the import slot values. `ref` and `self` are the provider's results. Each check decides the exit status only after its observations are written, so a failing control still leaves them.

| Exit status | Meaning |
| --- | --- |
| 42 | Every check passed. |
| 10 | `provider_ref()` differs from the imported `provider_total` address. |
| 11 | `provider_self()` differs from the imported `provider_add` address. |
| 12 | `provider_add(2)` did not return 42. |
| 13 | The read of `provider_total` after `provider_add` is not 42. |
| 20 | An observation line could not be written completely. |

The specified sequence numbers its steps 1 to 11. The fixture performs them in that order. The one refinement is that step 5's report precedes the exit decisions of steps 2 and 4, and the storage line precedes those of steps 8 and 10.

## Structural findings

The generator checks every structural property with `llvm-readobj` and fails if a toolchain change breaks one. It reads raw bytes only at offsets that the oracle's section table supplies and never consults Forge's PE reader. The `provider_pair_shape` CTest confirms that the oracle rejects each deliberate defect: a changed pointer, a `HIGHLOW` relocation, a moved provider base, an entry point, ASLR, a RIP-relative `lea` in place of the pointer load, application relocations, and each control swapped with the positive provider. [Shape oracle](../../tests/fixtures/provider_pair.py) · [Sensitivity tests](../../tests/integration/test_provider_pair.py)

| Property | Oracle finding |
| --- | --- |
| Application | AMD64 PE32+ console EXE. Entry RVA `0x1000` in executable `.text`. `IMAGE_FILE_RELOCS_STRIPPED`, no `DYNAMIC_BASE`, no base-relocation directory. Preferred base `0x140000000`, `SizeOfImage` `0x5000`. Sections `.text`, `.rdata`, `.data`, `.pdata`. No export, TLS, load-config, debug, resource, bound or delay-import directory. Unwind records declare no handler. |
| Application imports | Exactly `ForgeProvider.dll`: `provider_add`, `provider_ref`, `provider_self`, `provider_total`, then `KERNEL32.dll`: `ExitProcess`, `GetStdHandle`, `WriteFile`. All by name. Provider slots at RVAs `0x2088`, `0x2090`, `0x2098` and `0x20a0` (data). No CRT import. |
| Provider | AMD64 PE32+ DLL. No entry point, import table, IAT, TLS, load config, exception directory or forwarder. No `DYNAMIC_BASE`, so rebasing follows from the collision rather than from ASLR. Preferred base `0x140000000`, `SizeOfImage` `0x5000`. |
| Exports | `provider_add` `0x1000`, `provider_ref` `0x100c`, `provider_self` `0x1014` in executable `.text`. `provider_total` `0x3008` in writable, non-executable `.data`. All named. |
| Relocations | One `DIR64` entry at RVA `0x3000`, plus an `ABSOLUTE` padding entry. |
| `provider_total_ref` | RVA `0x3000`, unexported, eight-byte aligned. File value `0x140003008`, which is the preferred base plus the RVA of `provider_total`. |
| Code | `provider_add` and `provider_ref` load the pointer at RVA `0x3000` with a RIP-relative `mov`. `provider_add` then adds and reads through the loaded pointer. `provider_self` forms RVA `0x1000` with a RIP-relative `lea`. |
| Image ranges | Both preferred ranges are `[0x140000000, 0x140005000)`. They overlap completely. |

Each control differs from `ForgeProvider.dll` in the intended property only.

| Control | Verified difference |
| --- | --- |
| `provider-decoy-pointer.dll` | Only the eight bytes of `provider_total_ref` differ. It names RVA `0x300c`, a private writable object. Relocation inventory unchanged. |
| `provider-decoy-self.dll` | Only `provider_self`'s four displacement bytes differ. It returns RVA `0x101c`, a valid unexported function (`xor eax, eax; ret`). |
| `provider-missing-export.dll` | `provider_ref` is not exported. `.text`, `.data` and the relocation are unchanged. |
| `provider-fixed.dll` | `IMAGE_FILE_RELOCS_STRIPPED`, no `.reloc` and no base-relocation directory. `.text`, `.rdata` and `.data` are byte-identical at the same RVAs, with the same exports and pointer value. |
| `provider-arm64.dll` | ARM64 machine. Same export names and a `DIR64` pointer to `provider_total`. `lld-link` requires ASLR for ARM64, so this control also sets `DYNAMIC_BASE`. |

| File | SHA-256 |
| --- | --- |
| `provider-app.exe` | `106c6a4c4c94060498f90bc6ecdadce884ee8257befb6b12599c43e2c0347d19` |
| `ForgeProvider.dll` | `63d6ab7cdb2eed115c7089f412799594f2e8378247b396ce4a8cddbdf06a7acf` |
| `provider-decoy-pointer.dll` | `f9c5e6452dcc612f5ef11fd84515290a07853cb905968922eba15d04abf22576` |
| `provider-decoy-self.dll` | `ecbb5ab5c4207f30b2ab08b1501e36e73008cbfd8233b43f67d3b79084a0c578` |
| `provider-missing-export.dll` | `5a31bb149832573b7fd5938c78160a2042fffaedca1d1e0a0d05b8442b286410` |
| `provider-fixed.dll` | `0103c8ff14e8118e47ac3a3dce8f40e63d9486425d2307bdbc7052debf5ee46f` |
| `provider-arm64.dll` | `b2c8705f99e367477af5391684021670bcd871f13e39e4cb6846bd9cf3c456dd` |

Build configuration: `llvm-mc -triple=x86_64-pc-windows-msvc` (ARM64 control: `aarch64-pc-windows-msvc`). Providers link with `lld-link /nodefaultlib /timestamp:0 /dll /noentry /base:0x140000000 /dynamicbase:no /highentropyva:no` and a `.def` naming `LIBRARY ForgeProvider.dll` with `provider_total DATA`. The stripped control adds `/fixed`. The application links with `/entry:entry /subsystem:console /base:0x140000000 /fixed /dynamicbase:no /highentropyva:no` against the positive provider's own import library and the generator's `KERNEL32.dll` import library. The [producer facts](multi-image-reference-qualification/provider-pair.json) record the source digests and tool versions.

## Reference execution

The [harness](../../tests/differential/reference/provider_pair.py) checks each file against the producer's `SHA256SUMS` and the generator's facts, stages the application beside one provider renamed `ForgeProvider.dll`, and runs every case twice:

- **Plain run.** The behavioral reference: exit status, both streams and the reported addresses.
- **Loader run.** The same staged files under an independent loader observer. On Windows a Python debugger records `CREATE_PROCESS` and `LOAD_DLL` debug events, which carry each image's mapped base. On Wine the `loaddll` trace channel names each module and base. The run's own reported addresses are compared with those bases.

Each run is classified from its own raw streams. A behavioral case needs, in each run independently, the same complete behavioral contract. A structural control needs, in each run independently, an outcome its observer confirmed, a status that the application cannot produce, and no fixture record anywhere in its output. [Classification rules](../../tests/differential/README.md#provider-pair-multi-image-reference)

Each provider base is derived four ways, from three mechanisms: the loader's import binding (both slots), base relocation (`provider_total_ref`) and RIP-relative execution (`provider_self`). These are different mechanisms, not copies of one address. The loader run adds a fifth, independent observation. The application base comes from the RIP-relative address of `entry` minus its RVA. Absolute addresses are retained per run and never compared across runs or environments.

### Windows

Windows Server 2022 Datacenter, 21H2, build 20348.5870, AMD64, hosted image `20261129.381.1`, Python 3.12.10. [Receipt](multi-image-reference-qualification/windows.json)

| Case | Plain run: provider base (all four derivations) | Exit | Storage line | Loader run: debug-event bases | Exit |
| --- | --- | --- | --- | --- | --- |
| Positive | `0x520000` | 42 | sum 42, read 42 | app `0x140000000`, provider `0x500000` | 42 |
| Decoy pointer | `0x450000` | 10 | none | app `0x140000000`, provider `0x430000` | 10 |
| Decoy self | `0x450000` | 11 | none | app `0x140000000`, provider `0x500000` | 11 |

### Wine

Wine `wine-8.0 (Debian 8.0~repack-4)` in the pinned reference image on Linux amd64, image ID `sha256:fc5f4b29834e7e7af824a81062a246bc8bb5361d0cc7a0c69318b9ef366ad1f7`. [Receipt](multi-image-reference-qualification/wine.json)

| Case | Plain run: provider base (all four derivations) | Exit | Storage line | Loader run: `loaddll` bases | Exit |
| --- | --- | --- | --- | --- | --- |
| Positive | `0x730000` | 42 | sum 42, read 42 | app `0x140000000`, provider `0x730000` | 42 |
| Decoy pointer | `0x730000` | 10 | none | app `0x140000000`, provider `0x730000` | 10 |
| Decoy self | `0x730000` | 11 | none | app `0x140000000`, provider `0x730000` | 11 |

### Address relations

The same relations hold in every positive and decoy run on both backends, both in the plain run and in the loader run:

| Relation | Result |
| --- | --- |
| The application occupies its fixed base: `app − 0x1000 = 0x140000000`. | Holds |
| The four derived provider bases are equal: `total − 0x3008`, `ref − 0x3008` (decoy: `− 0x300c`), `add − 0x1000`, `self − 0x1000` (decoy: `− 0x101c`). | Holds |
| The provider base differs from `0x140000000` and is 64 KiB aligned. | Holds |
| `[base, base + 0x5000)` and `[0x140000000, 0x140005000)` are disjoint. | Holds |
| The loader's recorded base equals the base derived from the same run's report, for both images. | Holds |
| Positive: the relocated pointer equals the imported data address, and `provider_self` equals the imported function address. | Holds |

The relocated pointer equals the actual base plus the RVA of `provider_total`. A missing adjustment would leave `0x140003008`, and a doubled one would add the delta twice. Neither matches. In the decoy-pointer control the same relocation adjusted the decoy pointer to base plus `0x300c`, so the mismatch is the decoy's, not the loader's.

Windows placed the provider at different bases in different runs (`0x430000`, `0x450000`, `0x500000`, `0x520000`). Wine placed it at `0x730000` every time. Bases are therefore never compared across runs. Under the debugger, Windows reported two `LOAD_DLL` events for `ForgeProvider.dll`, both at the same base.

## Negative controls

### A. Behavioral sensitivity controls

These are structurally valid guest programs. They load, execute and report the intended failure through their own exit status. Future Forge qualification must translate and execute them. An admission or registration rejection of either one is a Forge defect, not a pass.

| Control | Windows | Wine |
| --- | --- | --- |
| Decoy pointer: `provider_total_ref` names a private object | Exit 10. Address line written. `ref` is base plus `0x300c`, `total` is base plus `0x3008`. No storage line: nothing was written through either pointer. | The same. |
| Decoy function address: `provider_self` returns another function | Exit 11. `self` is base plus `0x101c`, `add` is base plus `0x1000`. No storage line. | The same. |

Both are in the checked-in [contract](../../tests/differential/reference/provider-pair.json) and are rechecked by every CI run.

### B. Structural and loader rejection controls

These controls are outside what a loader can accept, or outside Forge's first admitted profile. Each identity was verified before execution. Windows and Wine are not required to agree on diagnostics.

| Control | Windows | Wine |
| --- | --- | --- |
| Missing export (`provider_ref`) | `0xC0000139` (`STATUS_ENTRYPOINT_NOT_FOUND`). The provider was mapped at `0x430000`. A first-chance `0xC0000139` exception followed, and the process ended without reaching the loader's initial breakpoint. No output. **Entry not reached.** | `0x80000100` (Wine's stub exception). Wine's capture parent saw its loader breakpoint, which follows DLL initialization, and the trace shows the provider mapped at `0x730000`. Wine bound `provider_ref` to a stub. The application's call to it ended the process before any output. **Entry reached**, inferred from the stub call. The original receipt keeps Wine's diagnostic text only by size and digest. The follow-up capture keeps it, and the validator replays the stub identity and the absence of any fixture record from it. |
| Stripped relocations at the conflicting base | `0xC0000018` (`STATUS_CONFLICTING_ADDRESSES`). A `LOAD_DLL` event at `0x430000` preceded the failure. No initial breakpoint, no output. **Entry not reached.** | `0xC0000135` (`STATUS_DLL_NOT_FOUND`) from the capture parent, before its loader breakpoint. No output. **Entry not reached.** In the follow-up's loader run, Wine's `err` channel names `c0000018` for loading `ForgeProvider.dll` before the import failure. |
| ARM64 machine | `0xC000007B` (`STATUS_INVALID_IMAGE_FORMAT`). A `LOAD_DLL` event at `0x7ffb0b690000` preceded the failure. No initial breakpoint, no output. **Entry not reached.** | `0xC0000135` from the capture parent, before its loader breakpoint. No output. **Entry not reached.** In the follow-up's loader run, Wine's `err` channel names `c000007b`. |

Wine's `err` channel text is a diagnostic. The contract pins only the capture parent's status. On Windows, the debugger saw the loader's initial breakpoint in every run that reached the entry and in none of these three. These statuses are observations of these builds. They are not Windows guarantees, and the contract file pins them only so that a change is noticed. The stripped control differs from the positive provider in relocation capability alone, as the structural checks show.

### C. Future Forge-only controls

These depend on the multi-image implementation. They are RTP.4a acceptance requirements. None was implemented or executed here, and no result is claimed.

| Control | What RTP.4a must show |
| --- | --- |
| Unadmitted provider entry point | Rejection before publication that names the image. A DLL entry point is valid on Windows and outside Forge's first admitted profile. |
| Unadmitted TLS directory | The same, for the provider's TLS directory. |
| Unadmitted provider dependency | The same, for a provider import. |
| Conflicting image reservations | The plan places the images disjointly, or rejects the composition before publication. |
| An import slot aliased by writable guest storage | Rejection that identifies the image and slot. |
| A late registration failure | All acquired host resources released, process left `Created`. |
| Successful registration retry after rollback | A retry on the same process handle registers and runs the composition. |
| Missing, incorrect or duplicate relocation application | The pointer check, exit 10, at baseline and O2. |
| Incorrect callable or data occurrence identity | The identity checks, exits 10 and 11, or the storage checks, exits 12 and 13. |

## Current Forge boundary

Captured from the dev-preset `forge` (SHA-256 `9653d6a96bca3a3f93a3757d451e5300906ff49ddd9147d43f8352f3543f2804`) at the capture commit. The `provider_pair_boundary` CTest asserts the same boundary on every CI run. [Receipt](multi-image-reference-qualification/forge-boundary.json) · [Test](../../tests/integration/test_provider_pair.py)

**Inspection.** `forge inspect provider-app.exe --strict` exits 0 and identifies both modules. It resolves `ForgeProvider.dll` from the application's directory as an `application` dependency and records `KERNEL32.dll` as `external_api`. It reports the four named imports, the provider's four exports at the oracle's RVAs, its `DIR64` relocation at `0x3000`, matching AMD64 machines and no relocations in the application.

| Composition | Inspection result |
| --- | --- |
| Positive, decoy pointer, decoy self | Resolved. Exit 0. |
| Missing export | Resolved, exit 0. The export table lacks `provider_ref`. Inspection reads exports but does not bind them. |
| Stripped relocations | Resolved, exit 0, no relocations reported. |
| ARM64 | `incompatible` with `DLL_ARCH_MISMATCH`. Strict exit 3. |

**Translation.** Every attempt exits 1 with empty stdout. The output path keeps its previous contents, and nothing else appears in the directory.

| Attempt | First rejection |
| --- | --- |
| `lift provider-app.exe --executable` | `LIFT_UNSUPPORTED_CONTROL_FLOW` (stage `lifting`) at `0x1012`, `CALL64m` through IAT slot `0x2090`: unsupported import `ForgeProvider.dll!provider_ref`. The entry was recovered. Recovery stopped at that call. The preceding read of the `provider_total` slot did not fail first. |
| `lift ForgeProvider.dll --rva 0x1000` | `ENTRY_DLL` (stage `entry`). |
| `lift ForgeProvider.dll --executable` | `ENTRY_INVALID_START` (stage `entry`): the header has no executable entry point. This check precedes `ENTRY_DLL` for a DLL without an entry. |

No existing rejection was bypassed to reach a later stage. The current inability to translate the composition is the expected result.

## Future RTP.4a acceptance contract

| Capability | Required observation | Reference (RTP.4a.0) | Forge |
| --- | --- | --- | --- |
| Dependency discovery | Both images identified without ambiguity | **Established.** Both loaders map both images. | **Inspection only.** `forge inspect` resolves `ForgeProvider.dll` as an application module and reads its exports and relocation. No plan resolves it. Pending. |
| Image placement | Disjoint guest reservations and actual provider rebasing | **Established** on both backends. | Pending. |
| Function binding | Imported calls reach the correct image occurrence and function | **Established**: `provider_add(2)` updates the shared object and returns 42. | Pending. Current rejection at the first provider call. |
| Data binding | The application and provider observe one authoritative writable object | **Established** through the data slot, the relocated pointer and a direct read. | Pending. |
| Relocation | The stored pointer is adjusted exactly once and consumed by guest code | **Established**: the pointer equals the provider base plus the `provider_total` RVA. A double or missing adjustment fails that equality. | Pending. |
| Callable identity | Imported function address agrees with the provider's own address | **Established.** | Pending. |
| Execution | Original application entry produces the verified reference result | **Established**: exit 42 on both backends. | Pending. |
| Behavioral sensitivity | Decoy controls execute and return their specific failure codes | **Established**: exits 10 and 11 on both backends. | Pending. |
| Admission | Unsupported structural compositions fail before executable publication | Loader outcomes recorded for the three structural controls. | **Current gates only**: no publication, previous output preserved. RTP.4a's own admission controls are pending. |
| Registration rollback | Late failure releases acquired resources and leaves a retryable process | Not applicable to a reference. | Pending. |
| Optimization | Baseline and optimized native builds preserve the same required observations | Not applicable to a reference. | Pending. |

## Validation follow-up

A review of head [`728fc34`](https://github.com/RecastIR/forge/commit/728fc34f4fa1c606e18aebd277b17ef834b12823) found three false-pass paths that the passing CI run did not cover. The follow-up first merged `main` at [`6700d3d`](https://github.com/RecastIR/forge/commit/6700d3dac500ba4aece0c6bed683693155948e29) (MEM.1b.3, documentation only), then corrected the harness and validator at [`2d04bdd`](https://github.com/RecastIR/forge/commit/2d04bdd756644a6ecc35ccfe4619266fa81b73b5). The fixture sources, producer configuration, seven PE identities, shape oracle and Forge behavior are unchanged.

| Finding | Reproduced at `728fc34` | Correction | Regression coverage |
| --- | --- | --- | --- |
| **Fixture output hidden by diagnostics.** A valid address record followed by diagnostic text parsed as malformed and recorded `observation_written: false`. The structural contract omitted the malformed flag. | A missing-export run with an address record, then Wine's stub report, produced no requirement failure and a contract equal to the checked-in one. | Every `provider-pair/1` record is found wherever it appears. A malformed or cut-short record counts as fixture output. Each structural run, plain and loader, fails on any fixture record. Diagnostic-only output stays valid. Behavioral runs still require exactly the expected records and nothing else. | `test_provider_pair.py`: records before and after diagnostics, storage-only, duplicate, truncated and malformed records, each in both runs, through the complete harness. |
| **Failed observation taken as rejection.** The Wine wrappers searched any `RuntimeError` text for a status. A missing status, 0 and the application's status 20 were accepted, and the loader run's status was not checked. | Statuses set to `None` in both ARM64 runs, through `observe(..., capture=True)`, wrote a receipt with no requirement failures and returned success. | A Wine status is confirmed only by the capture parent's protocol: `exit.bin` after its loader breakpoint, or its own pre-entry loader report as its last line before exit 1, without a readiness record. `launch()` now raises `CaptureParentFailure`, a `RuntimeError` subclass with the established message, carrying the parent's exit status, readiness and streams. Anything else is incomplete. Each structural run must have a confirmed outcome and a status other than 0, 10, 11, 12, 13, 20 or 42. | Missing and unparseable statuses, unrelated status text, failure after readiness, timeout, exit 0 and every application status, in each run. A valid plain run with an invalid loader run fails through `--capture`. The established `launch()` failure and success contract is asserted for its other consumers. |
| **Summaries trusted by the validator.** `case_contract()` copied the stored relation and agreement fields. | Replacing the positive Windows `ref` with `0000000140003008`, with the stream's size and digest updated, still passed. | The validator reparses each retained stream and rederives the application base, all four provider-base derivations with the decoy target RVAs, rebasing, 64 KiB alignment, disjoint ranges, both identities, storage, statuses and loader agreement from the same run's module records, from the pinned facts. It shares no code with the harness. Stored summaries must agree. | Sixteen `--self-check` mutations and the `provider_pair_evidence` CTest: substituted pointers in both run modes, moved and conflicting loader bases, changed storage, storage after a decoy failure, a fixture record in a structural run, an unconfirmed status, and a separate checksum tamper. Raw-field mutations keep each stream's size and digest consistent. |

### Schema 2

Receipts produced by the corrected harness carry `schema_version: 2`. Each run records its `outcome` (`exit`, `loader` or `incomplete`), its `fixture_records`, and both streams in full when they fit the 1 MiB protocol stream limit, as text or base64. Wine runs record the capture parent's exit status and readiness, and its loader report. The environment records the run attempt. The schema 1 fields `launcher_ready` and `diagnostic_sha256` are gone. The checked-in contract gains `outcome` and `fixture_output` for both runs and the loader run's `malformed_output` for behavioral cases. Every existing expectation is unchanged.

### Replay of the original receipts

The original receipts are preserved byte for byte, and capture.json still binds them. `historical` now replays them from their raw fields and reports what it cannot replay.

| Receipt | Replayed from raw fields | Recorded observation only |
| --- | --- | --- |
| Windows | Every claim. Both runs of each behavioral case, the absence of output from every structural run, and the missing initial breakpoint of each structural loader run. | None. |
| Wine | Every behavioral claim. For both stripped-relocation and ARM64 plain runs, the retained failure digest equals the original harness's message wrapping exactly the capture parent's pre-entry report with the recorded status, so the entry was not reached. | Missing export, plain run: absence of fixture output and the stub identity. Stdout is kept only as 4,722 bytes and a digest. Missing export, loader run: absence of fixture output, from 4,674 bytes and a digest. Stripped relocations and ARM64, loader runs: the status and the absence of output. The original harness extracted the status from failure text kept only as a digest, and it substituted empty stdout instead of capturing it. |

No missing text is reconstructed. The historical receipts are not described as fully replayable.

### Fresh capture under the corrected harness

Run [47734749940](https://github.com/RecastIR/forge/actions/runs/47734749940/attempts/1), attempt 1, executed the permanent `provider_pair` stages at [`2d04bdd`](https://github.com/RecastIR/forge/commit/2d04bdd756644a6ecc35ccfe4619266fa81b73b5). Its merge commit `321503a` has parents `6700d3d` and `2d04bdd`, and its tree is the capture revision's tree. Both stages compared their outcomes with the checked-in contract and passed. [Capture record](multi-image-reference-qualification/requalification/capture.json) · [Windows receipt](multi-image-reference-qualification/requalification/windows.json) · [Wine receipt](multi-image-reference-qualification/requalification/wine.json)

| Item | Result |
| --- | --- |
| Fixture bytes | Producer manifest `6930c930…f5ed` and facts `f86c2a68…6c1f`, both identical to the original capture. The same seven PE identities. |
| Windows | Windows Server 2022 Datacenter 20348.5870, image `20261129.381.1`, job 146357830526. |
| Wine | `wine-8.0 (Debian 8.0~repack-4)`, job 146357830466. The provisioned image ID is `sha256:4074afb9…1839`. It differs from the original `sha256:fc5f4b29…d1f7` with the same Wine package. |
| Outcomes | The same statuses on every case and run as the original capture, on both backends. Positive, decoy-pointer and decoy-self exit 42, 10 and 11 with the same relations. Windows ends the structural controls with `0xC0000139`, `0xC0000018` and `0xC000007B`. Wine ends the missing export at its stub with `0x80000100`, after the capture parent's loader breakpoint, and reports `0xC0000135` before it for the other two. |
| Replay | Every claim in both receipts replays from retained raw fields. On Wine this includes the capture parent's outcomes and the `loaddll` module records of every loader run, including the two failed starts. |

The Wine container did not receive `GITHUB_RUN_ATTEMPT`, so the Wine receipt records a null attempt. Its job ID binds it to attempt 1. The workflow now passes the variable for later captures.

The original capture (run 47722387364 attempt 2 at `3381a57`) and this corrected-harness capture are separate from the later captures and from the final PR-head CI run. The first corrected-harness capture and the second one, described in the second follow-up, are both retained.

### Second follow-up: complete validation of each run

A review of head [`75a2564`](https://github.com/RecastIR/forge/commit/75a25642f98de203a7a386db09f42d942b3c12b0) found that the live harness validated the loader run less completely than the plain run. The fixture sources, producer facts and seven PE identities are unchanged, and so are the original and the first corrected-harness captures.

| Defect | Reproduced at `75a2564` | Correction |
| --- | --- | --- |
| **The loader run's storage was projected away.** `contract()` kept the plain run's storage and dropped the loader run's, and `requirements()` read only the contract. | A positive loader run that exited 42 and reported sum 42 but direct read 40 passed `observe()`, in comparison mode and in `--capture` mode. The same held for a wrong sum, a missing storage record, and a storage record after a failed decoy check (exits 10 and 11). | `requirements()` reads each run's complete record, before `contract()` projects anything. |
| **Address relations were enforced for the plain run only.** Base agreement, rebasing, disjoint ranges, the application's fixed base and the identity relations were checked against the plain run's relations. | Loader runs with disagreeing provider bases, a misaligned base, overlapping images, the application off its fixed base, or the wrong identity relation passed. In either run, 64 KiB alignment and the identity that a decoy must keep were never required. | One function applies the same requirements to the plain and the loader run. |

The loader run adds only its agreement with its own module records. The requirements never compare addresses between runs. A run's standard error must be empty, except that Wine's loader run carries the `loaddll` trace there. The live contract's format and the historical receipt schemas are unchanged, so the independent validator still recomputes each retained contract from the raw cases. `--capture` still skips only the comparison with earlier observations.

Fourteen of seventeen defective loader runs passed the reviewed harness. The remaining three, a wrong loader status and two disagreements with the loader's module records, were already rejected. All seventeen are rejected now, in both modes, and each is rejected for its own run only, with the other run left valid. `test_provider_pair.py` covers them through the complete `observe()` path, and checks the retained Windows and Wine observations against the requirements and the checked-in contract. A defective identity relation also disagrees with the provider bases, because both are statements about the same derivations, so that mutation cannot isolate one invariant. Each relation flag is isolated on the stored record instead.

[Capture record](multi-image-reference-qualification/requalification-2/capture.json) · [Windows receipt](multi-image-reference-qualification/requalification-2/windows.json) · [Wine receipt](multi-image-reference-qualification/requalification-2/wine.json)

Run [47813402470](https://github.com/RecastIR/forge/actions/runs/47813402470/attempts/1), attempt 1, executed the permanent `provider_pair` stages at [`510179f`](https://github.com/RecastIR/forge/commit/510179f40c13732ac73fd203370350749d14569f), which merged `main` at [`9ace454`](https://github.com/RecastIR/forge/commit/9ace454c1d59d037589c77b853e04d4f00e264c8) (documentation only) into the branch whose harness commit is [`5777bc9`](https://github.com/RecastIR/forge/commit/5777bc91d4b82893186d1d85c7b5c3ba9004345e). The merge was made so that CI's merge commit `91b3dd1` has the capture revision's tree, as the evidence model requires. An earlier run, 47810026989 at `5777bc9`, also passed both stages. It is not retained, because its merge commit did not have that tree. In run 47813402470 both stages compared their outcomes with the checked-in contract and passed.

| Item | Result |
| --- | --- |
| Fixture bytes | The same producer manifest and facts as every earlier capture. The same seven PE identities. |
| Windows | Windows Server 2022 Datacenter 20348.5870, image `20261129.381.1`, job 146620361003. Provider bases `0x430000` (positive) and `0x500000` (decoys): Windows places the provider differently from run to run. |
| Wine | `wine-8.0 (Debian 8.0~repack-4)`, job 146620360999. The provisioned image ID is `sha256:018b89c0…f877`, a third ID for the same Wine package. The provider base is `0x730000` in every run. |
| Outcomes | The same statuses on every case and run as both earlier captures, and a contract equal to the checked-in one. |
| Requirements | Every behavioral run, plain and loader, satisfies the complete contract, and every claim in both receipts replays from retained raw fields. |

The first corrected-harness capture ran before this correction. Its observations are unchanged, and the harness that produced them no longer applies to the current revision.

### Applicability

The reference harness changed twice, so `applicability` reports the original reference observation as `changed`, naming `provider_pair.py` and `crt_streams.py`. The first corrected-harness observation changed again with the second follow-up, naming `provider_pair.py`, so it no longer applies at the branch head. The second corrected-harness observation is unchanged there, so the result is `requalified` by it alone. The Forge boundary observation is now assessed against the harnesses it actually ran: the boundary test, `pe_layout.py`, the fixture sources and the Forge implementation. It never imported the reference harnesses. That observation is unchanged.

## Reproducibility and evidence

The [evidence directory](multi-image-reference-qualification/) keeps the receipts, the producer facts, the producer's checksum manifest, the [capture record](multi-image-reference-qualification/capture.json) and the [recipe](multi-image-reference-qualification/capture-recipe.yml).

| Record | Contents |
| --- | --- |
| [`capture.json`](multi-image-reference-qualification/capture.json) | Audited main, capture commit `3381a5762e1d3f68e6e1324382394b8cc6b1fe15`, run 47722387364 attempt 2 and its merge commit, parents and tree, the producer, Windows and Wine job IDs, artifact IDs and archive digests, fixture and harness digests and each retained file's digest. |
| [`windows.json`](multi-image-reference-qualification/windows.json), [`wine.json`](multi-image-reference-qualification/wine.json) | Environment identity, producer binding, raw observations per case and run, derived relations, the loader-run module records, the contract summary and any requirement failures (none). |
| [`forge-boundary.json`](multi-image-reference-qualification/forge-boundary.json) | The Forge digest, inspection facts and translation diagnostics. |
| [`provider-pair.json`](multi-image-reference-qualification/provider-pair.json), [`executable-inputs.SHA256SUMS`](multi-image-reference-qualification/executable-inputs.SHA256SUMS) | The producer's facts and the manifest that both reference jobs verified, in both captures. |
| [`requalification/`](multi-image-reference-qualification/requalification/capture.json) | The first corrected-harness capture: its record, with the run, merge commit, jobs, artifact IDs and digests, backend identities and harness digests, and its schema 2 Windows and Wine receipts. |
| [`requalification-2/`](multi-image-reference-qualification/requalification-2/capture.json) | The capture under the harness that validates each run completely, in the same form. Its record also names the capture before it. |

Attempt 1 of the original run hit an unrelated Wine startup failure in another fixture, which skipped the Windows job. Attempt 2 reran it with the same merge commit. The hosted artifacts could not be downloaded from this environment, so the harness also prints each retained file between markers in its job log. Every file of both captures was rebuilt from the log and matched the printed SHA-256 and size. The Forge receipt is the capture step's printed JSON.

The [validator](multi-image-reference-qualification/validate_evidence.py) applies the [evidence model](evidence-revisions.md). It never reads the working tree outside the evidence directory.

```sh
python3 -B docs/research/multi-image-reference-qualification/validate_evidence.py historical --self-check
python3 -B docs/research/multi-image-reference-qualification/validate_evidence.py applicability
```

`historical` checks that the capture descends from audited main, that the merge commit's recorded parents and tree bind it to the capture commit, and that every source and harness digest matches that commit's Git objects. It checks the receipts against the manifest and facts, restates the fixture contract independently of the harness, and replays each receipt from its raw fields. Its `raw_replay` output lists what each receipt's raw fields establish and, under `recorded_only`, the claims that rest on the record alone. It applies the same checks to each corrected-harness capture, which must descend from the original capture and from the capture before it, use the same manifest and facts, and replay completely. `--self-check` must reject sixteen altered receipts, each for its intended reason. `applicability` reports whether the recorded fixture sources and harnesses, and for the Forge receipt the Forge implementation tree, are unchanged at a revision. An unchanged result is not a new qualification. A changed reference observation is `requalified` only by a retained later capture whose recorded sources are unchanged.

The validator's tests run as the `provider_pair_evidence` CTest. Its replay tests need no Git history. Its integrity tests need the six recorded revisions and are skipped, with the reason, in a shallow clone:

```sh
git fetch origin 3381a5762e1d3f68e6e1324382394b8cc6b1fe15 d291a0a20f0a46abf77f4e060b669fd4cf5c6b67 \
  2d04bdd756644a6ecc35ccfe4619266fa81b73b5 6700d3dac500ba4aece0c6bed683693155948e29 \\
  510179f40c13732ac73fd203370350749d14569f 9ace454c1d59d037589c77b853e04d4f00e264c8
python3 -B docs/research/multi-image-reference-qualification/test_validate_evidence.py
```

The live contract is separate. Every CI run regenerates the fixture, reruns the shape and boundary CTests, and repeats both references against [the checked-in outcomes](../../tests/differential/reference/provider-pair.json). That comparison observes the current producer. It does not rewrite the historical record. To reproduce a capture outside CI, follow the [differential guide](../../tests/differential/README.md#provider-pair-multi-image-reference).

## Memory and Resource Safety

No compiler, runtime or other C++ source changes. No host memory, lifetime or access behavior changes, so no sanitizer run applies to this change.

| Area | Owner and borrowers | Finding | Evidence and limits |
| --- | --- | --- | --- |
| Application and provider storage | The Windows or Wine loader owns both mappings. The application owns its `.data` report buffers. The provider owns `provider_total`, `provider_total_ref` and the decoy object in its `.data`. Nothing is heap-allocated. The application borrows `provider_total` only through its import slot. | One storage location serves the slot write, the relocated pointer and the direct read. | Exit 42 with sum and read 42 on both backends. Reference behavior only. |
| Relocated pointer | Provider-owned. Only `provider_add` dereferences it. | Its value equals the actual base plus `0x3008` and lies in the provider's writable `.data`. The oracle checks the file value and the relocation; the references check the loaded value. | Both backends. Forge's relocation application is untested. |
| Checks before dereference | The application. | Both identity checks pass before the first store and before `provider_add`. Nothing is stored after a failed check. | Decoy controls exit 10 and 11 with no storage line on both backends. |
| Negative-control safety | The decoy targets are provider-owned and in-image. | A failed check ends the process before any write. The structural controls write nothing: Windows fails them in the loader, and Wine either fails in its loader or stops at a stub before any store. | Retained statuses and outputs. |
| Harness resources | The harness owns each private staging directory, the child process and, on Windows, the debug session. | Staged files are copies verified by digest. Each child is killed on timeout. File handles from debug events are closed. Critical-error dialogs are disabled for children. | Windows and Wine runs completed. The Python harness has no other native resources. |
| Follow-up subprocess and stream handling | Unchanged owners: `subprocess.run` in `launch()` kills its child on timeout. `launch()`'s `TemporaryDirectory` owns `command.bin`, `ready` and `exit.bin`. The Windows debugger loop's `finally` kills a live child. `observe()`'s workspace owns every staging folder. | `CaptureParentFailure` is raised inside `launch()`'s temporary directory, so the directory is removed on that path too. The exception holds copies of the captured streams, not files or handles. Timeouts and debugger failures are now caught after those owners have released the child, and become incomplete observations, so a receipt is written and the run fails. Stream retention adds no resource: the streams were already held in memory by `subprocess`. The receipt keeps at most 1 MiB per stream, and a larger stream makes the run incomplete. | `test_provider_pair.py`: scripted parent failures, readiness without exit, timeouts and debugger failures; the `launch()` contract test runs the real temporary-directory path with a substituted `subprocess.run`. Not exercised locally: real Windows debugger failure and real Wine timeouts. The Wine timeout kills the launcher, as before. |
| Forge rejection and publication | Forge's existing gates. | Every attempt exits 1, publishes nothing and preserves an existing output. No gate is weakened. | `provider_pair_boundary` CTest on every run. |
| Unqualified multi-image ownership and lifetime | RTP.4a. | Two image occurrences in one guest address space, the provider's writable backing, exactly-once relocation at registration, registration rollback and retry, retirement, and baseline and O2 equivalence have no Forge evidence. | Pending, with the prerequisites in the [roadmap](../runtime-provider-architecture.md#staged-implementation-roadmap). |

## Remaining blockers and limitations

- **Forge support is not established.** Every Forge row of the acceptance matrix except the current admission behavior remains pending. RTP.4a keeps its prerequisites, including MEM.4. The memory roadmap is unchanged.
- **One Windows build.** The Windows reference is Windows Server 2022 build 20348.5870. Other editions and builds are unobserved. A runner image update that changes a loader status fails the live contract and needs a new, separately retained capture.
- **Inferred entry reachability.** No control instruments the entry itself. On Windows, a missing loader breakpoint shows the process ended during initialization. On Wine, the stub call for the missing export implies the entry ran.
- **Original Wine records that cannot be replayed.** The original Wine receipt keeps the missing export's stdout only as a size and digest, and the stripped-relocation and ARM64 loader runs' failure text only as a digest, with no captured stdout. Those claims stay recorded observations. The corrected-harness capture retains these runs' raw streams, including the `loaddll` traces of failed starts, and replays them.
- **The ARM64 control also enables ASLR**, because `lld-link` requires it for ARM64. The machine mismatch is the intended difference, and both loaders reject it on machine grounds.
- **Retrieval.** The receipts of all three captures come from job logs, with their digests verified, because hosted artifact downloads were unavailable to this task. Archive digests are recorded and are not rehashed.
- **Wine image identity.** Each later capture ran in a newly provisioned reference image with its own image ID and the same Wine package as the original. Each receipt records its ID.
- **Not required of the live harness.** The live harness does not require the Windows debugger's initial loader breakpoint. The independent validator replays it from the retained receipts. Fixture records are searched in standard output only.
- **Decisions not made here.** RTP.3's [U5](../runtime-provider-architecture.md#tradeoffs-and-recommended-resolutions) remains a recommendation in that document, even though maintainers commissioned this task. No other proposal changes status.
