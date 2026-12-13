"""Shared case layouts for the legacy comparison probe and its evidence reader."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    name: str
    left: bytes
    right: bytes
    first: int = 2
    second: int = 2
    alias: bool = False
    readonly: bool = False

    # Each window occupies the final 16 bytes of a readable page. Offset 16
    # selects the next (inaccessible) page. Offset 255 selects a null pointer.
    def __post_init__(self):
        if (len(self.left) != 16 or len(self.right) != 16 or
                any(i > 16 and i != 255 for i in (self.first, self.second)) or
                self.alias and self.left != self.right):
            raise ValueError(self.name)


def window(value, offset=2):
    return b"\xa5" * offset + value + b"\x5a" * (16 - offset - len(value))


def pair(name, left, right, **options):
    return Case(name, window(left + b"\0"), window(right + b"\0"), **options)


def valid():
    yield pair("empty", b"", b"")
    yield pair("identical", b"qrencode", b"qrencode")
    yield pair("mixed", b"QuArTiLe", b"qUaRtIlE")
    yield pair("forward", b"A", b"z")
    yield pair("reverse", b"z", b"A")
    yield pair("prefix", b"qr", b"QR9")
    yield pair("extension", b"QR9", b"qr")
    yield pair("digits", b"19", b"10")
    yield pair("embedded", b"Ab\0X", b"aB\0Y")
    yield pair("readonly", b"ABC", b"abD", readonly=True)
    yield pair("same-address", b"Case", b"Case", alias=True)
    shared = window(b"aAaA\0")
    yield Case("overlap", shared, shared, second=3, alias=True)
    yield Case("last-nul", window(b"A\0", 14), window(b"a\0", 14), 14, 14, readonly=True)
    yield Case("empty-at-end", window(b"\0", 15), window(b"\0"), 15)
    yield Case("prefix-at-end", window(b"qR\0"), window(b"Q\0", 14), second=14)
    for byte in range(91, 97):
        yield pair(f"punctuation-{byte}", bytes([byte]), b"A")
    for byte in range(256):
        for other in dict.fromkeys((0, 65, 97, 127, 128, 255, byte, byte ^ 32)):
            yield pair(f"byte-{byte}-{other}", bytes([byte]), bytes([other]))

    yield pair("repeat-forward", b"A", b"z")


def invalid():
    good = window(b"Ab\0")
    for offset, name in ((255, "null"), (16, "inaccessible")):
        yield Case(name + "-left", good, good, first=offset)
        yield Case(name + "-right", good, good, second=offset)
    yield Case("null-both", good, good, 255, 255)
    yield Case("unterminated-left", window(b"A", 15), good, 15)
    yield Case("unterminated-right", good, window(b"A", 15), second=15)
    yield Case("mismatch-before-guard", window(b"Z", 15), good, 15)


VALID = tuple(valid())
INVALID = tuple(invalid())
GROUPS = ("startup", "explicit-c", "english-1252", *(case.name for case in INVALID),
          "handler-valid", "handler-null")
HANDLER = GROUPS.index("handler-valid")


def indices(group):
    if group in (0, 1, 2, HANDLER):
        return range(len(VALID))
    first = len(VALID) + (0 if group == HANDLER + 1 else group - 3)
    return range(first, first + 1)


def header():
    def row(case):
        controls = (case.first, case.second, int(case.alias), int(case.readonly))
        windows = ["{" + ",".join(map(str, data)) + "}" for data in (case.left, case.right)]
        return "{" + ",".join([*windows, *map(str, controls)]) + "}"

    spans = [indices(i) for i in range(len(GROUPS))]
    return (f"enum {{ HANDLER = {HANDLER}, GROUPS = {len(GROUPS)} }};\n"
            "static const unsigned spans[][2] = {" +
            ",".join(f"{{{span.start},{span.stop}}}" for span in spans) + "};\n"
            "static const struct Case corpus[] = {\n" +
            ",\n".join(row(case) for case in (*VALID, *INVALID)) + "\n};\n")
