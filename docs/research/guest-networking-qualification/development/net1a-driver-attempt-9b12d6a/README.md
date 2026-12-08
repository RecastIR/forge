# Incomplete NET.1a source-admission attempt

Producer `9b12d6a164404687d0150ed7fbbcfacb30792610` is retained at
`evidence/net1a-model-producer`. The canonical single-file launcher built the
capture driver successfully with Go 1.26.5 and `-trimpath`. The driver then
rejected the standard-library import `bytes` during source admission. Its failed
receipt retains the actual stage, source inventory and driver proof, but has no
completed source map, specimen commands or model observations.

[attempt.json](attempt.json) records the invocation, observed failure stage and
raw record digests. [driver-build.json](driver-build.json),
[driver-execution.json](driver-execution.json) and [receipt.json](receipt.json)
are the original outputs. This is an explicitly **unsupported incomplete
source-admission failure contract**, preserved outside the authoritative capture
ledger. It supplies no native or model qualification and is not counted as a
qualified failed capture. The correction and successful follow-up are identified
in the [NET.1a validation record](../../net1a-validation.md).
