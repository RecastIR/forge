# Supplemental textual IR comparison

All five shared immutable workload inputs produced **byte-identical textual IR**
from baseline `7cfd438fa77baa7feff14261b03a206b8738ffe5` and candidate
`22702b812bb3fee7601e657c45c53b39d4786cc5`. All ten compiler invocations succeeded,
and the complete compiler count vectors matched in every pair. This checks the
serialized output contract in addition to the O0/O2 object comparison in the
[main report](../compilation-backend-lifetimes.md).

The comparison ran after the timed resource capture, using its freshly rebuilt
drivers and the exact same input paths and PE bytes. Driver and relevant source
hashes were checked against that capture before and after these runs. No output
normalization was applied.

| Shared input | Exact IR bytes per role | Pair result |
| --- | ---: | --- |
| `large-body-1000` | 727,586 | Identical |
| `wide-3000` | 3,585,703 | Identical |
| `dense-1000` | 5,200,363 | Identical |
| `deep-3000` | 3,220,490 | Identical |
| `large-body-10000` | 7,500,166 | Identical |

This uses the benchmark driver's existing `ir` mode with `O0`. That mode emits
the complete managed-process module and does not launch the optimizer or native
backend; it rejects an `O2` selection. This is an IR preservation check, not a
second resource experiment, native executable test or independent guest-semantic
comparison. Function-entry API coverage remains with the focused compiler tests.

## Evidence and reproduction

The [comparison record](ir-equivalence.json) contains exact source/driver/input/
IR identities, process arguments and statuses, complete count vectors, and the
paths and hashes of raw stdout/stderr. The
[compressed raw evidence](ir-equivalence-22702b8.tar.xz) includes those receipts,
the exact IR bytes (deduplicated by SHA-256), a file-hash inventory, and the
`capture_ir.py` script used for this check. Every retained file was read back
from the archive and checked against its hash. The
[archive inventory](ir-equivalence-files.json) records its size and SHA-256.

First reproduce and replay a clean resource capture using the main report's
instructions. Then extract the IR evidence archive and run its script against
that fresh capture and a new output directory:

```sh
python3 -B /absolute/extracted/ir-equivalence-22702b8/capture_ir.py \
  --capture /absolute/fresh-resource-capture \
  --out /absolute/fresh-ir-comparison
```

The script selects both drivers and the five input identities from the resource
capture. Its process receipts retain the direct compiler commands as well. The
30-second timeout applies separately to each invocation; all observed calls
finished successfully. Toolchain executables are identified by the main capture
and are not bundled in these archives.
