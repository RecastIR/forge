# Amended Darwin ARM64 platform proposal

**Unapproved and unrun.** This amends the [Q3b proposal](../tool-r7-q3b/platform-qualification.md) without changing that file. Every price, containment rule, witness, stop rule and authority requirement stays in force unless it is replaced below.

## Revision binding

The Q3b proposal froze `e522ad4`, which is superseded. If an allocation is approved, bind it to the measured Q3b.1 revision:

| Item | Value |
| --- | --- |
| Revision | [`d57e97664733b7e38f62697f30a04ea5d1c4fb1f`](https://github.com/RecastIR/forge/commit/d57e97664733b7e38f62697f30a04ea5d1c4fb1f) |
| Tree | `e1a8bf007e6bedec8b7bd4bcab3554f6e2e456e8` |
| Tools subtree | `359f57f8e59a0511464d92b31fbb1ae7f492f1ba` |
| Expected input maps | [impact.json](evidence/impact.json) |

A later revision needs a new review and an explicit binding, even if its tools bytes are identical.

## Private CTest phase changes

The private CTest phase keeps its ten-minute ceiling, its ten cases and its doubling. Two of those cases change:

| Case | Change |
| --- | --- |
| Earlier enclosing expiry | Now required to refuse admission when the five-second allowance cannot fit before the boundary |
| Five-second exhaustion | Must stop the group before the boundary and issue no lifecycle call at or after it |

Exhaustion must also report the retirement as unresolved, with these consequences:
- the `.ctest-unsettled` claim stays;
- the build root stays quarantined;
- Make acknowledgement and admission are refused;
- releasing the handle counts as cleanup only.

The phase adds two witnesses within its existing ceiling:
- a run whose cutoff falls during launch;
- a run in which natural exit races the cutoff.

Each case needs an independent clock record of the following, with the inequalities from the [boundary contract](boundary.md):
- the cutoff;
- the retirement start;
- the budget;
- the boundary.

## Polling cost (F3)

Record the CPU and wake-up cost of the 1 ms CTest poll during the private CTest cases, using only the observers already in the plan. Report the measurement; it does not justify any policy change. The plan adds no new phase or time.

## Native workflow

The amended workflow is not part of this allocation. Any hosted run of it requires separate authorization under the [hosted runner policy](../../../testing.md#hosted-macos-runners).
