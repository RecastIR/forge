# Resource bounds for completed CTest reports

The [input reader](../../../../tools/internal/ctestinput/read.go) and [admission profile](../../../../tools/internal/ctestreport/admission.go) at `264551ccd3c583fbb5a64e7803de1ae3c502f74e` retain all nine [R2 starting ceilings](../tool-r2/README.md#resource-and-memory-safety). They apply to `--admit`. Existing `Parse` and `Validate` callers retain their grammar-derived limits. Each operation borrows one input snapshot for one strict walk through EOF. No decoder views, partial reports or cross-operation cache escape.

| Resource | Inclusive ceiling | Counting rule |
| --- | ---: | --- |
| Report | 256 MiB | Entire raw file, including any BOM |
| Depth | 256 | Root at one |
| Attributes per tag | 1,024 | Includes namespace declarations |
| Individual attribute | 1 MiB | Decoded UTF-8 value, including on ignored elements and namespace declarations |
| Markup token | 16 MiB | Raw bytes including delimiters. Split text and CDATA follow the pinned decoder's piece rules |
| Stream | 8 MiB | Decoded UTF-8 direct text through the first child element, across pieces, CDATA, comments and processing instructions |
| Cases | 4,096 | All unqualified descendant occurrences, including unnamed and duplicate cases |
| Direct streams per case | 64 | Both channels together, including empty streams |
| Retained payload | 192 MiB | Every direct stream byte and each retained attribute's expanded key and decoded value. Charge the braces and URI in every `{uri}local` spelling even when storage is shared |

The [six R2 reports](../tool-r2/results/resources.json) reached 951,056 file bytes, depth three, eight attributes, 36 attribute value bytes, 464,488 direct text bytes, 89 cases and one stream per case. Rechecking the three authenticated current pairs with ElementTree gave up to 943,151 retained bytes, 89,102 configured inventory bytes and 860 JSON bytes per process record, excluding its prefix and terminator. See [observations](resource-results.json) under `repeat.authenticated`. The 192 MiB allowance can accommodate two 1 MiB streams for each of 89 cases with room for metadata. Escaping and additional cases can still exceed independent file or payload limits. Configured and record JSON have [separate bounds](../../../../tools/internal/ctestadmission/config_json.go).

## Ownership and failure

* A nonblocking open avoids waiting for a FIFO writer. The descriptor must identify a regular file. Check its size before one exact-size allocation, read the expected bytes and probe one byte for EOF even at the ceiling. Reject short reads, growth, observed replacement, size or modification-time changes, and close errors. A completed producer remains a precondition. Checking metadata cannot prove a coherent snapshot during arbitrary concurrent in-place writes.
* Acquisition overflow returns `ctestinput.ErrLimit` through the path error. After acquisition, `ParseAdmission` rechecks file length, limits the declaration before matching it, and sets the pinned decoder limits. Only three exact decoder limit messages map to resource errors. Other syntax failures retain the reviewed token-start offsets, including BOM and split-run adjustments.
* Check counts before appending occurrences or streams. Subtract each decoded piece and expanded attribute component from the remaining budget before retaining it. Reject any excess as `Problem.Code == "resource_limit"`. The admission command reports resource errors with status 3. Valid syntax alone establishes no admission result.
* The decoder owns token views. One operation-local slice copies consecutive partial pieces, then the destination stream owns a separate copy. Clearing the original input, overwriting scratch in another stream, and nesting a testcase inside a stream all leave earlier facts unchanged. The decoder is released on every exit.

## Memory observations

The [independent generator](resources.py) and [Go probe](resource_probe.go) ran on Darwin arm64 with Go 1.27.4 and two Go schedulers. Each sample uses a fresh child of a small launcher. Allocation counters and wall time cover acquisition and parsing. CPU and peak RSS cover the complete child, including startup and fact-count checks. The probe tests the input and XML packages only. CLI policy, JSON, summaries and lifecycle ownership have additional costs.

Both final batches passed 27 below, at and above boundary trials, two combined trials, a fragmented stream trial and a late malformed suffix. The probe SHA-256 matched across these batches. The [raw ledger](resource-results.json) includes all observations. Values below are from `repeat`.

| Shape | Outcome | Allocated bytes | Peak RSS, MiB |
| --- | --- | ---: | ---: |
| 256 MiB file, ignored text | Parsed | 268,437,384 | 262.3 |
| File one byte over | Acquisition rejected | 1,048 | 5.3 |
| 192 MiB across 25 streams | Parsed | 447,192,416 | 402.3 |
| One extra byte across 25 individually valid streams | Payload rejected | 439,132,320 | 394.5 |
| 192 MiB in 16 KiB CDATA sections | Parsed | 1,266,122,128 | 634.0 |
| Dense 256 MiB file at six limits | Parsed | 781,386,440 | 716.3 |
| Same file size, one extra retained byte | Payload rejected | 781,377,240 | 716.5 |

The dense input reaches depth 256 with 4,096 cases, 1,024 attributes and 64 streams each. Its 172 MiB of text and 20 MiB of keys reach the payload ceiling. The 4,194,304 three-string attribute slots alone require another 192 MiB on this target. The raw input, stream storage, decoder state, metadata, spare capacity and garbage collector all contribute to RSS. These observations do not establish a hard RSS ceiling or a safe parallel job count.

The two pre-commit pilots retain the original measurements before adding stream-count and fragmentation checks. For 25 streams at the payload ceiling, reusing split-run scratch reduced measured allocation from 1,309,515,120 to 447,192,432 bytes. A single 8 MiB stream increased from 52,734,864 to 61,115,280 bytes. Many separate small CDATA sections still grow the retained builder repeatedly. Concurrent local validation affected both final batches. Dense success took 2.63 and 2.47 seconds wall against 0.67 and 0.64 seconds CPU. Use these as memory stress observations only.

## Replay

Use a verified Go 1.27.4 installation and disposable cache directories. Run from the repository root. The Python 3.15.2 research harness generates inputs and checks independent expectations outside the measured worker. The race detector uses a local C compiler.

```sh
export GOENV=off GOWORK=off GOTOOLCHAIN=local GOFLAGS= GOEXPERIMENT= CGO_ENABLED=0
export GOPROXY=off GOSUMDB=off GOMAXPROCS=2
D=docs/research/tooling-architecture/tool-r4
(
  cd tools
  go test -mod=vendor -count=1 ./internal/ctestinput ./internal/ctestreport
  go vet -mod=vendor ./internal/ctestinput ./internal/ctestreport
  CGO_ENABLED=1 go test -mod=vendor -race -count=1 ./internal/ctestinput ./internal/ctestreport
  go test -mod=vendor -run='^$' -fuzz='^FuzzAdmission$' -parallel=2 -fuzztime=20s ./internal/ctestreport
)
gofmt -l tools/internal/ctestinput tools/internal/ctestreport "$D/resource_probe.go"
python3 -B "$D/resource_omissions.py"
python3 -B "$D/resources.py"
```

Focused tests, race, vet and formatting passed. The final bounded fuzz campaign passed 171,861 executions. [Compiled controls](resource_omissions.py) detected all nine R2 reader and ownership omissions plus 15 acquisition and resource omissions. [Assertion excerpts](resource-omissions.json) normalize only a printed sentinel pointer address. The other three R2 omissions concern stream policy in the admission package. Neither this replay nor the native Darwin Go measurements establish guest-process settlement or production qualification.
