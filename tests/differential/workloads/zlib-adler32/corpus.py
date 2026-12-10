"""Print the frozen corpus receipt. This independent scalar oracle does not run the PE."""
from hashlib import sha256
import json
import struct
import zlib

CAPACITY = 11111
PRIOR = zlib.adler32(b"abc")
CASES = (
    (0, "zero", 1, [0], "Valid pointer and empty input"),
    (1, "high", 1, [1], "Single-byte fast path"),
    (15, "alternating", 1, [15], "Last short-loop length"),
    (16, "incremental", 1, [16], "First unrolled group"),
    (17, "random", 1, [17], "One group and a scalar tail"),
    (5551, "high", 1, [5551], "Maximum bytes immediately below NMAX"),
    (5552, "zero", 1, [5552], "One complete block with no tail"),
    (5553, "incremental", 1, [5553], "One block and one remaining byte"),
    (11111, "random", PRIOR, [11111], "Two blocks plus seven bytes following the abc prefix"),
    (11111, "random", PRIOR, [5552, 5552, 7], "Identical bytes and seed over three invocations"),
)


def case_bytes(length, pattern):
    data = bytearray(length)
    state = 0x13579bdf
    for index in range(length):
        if pattern == "random":
            state ^= (state << 13) & 0xffffffff
            state ^= state >> 17
            state ^= (state << 5) & 0xffffffff
            data[index] = state & 255
        elif pattern == "incremental":
            data[index] = index & 255
        elif pattern == "alternating":
            data[index] = (0xaa, 0x55)[index % 2]
        elif pattern == "high":
            data[index] = 255
    return bytes(data)


def receipt():
    rows = []
    stream = sha256()
    for case_id, (length, pattern, seed, chunks, why) in enumerate(CASES):
        data = case_bytes(length, pattern)
        # Closed form with unbounded integers, independent of chunked library calls.
        a, b = seed & 65535, seed >> 16
        weighted = sum((length - i) * value for i, value in enumerate(data))
        expected = (((b + a * length + weighted) % 65521) << 16) | ((a + sum(data)) % 65521)
        offset = 0
        actual = seed
        for size in chunks:
            actual = zlib.adler32(data[offset:offset + size], actual)
            offset += size
        if (offset, actual) != (length, expected):
            raise ValueError(f"checksum disagreement in case {case_id}")
        payload = data.ljust(CAPACITY, b"\xcc")
        record = (struct.pack("<4sIIII", b"A1V1", case_id, 0, 0, expected) +
                  b"\xa5" * 32 + payload + b"\x5a" * 32)
        stream.update(record)
        rows.append(dict(id=case_id, length=length, pattern=pattern, seed=seed, chunks=chunks,
                         purpose=why, checksum=expected, input_sha256=sha256(data).hexdigest(),
                         payload_sha256=sha256(payload).hexdigest(), record_sha256=sha256(record).hexdigest()))
    return dict(capacity=CAPACITY, record_size=11195, cases=rows, stream_sha256=stream.hexdigest())


if __name__ == "__main__":
    print(json.dumps(receipt(), indent=2))
