# IO.1b experimental qualification

This directory contains isolated native reference specimens and an independent
operation-lifecycle model for the [architecture report](../guest-io-execution-architecture.md).
No fixture links Forge or admits a new production API.

## Capture and validation boundary

The audited baseline is `2f27727a35f56a1d9977e38c3af7a4a58bffe594`.
Commit each producer before capture. `capture.py` requires an exact requested
revision and records the source scope, SHA-256 identities, host/SDK/compiler,
commands, binary identity, raw stdout/stderr and normalized observations. It
retains a failed receipt when compilation, execution or semantic validation
fails. Output directories must be fresh. `--allow-dirty` is development-only
and cannot enter historical qualification.

`validate.py` verifies immutable receipt hashes and committed producer files,
then validates scenario-specific fields, exact JSON types and semantic
relationships. Current predicates are explicitly bound to audited historical
fixture/predicate hashes in `semantic-profiles.json`. Raw/normalized equality
alone is insufficient. Corruption controls rewrite both observations and raw
output and recompute their digest; valid nondeterministic characterizations
must still pass.

Native Windows x64 and Darwin ARM64 are separate profiles. Linux x86_64 runs
only the independent model. ASan/UBSan, where selected, instrument only the
standalone fixture translation unit and its exercised paths. The fixed sanitizer
environment disables leak detection, requires a nonzero failure exit, and
records that neither race detection nor global leak detection is claimed.
System libraries, kernels and Forge are not instrumented. Native/API fixture
success is not evidence of production Forge correctness.

The capture ledger is append-only during this investigation. Historical failed
receipts stay failed; later fixes receive new producer commits and captures.
Hosted entries bind run/attempt/job/artifact metadata, producer head, workflow
event revision and workflow bytes. Offline consistency does not independently
authenticate execution or recover expired artifacts.

## Reproduction

From the repository root, after committing the producer:

```sh
IO1B_REVISION=$(git rev-parse HEAD)
python3 -B docs/research/guest-io-qualification/capture.py --kind model \
  --expected-revision "$IO1B_REVISION" --output build/tmp/io1b-model-release
python3 -B docs/research/guest-io-qualification/capture.py --kind model --profile sanitize \
  --expected-revision "$IO1B_REVISION" --output build/tmp/io1b-model-sanitize
python3 -B docs/research/guest-io-qualification/validate.py historical --require-profiles --self-check
python3 -B docs/research/guest-io-qualification/validate.py applicability --revision HEAD --require-profiles
```

For native Windows, select MSVC `14.44.35207` and Windows SDK `10.0.26100.0` on
an x64 Windows host and use `--kind windows`. For native Darwin ARM64, select
the native compiler with `--compiler "$(xcrun -f clang++)"` and use `--kind darwin`
for release and sanitizer captures. The exact hosted recipes are
[Windows](windows-ci.yml) and [Darwin](darwin-ci-steps.yml). The latter temporarily
reuses the ordinary macos-dev allocation; no fourth macOS allocation or permanent
workflow is introduced.

## Qualification inventory

| Profile | Scenario scope | Authority |
| --- | --- | --- |
| Windows named pipes/events/IOCP | IO-O01–IO-O09, including five IOCP mode cases | [Fixture](windows.c), [semantic predicates](windows_semantics.py), [contract limits](windows-contracts.md) |
| Darwin pipe/kqueue/dispatch | IO-H01–IO-H06 | [Fixture](darwin.cpp), [semantic predicates](darwin_semantics.py), [mechanism limits](darwin-mechanisms.md) |
| Independent lifecycle | IO-M01–IO-M21, including bounded interleaving enumeration and defined negative controls | [Fixture](lifecycle.cpp), [semantic predicates](model_semantics.py), [scenario obligations](lifecycle-model.md) |

Retained results and final repository-check status are recorded below when
captured; an empty ledger is not a successful native qualification.
