"""Bounded synthetic replay. Generate the trace incrementally in a disposable directory."""
from hashlib import sha256
import gzip
import json
from pathlib import Path
import sys
import tempfile
import tracemalloc

sys.path.insert(0, "tests/integration")
from test_qualify_native_ctest import memory, process, qualification, sample

reader = qualification.verifier
header = dict(schema=reader.SCHEMA, binding={"synthetic": True}, pid=42)
stamp = qualification.process_policy.digest(header)


def measure(n, path):
    with gzip.open(path, "wt", encoding="utf-8") as trace:
        def write(item):
            trace.write(json.dumps(item, separators=(",", ":")) + "\n")

        write(header)
        for i in range(n):
            item = sample(i)
            if i % 40 == 0:
                item["probes"].update(memory())
            item["rows"] += [process(43, 42 if not i else 1, 43), process(44, 43, 44)]
            item.update(lookups=[[43, [43, 123, 123456]], [44, [44, 123, 456789]]], rss_kib=1200, trial=stamp)
            write(item)
        limit = n * 250_000_000
        write(dict(trial=stamp, final=[[43, None], [44, None]], ns=limit + 2))
    raw = path.read_bytes()
    receipt = dict(binding=header["binding"], trace_sha256=sha256(raw).hexdigest(), attempts=n)
    owner = dict(events=[[0, "acquire", 42], [limit, "observe", 0], [limit + 1, "release", None]],
                 primary="exit")
    tracemalloc.start()
    replay = reader.Sampling(owner, 42)
    assert replay.trace(path, receipt)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert replay.count == n and replay.peak == {"rss_kib": 1200, "attempt": 1}
    return dict(attempts=n, compressed=len(raw), expanded=len(gzip.decompress(raw)),
                reader_traced_peak_bytes=peak, peak=replay.peak)


with tempfile.TemporaryDirectory() as folder:
    print(json.dumps([measure(n, Path(folder) / "trace.gz") for n in (100, 1000, 6000)], indent=2))
