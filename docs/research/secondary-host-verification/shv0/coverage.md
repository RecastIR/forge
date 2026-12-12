# What Forge can observe today

**A second host addresses only a subset of the present gaps.** Linux already
exercises original-code references, retargeted translated functions, ABI
rejections and offline evidence controls. The largest clear gap for a Linux
harness is exercising *target-resolved* calls and runtime behavior under a
different native ABI. That cannot establish Darwin publication, process or
service fidelity.

## How to read the inventory

[The snapshot](inventory.json) uses accepted source at
`1cc33fb916ac36853261f6abcadfb2fb3136cd81`. Paths in the JSON are
repository-relative. The inventory joins [CTest registration](../../../../tests/CMakeLists.txt),
[oracle selection](../../../../tools/native_oracles.py), the
[workflow](../../../../.github/workflows/ci.yml) and original observation
owners. It has no acceptance role.

- `suites` partitions all 89 named Dev/Sanitize registrations by the
  capability needed to observe them. Every row runs on Darwin ARM64 in those
  presets. `required_filter` means membership in the explicit 57-name
  `REQUIRED` set. Full inventory validation also protects the other 32.
  `release` selects seven, and the Xcode Release smoke selection is just
  `cli`. Thus 89 + 89 + 7 + 1 gives 186 scheduled CTest occurrences in a
  complete ordinary run, across just 89 names.
- `linux_core_registered` is set membership in E3's Debug core-only CTest
  inventory. `E3_selected` marks actual execution including setup.
  `linux_script_invoked` is a direct script and mode overlap in Linux CI,
  including [the reference stage](../../../../tools/test-forge.sh#L181).
  It excludes nested imports, other modes of the same script and inferred
  equivalence across environments.
- `outside_ctest` groups CI and independent routes by observation owner.
  `other_test_modules` accounts for the 25 remaining Python test modules
  under `tests/` beyond the 43 distinct direct CTest test-script owners.
  Nested modules count once. Opt-in and historical experiments remain
  distinct from ordinary verification. Research archives and copied producer
  snapshots do not generate additional suites.
- Historical observations and JUnit seconds are from [CI.6c.3](../../compilation-validation/ci6c3/attempt-2/README.md),
  producer `4229677841f8036888e3594e48a7541e592ee59c`. Attempt 2
  retained the attempt-1 native producers. The following comparisons use those
  records for actual outcomes and current source for selection. No new
  hosted result is claimed.

## Suite boundaries and earlier checks

| Primary capability | Dev names | E3 registered | What another Linux run can establish |
| --- | ---: | ---: | --- |
| Runtime-only | 8 | 8 | POSIX, compiler, allocation, lifecycle and mapping variation. Darwin-only branches remain untested. |
| Script and protocol | 23 | 23 | Earlier validation and negative controls, principally duplicated observations. |
| History or evidence replay | 8 | 8 | Evidence integrity with applicable producer history. Missing history can skip individual tests. |
| Process and fake observer | 2 | 2 | Extra host lifecycle variation. Scripted Win32 behavior cannot replace Windows. |
| Independent reference controls | 2 | 2 | Earlier model and reset evidence with applicable pinned tools. |
| Compiler core, fixture and style | 15 | 15 | Cross-build and toolchain variation, recovery and IR checks. |
| Object and archive | 2 | 2 | Earlier cross-generated Mach-O and mismatched-archive checks. |
| Mixed | 3 | 2 | Portable portions of native ABI and build configuration. Provisioning needs the CLI route. |
| CLI without native guest execution | 12 | 0 | Possible earlier inspection, diagnostics and code generation. Linux CLI availability and dependencies need verification. |
| Native Darwin execution | 14 | 0 | Only analogous Linux diagnostics where the harness boundary admits them. |
| **Total** | **89** | **62** | **No automatic relocation entitlement.** |

Runtime-only [E2](evidence/E2.txt) completed seven of eight successfully.
The closed-socket behavior in `runtime_contract` failed under the sandbox.
[E2d](evidence/E2d.txt) passed the isolated contract outside that restriction.
The runtime memory owner combines model replay at four guest bases across
15 `.trace` files, property generation and transaction failure sweeps.
Each retained Dev and Sanitize report records 60 trace replays and
384 generated sequences from 96 seeds.
The reservation, wait and transfer tests use counted or injected mechanisms.
See [the runtime test definitions](../../../../tests/CMakeLists.txt#L1)
and [memory qualification](../../../testing.md#guest-memory-qualification).

[E3](evidence/E3.txt) passed 19/19 selected tests in 41.68 s of CTest
wall time. This includes target and archive rejection, the lift contract,
pinned reference reset and PE setup. The other 43 registered suites were
outside E3. In particular `native_abi_contract` omits the actual native
runtime compiler comparison on Linux
([conditional source](../../../../tests/CMakeLists.txt#L402)).
A pass there covers structure and negative cases only for that boundary.

Fifteen of 89 suite selections recur at script level on Linux, eight on
`quality-linux` and seven on `windows-fixtures`. Their summed historical
suite elapsed times were 103.14 s in Dev and 127.85 s in Sanitize. The sums
overlap other work. They provide a review list for investigation, **zero
demonstrated runner savings**. Compare dependency availability, internal
skips, configuration-sensitive mutations and actual critical path first.
For example the Linux memory reference tests allow missing Unicorn, and
the build checks include Apple SDK and cache-specific observations.
Both retained native JUnit logs report internal skips in
`windows_reference_lifecycle` (5), `windows_entry_lifecycle` (4),
`research_evidence` (13), `provider_pair_evidence` (4) and
`dependencies` (1). Count these once per preset. A separate invocation
may supply that observation. The fake observer, for example, has its own
CTest. A case-sensitive Linux directory can also exercise the [collision
test](../../../../tests/integration/test_inspect.py#L249) skipped on a
case-insensitive volume, provided the CLI is available.
See [economics](economics.md).

## Observation denominators

Keep the units below separate. Repeated projections, fixtures and variants
overlap across these owners.

| Owner | Denominator and observation | Increment from Linux |
| --- | --- | --- |
| [Lift CLI](../../../../tests/integration/lift-inventory.json) | 18 + 1 + 8 methods and 90 + 117 + 37 declared subtests in general, cyclic and writable-code groups. Operation counts and final fixture inspection are separate completion conditions. | Earlier structural diagnostics with a suitable CLI. |
| [Codegen and scalar](../../../../tests/integration/test_native.py#L59) | 35 roots including 20 Jcc variants. Codegen checks wrapped and unwrapped optimized objects. Each of `native` and `differential` uses 144 edge pairs plus 128 seeded pairs per root, 9,520 input positions and 19,040 scalar comparisons across baseline/O2 per preset. Both use llc O2. | Cross-object checks are portable in principle. The two execution suites share input positions but use mathematical expectations versus fresh Unicorn original execution. A Linux product adds a target variation, no new reference. |
| [Guest process](../../../../tests/integration/process_inventory.py#L27) | Ordinary 27 methods, 162 subtests, 64 batches, 623 required calls, 146 products and 424 guest occurrences per preset including Release. Managed adds 1 method, 88 subtests, 29 batches, 281 calls, 58 products and 206 occurrences each in Dev and Sanitize only. | Some service and memory assertions can run as diagnostics. Signal handling, native groups and retirement still need Darwin. |
| [Managed events](../../../../tests/integration/memory_events.py) | Ten families, 29 groups, 103 lines per variant. The original five families contribute 38, the five memory forms 65. All 412 expected target lines matched across two presets and two variants in the historical receipts. Each preset also records 31 reference cases and five mutations. | The 412 are already inside the managed guest occurrences. Linux adds fault and lowering diagnostics, including retained disagreements. Formula and original execution scopes differ. |
| [Standalone](../../../../tests/integration/test_executable.py) | Two Darwin suite names cover native entry/lifecycle and console, with separate eligibility, object and original-reference modes. The standalone input manifest lists 132 files including a DLL. The retained native campaign also contains 36 retirement records per preset. | File count is neither executed cases nor unique outcomes. CLI linkage, publication, process entry, native output and resource settlement cannot be inferred from function execution. |
| [A1 selected root](../../application-workloads/a1-2/fresh-campaign/README.md) | Ten frozen inputs, two original Windows PEs, 20 Windows records and 40 baseline/O2 Darwin comparisons. | Earlier workspace and lifecycle diagnostics. No startup or general CRT coverage follows. |

In the historical JUnit logs both presets report 140 scalar completion
lines at 272 comparisons each, consistent with two suites × 35 roots ×
two IR variants. Standalone runners report 46 executable and 53 console
methods in each preset. The dedicated stack, image, jump, indirect,
checked memory, service ABI and string runners report respectively 16,
33, 15, 10, 1, 5 and 3 methods. These completion checks can cover several
semantic obligations. The number of assertions reached inside every
method is unavailable.

### Ordinary differential matrix

The [100 manifests](../../../../tests/differential/manifests) have 200
validated Wine reference rows across Debug and Release in the retained
report. The [84 case definitions](../../../../tests/differential/cases.json)
enable 82 roots, comprising 78 decimal-pair, two runtime-pair, one calculate
and one workspace harness. The two blocked runner cases require termination
semantics outside the function harness. Sixteen further fixtures are
reference-only, **including all eight startup fixtures**. Those 32
reference-only and four blocked rows remain visible.

All 164 [required fixture/configuration rows](../../../../tests/differential/coverage-baseline.json)
passed, carrying 328 native variant records. The four workspace variants
are included. The retained gate separately lists 14 native Windows receipts
for workspace, IMUL and five memory forms in both configurations. The
26 negative controls are separate. A variant record may
cover many inputs. In particular the [A1.CPU.2 Linux record](../../application-workloads/a1-cpu2/validation.md)
reports 11,440 ordinary projection comparisons from 2,860 projections across
two PE builds and two IR variants. The managed reference, ordinary Windows
reference and Wine routes have different authority. See the original
[harness and reference contract](../../../../tests/differential/README.md).

### Semantic claims

The [association owner](../../../../tests/differential/qualification-associations.json)
retains 459 observation contracts. The 43 case associations use 36 distinct
case IDs, comprising seven pilot cases and 29 distinct referenced observation
contracts (19 ordinary, ten managed). Multiple claims rely on the same
observations. Of 205 form-scoped obligations, 148 are required, 31
non-applicable, nine deferred and 17 unresolved. Only required rows
contribute to this configuration denominator.

| Hosted ordinary report | Claims | Required obligations | Passed cells | Missing cells |
| --- | ---: | ---: | ---: | ---: |
| Qualified | 24 | 121 | 765 | 0 |
| Partial | 5 | 25 | 150 | 48 |
| Unqualified | 2 | 2 | 0 | 8 |
| Unknown | 1 | 0 | 0 | 0 |
| **Total** | **32** | **148** | **915** | **56** |

The workflow selects 19 ordinary and five managed claims. They cover six
of twelve instruction claims, eleven of twelve observation claims and
seven of eight sequences. Their 765 cells include 352 ordinary Darwin,
176 Wine, 72 Windows, 132 managed Darwin and 33 managed contract-reference
obligations. Another 150 passing cells attach to the five partial claims.
The 56 missing cells in this view are 14 each for pilot Forge baseline,
Forge O2, Unicorn and native Windows. The separate independent-pilot report
shows 48 passed cells, while the deliberate failure report records two
failed cells. Never splice these views, or count the 165 passed managed
cells twice. No required cell names Linux translated execution.

## Existing supplemental routes

The [historical CPU pilot](../../guest-instruction-qualification/README.md)
compared 464 inputs over seven functions, including a Linux x64 original
instruction reference. The [CPU.3f campaigns](../../cpu3f-scalability/README.md)
already compare independent formulas, original-code Unicorn, bounded GNU
x64 references and two retargeted translated products. The randomized
73,728 input positions included only 15,894 distinct raw pairs across
specimens. The [corrective captures](../../cpu3f-scalability/correction/README.md)
preserve a complete 288-position smoke run per backend and three incomplete
controls. Losing the producer leaves both independent comparisons available.
This is leverage for early verification without an admitted Linux profile.
See [discrepancies](discrepancies.md) for the limits.

## Reconciliation

Rebuild the descriptive counts by taking the union of the CMake names after
expanding loops and comparing with `NATIVE_TESTS` including `GROUPS`.
For [CI.6c.3](../../compilation-validation/ci6c3/archive.json), concatenate
the three numbered parts in order and inspect `artifacts/native-timings-*-a1`
for inventory, JUnit `time` and memory-event family groups. Compare
`variants.*.matches_expected` and sum baseline `expected_lines` once per
group. Use the Release inventory in `diagnostics-presets-a1`.

In the attempt-2 tar archive inspect `artifacts/regression-coverage-a2.zip`.
The JSON snapshot records the two report digests. Compare
`coverage.json` passed fixture IDs and configurations with the current
required pairs. For `qualification.json`, compare the sorted tuples of
form ID, required obligation ID and configuration with the current owner,
then group those cells by status. Both sets matched exactly. Matching keys
establish comparability only. They confer no evidence admission at this
research revision.
