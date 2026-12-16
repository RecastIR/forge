"""The private receipt ZIP is a bounded journal. Never extract a member by name."""
import struct
from zipfile import ZIP_DEFLATED
import zlib

from origins import MIB, sha
from strict import Rejected, parse, require

NAMES = ("context.json", "plan.jsonl", "execution.jsonl", "manifest.jsonl", "summary.json")
LIMITS = (MIB, 64*MIB, 96*MIB, 24*MIB, MIB)
MAX_LINE = 3*MIB


class Journal:
    def __init__(self, root):
        raw = root.read("receipts.zip", "archive", 32*MIB)
        position = raw.rfind(b"PK\005\006")
        require(0 <= position and position+22 <= len(raw), "archive.truncated", "archive")
        require(position+22 == len(raw), "archive.tail", "archive")
        _, disk, start, count, total, size, offset, comment = struct.unpack_from("<4s4H2LH", raw, position)
        require(disk == start == comment == 0 and count == total == len(NAMES) and size <= 1024
                and offset+size == position, "archive.directory", "archive")
        self.hashes = {}
        self.lengths = {}
        self.members = {}
        self.raw = raw
        # Parse the bounded ordinary directory directly. No ZIP64 locators,
        # variable metadata, alternate names, secondary indexes or gaps.
        try:
            self.directory(offset, position)
        except struct.error as error:
            raise Rejected("archive.invalid", "archive") from error

    def directory(self, offset, end):
        raw = self.raw
        pos = 0
        directory = offset
        for key, limit in zip(NAMES, LIMITS, strict=True):
            central = struct.unpack_from("<4s6H3L5H2L", raw, directory)
            require(central[:7] == (b"PK\001\002", 0x314, 20, 0, ZIP_DEFLATED, 0, 33)
                    and central[10:15] == (len(key), 0, 0, 0, 0)
                    and central[15] == 0o600 << 16 and central[16] == pos
                    and raw[directory+46:directory+46+len(key)] == key.encode(),
                    "archive.directory", key)
            directory += 46 + len(key)
            crc, compressed, size = central[7:10]
            require(size <= limit and 0 < compressed <= offset-pos, "archive.entry", key)
            header = struct.unpack_from("<4s5H3L2H", raw, pos)
            require(header[0] == b"PK\003\004" and header[1:] == central[2:12], "archive.header", key)
            pos += 30
            require(raw[pos:pos+len(key)] == key.encode(), "archive.name", key)
            pos += len(key)
            self.members[key] = (crc, compressed, size, pos)
            pos += compressed
        require(pos == offset and directory == end, "archive.offset", "archive")

    def read(self, name):
        crc, compressed, size, pos = self.members[name]
        inflater = zlib.decompressobj(-15)
        try:
            data = inflater.decompress(memoryview(self.raw)[pos:pos+compressed], size+1)
        except zlib.error as error:
            raise Rejected("archive.invalid", name) from error
        require(len(data) == size and inflater.eof and not inflater.unused_data
                and not inflater.unconsumed_tail, "archive.size", name)
        require(zlib.crc32(data) == crc, "archive.crc", name)
        self.hashes[name] = sha(data)
        self.lengths[name] = len(data)
        return data

    def one(self, name):
        key = name + ".json"
        data = self.read(key)
        require(data.endswith(b"\n"), "json.tail", "archive")
        return parse(data[:-1], name)

    def lines(self, name):
        key = name + ".jsonl"
        data = self.read(key)
        require(data.endswith(b"\n"), "json.tail", "archive")
        start = 0
        count = 0
        while start < len(data):
            end = data.find(b"\n", start)
            count += 1
            require(count <= 40000 and 0 < end-start <= MAX_LINE, "json.bound", key)
            yield data[start:end]
            start = end+1
