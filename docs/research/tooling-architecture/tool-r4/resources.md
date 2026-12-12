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

## Full worker memory checks

The [final worker](offline.md) at `c74154c1af48c7c5cc424d8e493471093f97a9b9` ran seven fresh bare `--admit` processes on Darwin arm64. Its SHA-256 matched the [sealed worker](lifecycle-r4.json). Every invocation received the authenticated Dev run ID and configured inventory. The [worker record](resource-results.json) reports Darwin `wait4` peak bytes and CPU seconds, including process startup. The local stress checks overlapped other validation and establish no latency target.

| Report | Exit and observation | Peak RSS, MiB |
| --- | --- | ---: |
| Original Dev | 0, original success note | 9.84 |
| Dense, payload one byte below ceiling | 1, missing name | 717.53 |
| Dense, payload at ceiling | 1, missing name | 717.33 |
| Dense, one extra retained byte | 3, resource limit | 716.78 |
| Expanded Dev, file and payload at ceilings | 0, original success note | 498.67 |
| Expanded Dev, one extra retained byte | 3, resource limit | 497.36 |
| 256 MiB file plus one byte | 3, resource limit | 5.39 |

Dense cases deliberately have no name, so ordinary policy rejects before configuration. Expanded Dev keeps the complete suite and receipts intact, adding text to one ordinary case and ignored suite text. This exercises the entire successful path, including configuration, at both byte ceilings. All stdout was empty. Success appended exactly the original Python stage note. Typed policy and resource errors preserved the existing summary file byte for byte. These synthetic files provide no new execution evidence.

<details>
<summary>Reproduce the seven worker checks</summary>

Run from the repository root on Darwin arm64 with the [verified worker](offline.md) as `WORKER` and the directory containing the original Dev XML and configured inventory as `DEV`. Compare the printed binary hash with the offline and sealed records.

```sh
python3.12 -B - "$WORKER" "$DEV" <<'PY'
import hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
sys.path.insert(0, "docs/research/tooling-architecture/tool-r4")
from resources import MIB, dense, document, repeat, current

worker, dev = (Path(p).resolve() for p in sys.argv[1:])
pin = json.loads((current.HERE / "current.json").read_bytes())
row, = (r for r in pin["observations"] if r["case"] == "original" and r["preset"] == "dev")
xml = (dev / "required-tests.xml").read_bytes()
inventory = dev / "inventory.json"
current.same(current.digest(xml), row["xml_sha256"])
current.same(current.digest(inventory.read_bytes()), row["inventory_sha256"])
run = pin["producer"]["run_id"]
cases = ET.fromstring(xml).findall(".//testcase")
retained = sum(len(k.encode()) + len(v.encode()) for c in cases for k, v in c.attrib.items())
retained += sum(len((s.text or "").encode()) for c in cases for s in c if s.tag in ("system-out", "system-err"))

def expanded(f, delta):
    # Keep every configured observation and process record. Pad only an
    # ordinary case with additional streams and the suite with ignored text.
    start, rest = xml.split(b"</testcase>", 1)
    f.write(start)
    n = 192 * MIB - retained + delta
    for i in range(25):
        f.write(b"<system-out>")
        repeat(f, n // 25 + int(i < n % 25))
        f.write(b"</system-out>")
    body, tail = rest.split(b"</testsuite>", 1)
    f.write(b"</testcase>" + body)
    tail = b"</testsuite>" + tail
    repeat(f, 256 * MIB - f.tell() - len(tail))
    f.write(tail)

records = []
with tempfile.TemporaryDirectory() as tmp:
    path, note = Path(tmp) / "report.xml", Path(tmp) / "summary"
    cmd = [worker, "--admit", "--preset", "dev", "--run-id", run, "--inventory", inventory, "--", path]
    for shape, delta, expected in [("dev", 0, 0), ("dense", -1, 1), ("dense", 0, 1),
                                   ("dense", 1, 3), ("expanded", 0, 0), ("expanded", 1, 3), ("file", 1, 3)]:
        with path.open("wb") as f:
            if shape == "dev":
                f.write(xml)
            elif shape == "file":
                document(f, 256 * MIB + delta)
            else:
                (expanded if shape == "expanded" else dense)(f, delta)
        note.write_bytes(b"previous\n")
        env = dict(os.environ, GOMAXPROCS="2", GITHUB_STEP_SUMMARY=str(note))
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            with subprocess.Popen(cmd, stdout=out, stderr=err, env=env) as child:
                _, status, usage = os.wait4(child.pid, 0)
                child.returncode = os.waitstatus_to_exitcode(status)
            out.seek(0)
            err.seek(0)
            current.same((child.returncode, out.read()), (expected, b""))
            error = err.read()
        if expected == 0:
            current.same(error, row["python_stderr"].encode())
            current.same(note.read_bytes(), b"previous\n" + error)
            code = "success"
        else:
            detail = json.loads(error)
            code = "resource_limit" if expected == 3 else "missing_name"
            current.same((detail["kind"], detail["code"], detail["path"]),
                         ("resource_limit" if expected == 3 else "policy", code, str(path)))
            current.same(note.read_bytes(), b"previous\n")
        records.append(dict(shape=shape, delta=delta, bytes=path.stat().st_size, status=expected, code=code,
                            summary_appended=expected == 0, rss_bytes=usage.ru_maxrss, cpu_s=usage.ru_utime + usage.ru_stime))
print(json.dumps(dict(sha256=hashlib.sha256(worker.read_bytes()).hexdigest(), samples=records), indent=1))
PY
```

</details>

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
