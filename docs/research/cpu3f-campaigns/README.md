# CPU.3f bounded campaigns

The [implementation report](../cpu3f-implementation.md) records measured results.
The [accounting assessment](performance.md) records comparable before/after costs.
[baseline.json](baseline.json) retains exact baseline contract identities and all
18 named hosted requirements. Windows x64 → macOS ARM64 remains the sole
production implementation target.

## Ownership and data flow

`tests/differential/campaigns.py` selects the seven operand-taking CPU.3a/c
specimens from their existing owner, plus three explicitly test-only composition
templates in `campaign_templates.s`. It owns bounded input generation and
campaign accounting. It does not admit instructions, replace case ownership,
or provide a new qualification registry.

`campaign_execution.py` assembles the existing specimens, calls the existing
fresh Unicorn owner and scalar native harness, retains real process outcomes,
and validates the resulting payload relationships. The existing independent
process capture owner provides subprocess deadlines and error records. The
existing qualification evaluator produces the attached structural report.
Generated domains and template variants have **reassessment-required** status;
they do not replace old case inputs or satisfy any reviewed semantic obligation.

The flow is: existing case/specimen → versioned ordered inputs → separate
independent reference and target attempts → retained per-input observations →
derived campaign diagnostics. The only qualification decision remains the
existing evaluator over its reviewed associations and applicable owner evidence.

## Selected semantic scope

| Family | Specimens | Inputs and observations |
| --- | --- | --- |
| Arithmetic and defined flags | Original `cpuq_add8`; test-only `cpuq_sub8`, `cpuq_chain32` | Actual low-byte operands and six defined flags; two u64 operands composed through low ADD32/high ADC32, observed as one full result |
| Register aliases | Original `cpuq_alias8`, `cpuq_alias16`, `cpuq_alias32`; test-only `cpuq_alias_consume` | Full-width parents, AH/AX replacement, EAX zero extension, AH replacement followed by AX increment and full parent consumption |
| Dynamic shifts | Original `cpuq_shift32` | Full input value/raw count; masked counts 0..31; result32 and CF/PF/ZF/SF; AF/OF excluded |
| Flag producer/consumer sequence | Original `cpuq_sequence` | CMP carry through MOV/LEA to JB; genuinely varying operands exercise taken and untaken outcomes |
| Bounded local memory | Original `cpuq_memory` | Fully initialized eight-byte private slot with a two-byte overlapping update; exact byte readback |

The memory profile is the existing fixed local stack operation. It does not
claim native-store occurrence, managed memory events, crossing accesses, RMW,
atomics, growth/retry, fault delivery or resumption. Existing CPU.3e managed
requirements remain separate. The original four supplemental REP baseline
failures and the opaque incoming-RDI investigation are unchanged.

The three new templates have exact assembly and retained PE bytes/disassembly.
They use no arbitrary instruction generation. SUB defines all six captured
flags before SETO/LAHF. The carry template defines both high halves before its
low ADD defines CF; ADC consumes CF before shifts/OR change flags. The alias
template defines its full parent and source before AH replacement and AX
increment. All complete through the existing integer-pair return contract.
Their broader scalar projections do not inherit qualification from a related
ordinary sequence case. Production admission is never widened for them.

## Determinism, domain and budgets

Every definition retains exact specimen bytes and extent; initial reference
state; native state-equivalence restrictions; permitted operands; excluded
behavior; generator algorithm/version and complete source digests; seed; count;
ordered actual inputs; observation and comparison policy; configuration matrix;
and resource budgets. The definition digest covers all of these fields.

The randomized algorithm is `sha256-counter-u64-pairs-v1`: SHA-256 over an
ASCII domain separator, specimen name, fixed-width hexadecimal seed and counter,
interpreting the first two eight-byte words in big-endian order. Low-byte
arithmetic domains retain only participating bits. Duplicate architectural
states are skipped in stable order. No date, Python hash ordering, process
scheduling or unrecorded random source participates. A code change changes the
source identity even when the same seed and version string are supplied.

Boundary generation prioritizes zero/one, signed and unsigned extrema, adjacent
values, carry/borrow and nibble transitions, alternating and individual-bit
patterns. Alias inputs preserve distinctive upper bits. Shift vectors combine
mask-boundary raw counts with meaningful low32 values. Boundary products fill
the requested bounded count; a counter-generated continuation handles exhausted
finite boundary sets without pretending repeated equivalent observations are
new coverage. The report separately counts generated inputs, unique initial
states, unique effective operands and semantic outcome classes.

Reference initial registers, flags and stack follow `unicorn_reference.py`.
Native executions share exact RCX/RDX operands and the ABI stack relation;
other incoming registers remain opaque. The specimens initialize every scratch
value they consume. Fixed reference sentinels are not asserted to equal native
unobserved registers.

| Limit | Current policy |
| --- | --- |
| Inputs per specimen | 1..16,384, explicit ordered values retained |
| Process batch | At most 256 pairs; one output line per ordered pair |
| Process deadline | Existing independent owner: 45 seconds |
| Fresh reference input | Existing 100-instruction / one-second bound |
| Reference campaign | 120-second wall-time bound; remaining inputs retained as not attempted |
| Combined retained payload | 64 MiB per capture; failure keeps the diagnostic checkpoint |

The largest count is a bound, not a promised workload for all configurations.
Several large configurations may exceed the combined storage budget. Use smaller
captures rather than weakening the retention requirement. The explicit larger
tier commands are opt-in and do not alter default native CI allocations.

## Execution and failure accounting

Each configuration has its own outcome matrix. Missing Windows, baseline or O2
execution is explicit. Matching formulas are expected values, never evidence of
an actual Windows or macOS execution. Linux hardware execution remains
supplemental. No reference is chosen because it agrees with a target.

Native specimens compile once per configuration and accept many input vectors
through the existing scalar harness. Baseline uses `opt -passes=verify`; O2 uses
`opt -passes=verify,default<O2>,verify`. Each then has its own `llc -O=2`, object,
link and execution records. A baseline failure cannot be filled by O2 success.
The optional Darwin path applies the existing CPU.3c v3 tested-producer,
toolchain, compiler and SDK prerequisite validators before attempting it.

Every batch retains its exact stdin, original start/count, actual process exit
or timeout, stdout/stderr and completed observations. Truncated/extra/malformed
output cannot complete a configuration. An interrupted process retains the
valid completed prefix, first missing observation, unresolved submitted inputs
and later unattempted batches. The report distinguishes submitted inputs from a
lower bound of established execution attempts; it does not attribute a crash
to the first missing guest instruction.

An unexpected failure also writes a compact case under `failures/`: the first
established semantic divergence per affected configuration, or the bounded
interrupted batch and its process outcome. The case retains its original input
index, actual input, specimen bytes, state, expected observation, all applicable
reference/target outcomes at that index, source and tool identities. Every
other failed observation remains in the complete matrix. `replay-case CASE
--directory CAPTURE` validates its artifact relationships and executes the one
retained semantic input; it does not execute earlier successful inputs.
Interrupted batches remain batch reproductions, without an invented isolated
instruction diagnosis. The deliberately mutated reduction case below has its
own two-input replay command.

The executed reduction pilot copies the carry template and changes one ADC to
ADD. Production code and original specimen bytes are unchanged. `failure.json`
retains the original campaign/generator identity and actual failing input,
initial-state contract, original/mutant bytes, expected/actual values, source
revision, toolchain and bounded reduction attempts. Accepted candidates execute
the mutation and must retain the same high-word mismatch category. Replaying
the original and reduced cases executes only those two inputs, regardless of
how many earlier campaign inputs succeeded. Input reconstruction is pure
generation, not replay of earlier guest executions. This is an operand reducer
for one selected family, not a general compiler reduction framework.

## Evidence retention and validation

`capture.json` contains complete definitions, actual inputs, every observed
scalar and all noncompletion states. Shared PE images, objects, harnesses,
executables, IR, commands and producer identities are stored once per capture.
`qualification.json` is the existing structural evaluator's report with
nonqualifying campaign diagnostics attached. It does not import campaign passes
into any obligation.

Validation requires recoverable artifacts, not just digests. It binds exact
specimen bytes/extents to both retained PE containers, ordered disassembly to
its actual inspection command, shared ELF code to the PE body, and process
execution to the retained executable and corresponding source/object/link
chain. Rehashed substitutions break the relevant relationships. A changed
artifact, missing matrix row or stale source is rejected. Complete statuses
cannot be manufactured from unattempted inputs.

Final archives use the repository's existing ZIP publication pattern and retain
raw observations losslessly. `storage.json` records uncompressed JSON, compressed
size, shared-artifact bytes and compression/decompression time; report digests
remain over original uncompressed bytes. Exact replay requires the original
producing source checkout. Future changed validators/oracles cannot silently
reinterpret historical captures. All dependencies are committed before retained
captures; Git history remains the source owner.

## Workload tiers and commands

| Tier | Use | Default input count per specimen | Qualification effect |
| --- | --- | ---: | --- |
| Structural | Ordinary development and existing Linux quality step | No guest executions required | Existing source/contract/accounting checks only |
| Smoke | Small local deterministic runs and focused controls | 32 | No substitute for any required native cell |
| Standard | Boundary-focused local development | 256 | Supplemental domain-extension diagnostics |
| Extended | Explicit larger deterministic experiment | 4,096 | Same standards and missing-cell policy |
| Randomized | Explicit seeded experiment | 4,096 | Same standards, with actual generated inputs retained |
| Native qualification | Existing Dev/Sanitize and hosted owners | Their reviewed matrices | All existing exact requirements remain mandatory |

Only the small regression controls are added to the existing Linux workflow
step. Existing CTest identities, native job identities and runner counts are
unchanged. With no pinned reference dependency, executed optional controls
report explicit skips; structural success supplies no reference evidence.

```sh
python3 -B tests/differential/test_campaigns.py
python3 -B tests/differential/test_qualification_scaling.py

# Commit implementation inputs before a retained capture. Use installed,
# pinned LLVM 23.1.5 and Unicorn 2.1.4; no implicit download occurs.
python3 -B tests/differential/campaign_execution.py capture \
  --llvm-bin /path/to/llvm/bin --tier standard --seed 0xc3f \
  --linux-reference --reduction-control --profile-reference \
  --output build/tmp/cpu3f-standard --archive build/tmp/cpu3f-standard.zip

python3 -B tests/differential/campaign_execution.py verify \
  build/tmp/cpu3f-standard --current-sources
python3 -B tests/differential/campaign_execution.py replay-failure \
  build/tmp/cpu3f-standard/failure.json
```

Capture returns 1 for observed execution/mismatch failures and 2 when required
configurations are incomplete. `verify` returns 0 for an internally valid
retained capture, including truthful negative or incomplete outcomes; its
output explicitly reports those limitations. Verification success is not
semantic or hosted qualification.

`--forge /path/to/tested/forge` enables the bounded Darwin attempt on an actual
macOS ARM64 host with its existing producer prerequisites. It does not create or
schedule a hosted job. Native Windows generation is not added: the existing
Windows worker retains its reviewed original scope and the new domain's Windows
cells remain missing until an appropriately reviewed producer runs them.

`--historical-linux-targets` is a separate efficiency experiment. It validates
retained CPU.3c run415 v2 inputs/receipts and exact original specimen bytes,
recompiles the seven historical production IR bodies through independent
baseline/O2 paths, and explicitly overrides code generation to Linux x64. Its
original producer revision and v2 limitations remain intact. These supplemental
results never fill current native cells, never become v3 evidence, and do not
assert current production-source applicability. New templates have no matching
historical IR and remain unavailable in these two configurations.
