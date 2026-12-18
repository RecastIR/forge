# What the published results can establish

[Findings](README.md) · [Current discovery](discovery.md) · [Current dispatch](dispatch.md) · [Forge cost model](performance.md)

The numbers below come from the papers. I did not replicate the experiments. Discovery accuracy, time to recover a CFG, time to translate an executable and time to run it answer different questions. The first three studies predate the pinned rev.ng implementation. The fourth is a different system.

## 2016 — discovery

[CASES, §§3–5 and Table 2](https://rev.ng/downloads/cases-2016-paper.pdf) starts with the ELF entry and segment candidates. It follows constant PC writes, then iterates expression tracking (SET) and constrained offset/stride analysis (OSRA) for switches. That motivates combining several weak discovery methods. [The pinned path](discovery.md#which-addresses-enter-the-root-switch) uses staged harvesting, a temporary optimized root and bounded value materialization with optional range information. Do not transfer the paper's pass names, limits or results.

- **Population.** revamb, QEMU 2.5.0, development LLVM 3.8. Static Linux coreutils, 104 programs, 567 tests. MIPS and ARM GCC 5.3.0, x86-64 GCC 4.9.2, musl except ARM uClibc. All outputs x86-64. Multiple machines. One Linux Opteron 8378 with 32 GiB averaged about 110 s to translate an ARM binary averaging 305 KiB.
- **Baseline.** Without → with OSRA, programs failing for missing targets were 5 → 3 MIPS, 3 → 0 ARM and 0 → 0 x86-64. With it, x86-64 still had 163 skipped, 343 passed and 61 failed tests. Its 94.84% mean coverage against debug information coexisted with 12.87% extra translation.

A split address construction across a MIPS call escaped tracking. Better ABI information could help. No misses on exercised x86-64 paths gives no bound on a new input.

## 2017 — structure

[CC, §§4–5 and Tables 1–2](https://rev.ng/downloads/cc-2017-paper.pdf) groups equivalent conditions, recognizes a saved next PC including delay slots and uses calls, unused global data and filtered constants as candidate entries. Unknown indirect branches can resemble returns. [The pinned analysis](discovery.md#where-a-function-comes-from) has a more specific marker, model entries, clobber and stack summaries, return and tail classification. Reading code as data is enough to challenge a filter that discounts load addresses.

- **Population.** LLVM 3.8, QEMU 2.5.0. 105 stripped static Linux coreutils, x86-64, MIPS and ARM, GCC and Clang, O2/O3/Os. Heterogeneous servers. In that ISA order the GCC O2 rev.ng weighted best-match function Jaccard percentages were 98.00 / 94.30 / 95.60. Average peak RSS was 248.59 / 628.95 / 463.88 MiB. MIPS O3 reached 4,325.39 MiB on that average.
- **Timing baseline.** CFG and function recovery only, GCC O2 `ls`, ten-run means on a four-core 2.7 GHz Intel i7-6820HQ, 32 GiB. Seconds in the same order, rev.ng 44.57 / 222.11 / 119.53, IDA 5.17 / 8.06 / 5.39, BAP 35.33 / unavailable / 25.48, angr 384.15 / 273.83 / 147.82.

A high weighted overlap can hide a single missing entry. Even perfect function boundaries say little about admissible incoming state.

## 2019 — isolation

[BAR, §§II–IV, Figs. 1–3](https://rev.ng/downloads/bar-2019-paper.pdf) uses two stacks, entry trampolines and ELF/libgcc unwinding to discard host frames on surprises. It describes an exception on a function-dispatch miss and a check against the expected fallthrough on return. [The pinned source](dispatch.md#which-exits-actually-unwind) has a narrower helper path. The [indirect tail jump](dispatch.md#an-indirect-tail-jump) illustrates another difference. The paper routes the jump through the function dispatcher. At the pin an unmarked, unnamed tail jump via `anypc` can return to the host caller without consulting that switch.

- **Population.** SPECint 2006, twelve benchmarks, x86-64 GNU/Linux GCC 4.9.3, QEMU 2.5.0, LLVM 7.0, ELF section help. Three suite runs per configuration. Intel Xeon L5420 at 2.50 GHz, 6 MB L2, 24 GB RAM.
- **Baseline.** Reported average time relative to native, QEMU 6.11×, root 3.20×, isolation 2.25×. The reported 1.42× is isolation over root. Only four benchmarks took exceptions, from two in omnetpp to 329,261 in gcc. No per-transfer denominator follows.

Isolation can repay duplication. Exception counts say little about cost on a hot loop. Even a perfect unwind cannot supply an untranslated destination. In Forge, a saved host temporary holding the only copy of a return invariant already violates the disposable-host-stack premise.

## ElevatorII — enumerate first, optimize separately

[ElevatorII, §§2–4 and 6, Table 1 and Figs. 6–7](https://arxiv.org/html/2611.19577v1) reports x64 → AArch64. Treat it as a paper design. No implementation audit or independent replication is implied.

- **Population.** 11 of 14 SPECrate 2026 Integer programs, 45 reference inputs, one copy, three exception users omitted. GCC 13.3 O2 for both ISAs. Ubuntu 24.04.2, Linux 6.8, 64-core 3 GHz Ampere Altra N1, 64 GB DDR4-3200. Totals of median wall times over three runs per input and mode. Profile and evaluation used the same inputs.
- **Baseline.** Native AArch64 3,550 s. Static translation 12,060 s (3.40×), observation-guided 8,816 s (2.48×), Box64 0.4.1 dynamic 8,993 s (2.53×), QEMU user 8.2.2 45,108 s (12.70×).
- **Space.** Suite text about 51× native AArch64 text. Confirmed 1.8%, candidate 1.3%, unreached by that walk 96.9% of emitted code. These are neither resident shares nor runtime frequencies.
- **A hot counterexample.** In the separate 708.sqlite variant in Fig. 8, a short interpreter loop pays a bounds check, table load and indirect branch for each bytecode. Profiling finds 480 new entries receiving 81% of sampled landings, yet recovers only 5% of time. With the transformed native program as baseline on the same machine, the paper reports 3.0× for ElevatorII and 2.2× for Box64. Hotness and prediction accuracy alone do not tell us how much dispatch can be removed.

This supports testing locality before discarding cold translations. It gives no held-out estimate for qrencode, compiler peak, Windows service cost or Apple silicon. The [comparison](comparison.md) separates the coverage idea from that stack, ABI and threading model.

## Reading the artifact list

The [artifact reference](https://docs.rev.ng/references/artifacts/) describes products, including a single lifted root, isolated modules communicating via globals, ABI-enforced modules, decompilation and two Linux x86-64 ELF executables. The [pipeline and dependencies](discovery.md#source-boundary) determine what executes. A C archive usable by a parser, a CFG showing an unresolved call or an enriched model does not add a fallback to either executable. A cross-ISA lifting result also does not establish cross-platform runtime availability.
