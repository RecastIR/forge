# CPU investigation recommendation — Opaque incoming RDI preservation

## Question and current disposition

Investigate the opaque incoming-RDI preservation comparison in the retained
CPU.3e REP specimens. The established result is a **supplemental Linux x64
baseline discrepancy**. Its significance for the production macOS ARM64 target
is unresolved. Neither an LLVM defect nor a production Darwin defect has been
established.

This is a separate CPU/CPU.2 and LLVM code-generation investigation. CPU.3e.1
does not repair it, alter expected results, or replace the failed observations.
No external issue or additional production behavior change is implied by this
recommendation.

## Preserved evidence

The [original supplemental report](cpu3e-memory-events/report.json) is bound to
published source `b43a7c661fe509e428a76e63d3a5f15f6c14b603` and pinned LLVM
23.1.5. The [archive](cpu3e-memory-events/evidence-linux.zip.xz) losslessly
contains the original ZIP with SHA256
`f9489061430b08be5d9637345bc36c5324805adde63a49dfa3105dc021965797`.
The [first-divergence bundle](cpu3e-memory-events/initial-divergence.zip) preserves
the earlier unmodified specimens and disassemblies.

| Original archive directory | Specimen | Private observation | Zero-count baseline | Zero-count O2 |
| --- | --- | --- | --- | --- |
| `experiments/008-repeat_to_address` | Ascending REP | Enabled | ABI guard 3 | Returns expected pattern |
| `experiments/009-repeat_to_address` | Ascending REP | Public only | ABI guard 3 | Returns expected pattern |
| `experiments/010-repeat_down_to_address` | Descending REP | Enabled | ABI guard 3 | Returns expected pattern |
| `experiments/011-repeat_down_to_address` | Descending REP | Public only | ABI guard 3 | Returns expected pattern |

All four zero-count cases retain input address 1 and count 0. Their unchanged
expected return is `1311768467463790320` (`0x123456789abcdef0`). Partial-fault
cases retain their separate successful comparisons. The overall original
capture remains failed, with 34/38 baseline matches and 38/38 O2 matches.
The public-only specimens show that the private observation calls are not
required to reproduce the discrepancy.

The original production IR chooses backing bits for opaque incoming registers
using `freeze i64 poison`, saves the entry RDI value, executes the guest body,
and checks the restored value. The
[LLVM audit](cpu3e-llvm-memory-semantics.md#supplemental-baseline-rep-finding)
records the first established discrepancy in the initial supplemental baseline
object: the incoming RDI bits were stored from RAX, while the later comparison
uses RAX after it has become the process-result pointer. The corresponding
canonical Darwin object compares the loaded register with itself at that point;
that object was not executed.

Separate diagnostic copies replace `freeze i64 poison` with `freeze i64 0`
while preserving origin marks and guest expectations. Both directions match in
baseline and O2 for those copies. They narrow the investigation around the
opaque-value dataflow, but do not establish that concretizing incoming values is
an acceptable production fix or explain every relevant lowering assumption.

## Bounded follow-up

1. Reproduce each original variant from its exact retained source/IR/toolchain
   identity, keeping actual code-generation and link arguments and complete
   outcomes. Preserve public and privately observed specimens separately.
2. Execute the canonical baseline/O2 Darwin artifacts through the existing
   qualified native Dev/Sanitize owner when that environment is available.
   Record a Darwin result independently; Linux outcomes cannot substitute.
3. Trace the frozen incoming value, guest save/restore, resulting origin marks
   and preservation comparison through the original IR and each target's
   machine code. Establish the first incorrect relationship before assigning
   responsibility to emission, optimization, instruction selection, register
   allocation or target retargeting.
4. Produce a reduced diagnostic module only after preserving the original
   relationship. Show which reduction preserves the failure and which removes
   it. Keep such reductions and fixed-choice copies labeled as diagnostics.
5. If a production fix is warranted, propose it separately with the relevant
   CPU/CPU.2 semantic obligations, independent evidence and regression controls.
   Do not remove the zero-count cases or revise their expected behavior to make
   the original baseline pass.

## Closure evidence

The investigation should end with an explicit source/IR/target/toolchain
attribution, retained reproducer and comparison outputs, and a documented
decision about production significance. An unexplained disappearance under O2
or a concrete opaque-bit choice does not establish the cause. Unrun Darwin
configurations remain unavailable, and the original failed supplemental receipt
continues to be readable under its original evidence contract.
