# TOOL.R7-Q3b · Shared platform lifecycle

**Draft for independent implementation review. Platform qualification pending.**

The second consumer is the authenticated CTest operation already owned by the sealed R7 worker. The full Release listing, scoped listing and execution now enter the same [reserved wait owner](../../../../tools/internal/reservedwait/owner.go) as BUILD. Make keeps its own wait and locked handoff. BUILD retains its one-second retirement policy, file evidence, coupled v5/v3 generation and independent validator. R7 has a separate experimental five-second ceiling, bounded listing drain, earlier deadline cap and conservative release checks.

The measured implementation is [`e522ad4ca3a8fabd7061b0346ff932ca1d22822f`](https://github.com/RecastIR/forge/commit/e522ad4ca3a8fabd7061b0346ff932ca1d22822f), tree `eae5e73356708a6185e0cc98ef4144c00401ec77`, based on [the accepted candidate](https://github.com/RecastIR/forge/commit/482f269d84f4a676a0ca1b2a531c671f6e13fdec). Publication material is outside the measured tools tree.

## Review route

| Record | What to verify |
| --- | --- |
| [Frozen inventory](inventory.md) and [expected observations](expected.tsv) | Original callers, contracts and adverse witnesses |
| [Design](design.md) and [parity](parity.md) | Authority, failure boundaries, resource lifetimes and policy differences |
| [Verification](verification.md) and [retained evidence](evidence/) | 59 process scripts across two consumers, 436 rejected trace omissions, ten paired implementation omissions and retained development failures |
| [Provenance](provenance.md) and [impact](impact.md) | 34 BUILD inputs, 58 active worker inputs per target, 459 direct contracts unchanged, 29 prospective identities changed |
| [Platform proposal](platform-qualification.md) and [decisions](decisions.md) | Separate Darwin authorization, independent review and unresolved policy |
| [Checksums](SHA256SUMS) | From this directory use `shasum -a 256 -c SHA256SUMS` to check the research bundle |

## Limits preserved

The offline run grants no qualification credit. Preserve [Q3.0a](../tool-r7-q3-0a-acceptance/README.md) within scope. Historical settlement is **UNCONFIRMED**. CUST-01 covers only six missing temporary retirement records. Original custody failures and both claims stand. Neither quarantine, its aliases, markers nor former scratch locations participated in this work.

One development slot, no heavy allocation, no operational host inventory, sealed or live fixtures, hosted dispatch, production authority transfer, successor activation or merge. Preserve the two-task limit and at most one separately approved Forge heavy allocation. Keep PRs [#129](https://github.com/RecastIR/forge/pull/129) and [#133](https://github.com/RecastIR/forge/pull/133) frozen and [#132](https://github.com/RecastIR/forge/pull/132) with its failed evidence. All [inherited qualification obligations](impact.md) remain. Q3c and Q4b have not begun here.
