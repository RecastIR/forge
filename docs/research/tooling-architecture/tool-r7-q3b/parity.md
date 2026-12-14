# Adapter parity and changes

| Decision | BUILD | Private R7 CTest |
| --- | --- | --- |
| Entry | Existing capture.runBound, including preparation | Existing operation.invoke for full Release listing, filtered or ordinary listing and execution |
| Launch | Preserve effective argv, directory, PWD, inherited environment, null stdin and private session. Cmd supplies argument/environment semantics only. | Recheck CTest path and hash. Use the same argv, source directory, explicit environment, null stdin and worker descriptors. Establish a private process group within the session. |
| Execution clock | 120 seconds per preparation command and 20 per probe command | Keep the existing matched non-Release 900-second argument, Release filter, per-test watchdogs and enclosing cancellation. No new execution timer. |
| Retirement | One second. Preserve BUILD's overrun diagnostic. | Experimental **five seconds** from retirement entry, including the final observation on a latched stop, capped by any earlier known enclosing deadline. No reset for polling, intervention, waiting, absence, release or inventory EOF. |
| Outcomes | Preserve primary return code, separate signal, timeout and cancelled flags, ordered v5 steps and independent review. Expected nonzero diagnostics still require the exact rejection. | Preserve signed exit and external status, cancellation 130, earlier Make failure, inspection, oracle and publication ordering. Record the primary independently of cleanup. An unobserved exit remains absent. |
| Streams | Exclusive stdout/stderr files. On uncertainty retain partial paths without final hashes. Inhibit subsequent commands. | Inherit execution stdout and all stderr. Only listing stdout enters the owned pipe. Keep 16 MiB inventory, 1 MiB passed and failed output settings and 256 MiB report cap. |
| Release | Retirement alone cannot pass a command. | Require settled registrations including full Release when applicable. Recheck status, claim, lock and evidence. Only successful registration-only or eligible fixtures can release. An intact application execution alone cannot. |

## Deliberate R7 differences from the baseline

The stage used to start and wait for CTest through CommandContext. Its cancellation acted on the direct child. Its stdout copier could wait indefinitely for an inherited writer. The replacement group is isolated from Make and the worker. A stop is a request to the sole owner, subject to the same revalidation and permanent seal used by BUILD. The extra four seconds over BUILD's policy are a trial allowance for group retirement and listing drain. No timing data establishes a sufficient production duration.

A pollable pipe is required before acquiring a listing child. Overflow or a read error requests cancellation. Missing EOF, an overrun, unexpected members or uncertain retirement veto completion even on exit zero. A nonempty failed listing prefix is retained separately as `registered.partial` or `inventory.partial`. Inherited descriptors are borrowed directly. There is no hidden copier for arbitrary writers. An unsupported destination fails closed. The caller owns downstream sinks.

A private optional `Lifecycle` member carries the trace, routing, budget, elapsed time, timeout and completion. Completion describes the process and stream evidence. A settled nonzero exit can still supply the report for failure analysis. It cannot authorize release. An unresolved zero exit cannot acknowledge success to Make or open XML admission. The live owner never consumes a replay file as authority. Make's separate acknowledgement and wait are unchanged in ownership and are outside the child retirement window. Loss of Make requests cancellation. A vanished worker or lost supervising driver still needs Q3c.

No caller protocol, CTest schedule, worker count, environment policy, build-root claim, locked open-description transfer, run ID, executable binding or canonical selection was broadened. The registration and private fixture gates remain separate from full application qualification.
