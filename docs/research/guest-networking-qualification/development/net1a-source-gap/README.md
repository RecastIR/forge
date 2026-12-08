# Original source-admission gap: isolated reproduction

These files retain development observations of the reviewed
`51441f27fefc1b92aca82694b93d811118979075` producer. They are not entries in the
authoritative capture ledger and do not claim qualification of the added code.

[reproduction.json](reproduction.json) records the actual clone, checkout,
inventory query, commit and capture commands and their outputs. Both original
captures reported `passed` while omitting an additional build-eligible Go file
from their source inventory. The benign added initializer only appended its
actual executable path to a selected temporary marker. The retained marker
files each show both the `go run .` capture driver and its separately compiled
model executable executing that initializer.

The reproduction explicitly used Go 1.26.5 with its directory first on PATH,
GOWORK=off, GOFLAGS empty, GOENV=off, GOTOOLCHAIN=local and CGO_ENABLED=0.
NET1A_INVENTORY_MARKER selected a separate temporary marker for each case.
These settings were configured by the reproducer; the original capture format
does not record a full ambient process environment.

Original [uncommitted](uncommitted-receipt.json) and
[committed](committed-receipt.json) receipt bytes are retained unchanged.
[retained-files.json](retained-files.json) lists their digests and those of the
actual markers, benign source, command report and producer bundle. The bundle
retains isolated child `e6aa9aae581bed81f57bf222cf138220c3e157b8` and requires the
preserved reviewed baseline `51441f27fefc1b92aca82694b93d811118979075`.

The subsequent fixes are described in [the source contract](../../source-inventory.md).
The development receipts remain successful outputs of the original inadequate
admission mechanism; they are not relabeled as successful strengthened evidence.
