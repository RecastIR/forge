"""Independent references, including the exact bytes behind summarized streams."""
from zipfile import ZipFile
import json
import struct

from obligations import result
from origins import DIFF, INT, check, imports

EXE = "parent:" + INT + "test_executable.py"
REF = "parent:" + DIFF + "reference/"


def long_text(key):
    # Derived from tests/fixtures/crt-vfprintf.s. Each expansion must also
    # satisfy the independently saved Windows length and SHA-256.
    precision = b"42".rjust(512, b"0")
    data = {
        "boundary": b"0".rjust(4096) + b"Z",
        "eilseq": b"A" + b"\r\n"*4095 + b"BC",
        "field_body": b"42".rjust(4095) + b"0023Z",
        "large": b"A"*4094 + b"\r\nBX",
        "mixed": b"#[-2147483648|4294967295|ABCDEF|%|0000000000000000|ffffffff|Mutable|immutable\r\n]\r\n",
        "numbers": b"+000042| 23   |0x0000ab||-1|-9223372036854775808|18446744073709551615|00FFFFFFFFFFFFFFFF",
        "padding": b"42".rjust(4096) + b"  23",
        "precision": (precision+b"|")*3 + precision.rjust(4096),
        "sign": b"42".rjust(4096) + b"+23",
        "trailing": b"42".rjust(4093) + b"23    Z",
        "zero_pad": b"42".rjust(4095) + b"+0023Z",
    }
    if key == "eilseq-prefix":
        return data["eilseq"][:5119]
    return data[key]


class References:
    def __init__(self, folder):
        with imports(folder / "parent", DIFF + "reference"):
            import amsg_exit
            import crt_abort
            import crt_puts
            import crt_streams
            import crt_vfprintf
            import entry_lifecycle
            import virtual_protect
            import virtual_query
        self.abort = crt_abort.reference("windows")["cases"]
        self.puts = crt_puts
        self.fprintf = crt_vfprintf
        self.streams = crt_streams
        self.windows = crt_streams.evidence("windows")
        self.block = b"A\0\r\n\r\r\nZ" + bytes(8186)
        self.fatal = amsg_exit
        self.fatal_rows = amsg_exit.windows_evidence()["observations"]["cases"]
        self.entry = entry_lifecycle
        self.protect = virtual_protect.error_records("windows")
        self.query = virtual_query
        base = folder / "parent" / DIFF
        self.queries = json.loads((base / "reference/virtual-query-windows.json").read_bytes())
        with ZipFile(base / "fixtures/startup/termination/windows-raw.zip") as archive:
            self.startup = json.loads(archive.read("results.json"))

    def printed(self, variant, mode, base, *, puts):
        key = variant + "-" + mode if mode else variant
        route = mode or ("file" if base == 0x180000000 else "pipe")
        if variant == "unknown":
            return result(125, err=b"forge: unsupported legacy MSVCRT vfprintf format or limit\n", route=route)
        if variant == "fault":
            return result(125, err=b"forge: guest memory fault address=0xb0000f60 access=1 reason=2\n", route=route)
        owner = self.puts if puts else self.fprintf
        row = owner.baseline()["windows"][key]
        if "sha256=" in row["stdout"]:
            if puts:
                out = (b"A\r\nB\r\r\nZ" + b"A"*8186 + b"\r\n" if variant == "direct"
                       else b"[" + b"N"*4095 + b"\r\n")
                out = out[:int(row["stdout"].split()[0])]
            else:
                out = long_text(key)
        else:
            out = bytes.fromhex(row["stdout"])
        err = bytes.fromhex(row["stderr"])
        owner.check_observation("windows", variant, route, row["status"], out, err)
        if variant == "pointer":
            out = f"{base + 0x3000:016X}".encode() + out[16:]
        effects = {}
        if mode in ("broken", "full", "short", "prefix"):
            effects = dict(room={"broken": None, "full": 0, "short": 7, "prefix": 5119}[mode],
                           reader_closed=mode == "broken")
        return result(row["status"], out, err, route=route, effects=effects)

    def console(self, event):
        line, v = event.line, event.values
        cases = self.windows["cases"]
        if line == 3196:
            if v["name"] == "block":
                return result(42, self.block, self.streams.block_records(cases))
            row = cases[v["pe"].name]
            return result(row["status"], bytes.fromhex(row["stdout"]), bytes.fromhex(row["stderr"]))
        if line == 3200:
            return result(42, b"#A\0\r\nB\r\r\nZ\r\r\nZ#", None, route="merged")
        if line == 3207:
            return result(125, err=v["diagnostic"])
        if line == 3281:
            row = self.abort[v["variant"] + "-" + v["mode"]]
            err = None if row["stderr"] is None else bytes.fromhex(row["stderr"])
            return result(row["status"] & 255, bytes.fromhex(row["stdout"]), err, route=v["mode"])
        if line in (3310, 3317, 3332, 3336, 3391, 3394, 3424, 3428, 3431):
            mode = v["mode"] if line in (3332, 3336, 3424, 3428, 3431) else None
            return self.printed(v["variant"], mode, v.get("base"), puts=line >= 3391)
        if line in (3437, 3441, 3446):
            return result(125, err=v["diagnostic"], route={3437: "null", 3441: "pty", 3446: "socket"}[line],
                          effects=dict(bytes_written=0))
        if line == 3458:
            return result(42, err=self.streams.block_records(cases, "missing"), route="stdin-stdout-closed")
        if line == 3467:
            mode = v["name"]
            out = self.block[:5119] if mode == "prefix" else b""
            if mode != "broken":
                check(self.streams.summarize(out) == (cases["prefix-16"]["output"] if mode == "prefix" else ""), mode)
            return result(42, out, self.streams.block_records(cases, mode), route="fifo" if v["named"] else "pipe",
                          effects=dict(reader_closed=mode == "broken", room=v["room"]))
        if line == 3478:
            return result(125, err=b"forge: unsupported legacy MSVCRT stream operation\n",
                          route="file", effects={"one-byte-output": "41", "rlimit_fsize": 1})
        if line == 3486:
            return result(42, err=b"\r\r\nZ#", route="file",
                          effects={"one-byte-output": "2341", "rlimit_fsize": 2})
        raise ValueError(line)

    def message(self, filename, mode):
        case = filename[9:-4].removeprefix("exit-")
        row = self.fatal_rows[case][mode]
        if mode in ("broken-pipe", "invalid"):
            return result(row["exit_code"], route=mode)
        number = 31 if case == "marker-fatal" else None if case in ("unused", "marker-control") else int(case)
        return result(row["exit_code"], bytes.fromhex(row["stdout_hex"]),
                      self.fatal.forge_stderr(row, number), route=mode)

    def termination(self, name, mode):
        row = self.startup["observations"][name[:-4] + "-" + mode]
        if mode == "clear":
            return result(row["exit_code"])
        return result(row["exit_code"] & 255, bytes.fromhex(row["stdout_hex"]), bytes.fromhex(row["stderr_hex"]))

    def records(self, records):
        tags = {value: key for key, value in self.entry.TAGS.items()}
        data = b"".join(self.entry.RECORD.pack((i << 16) | tags[tag], 1, value) for i, (tag, value) in enumerate(records))
        rows, problems = self.entry.decode_records(data)
        check(not problems and [(row["tag"], row["value"]) for row in rows] == records, records)
        return data

    def query_bytes(self, name, markers, base):
        # Rebase exactly the image fields normalized by the owner. The synthetic
        # extent excludes stack and independently allocated addresses.
        raw = bytes.fromhex(self.queries["cases"][name]["stdout"])
        owner = self.query
        expected = owner.contract(owner.decode(raw, markers), 0x10000000)
        rebuilt = bytearray()
        for row, physical in zip(expected, owner.RECORD.iter_unpack(raw), strict=True):
            marker, error, count, _, query, length, data, output = physical
            if "rva" in row["query"]:
                query = base + row["query"]["rva"]
            if "rva" in row["output"]:
                output = base + row["output"]["rva"]
            window = bytearray.fromhex(row["bytes"])
            for field in row["image_fields"]:
                rva, = struct.unpack_from("<Q", window, field+8)
                struct.pack_into("<Q", window, field+8, base + rva)
            rebuilt.extend(owner.RECORD.pack(marker, error, count, base, query, length, window, output))
        check(owner.contract(owner.decode(rebuilt, markers), 0x10000000) == expected, name)
        return bytes(rebuilt)
