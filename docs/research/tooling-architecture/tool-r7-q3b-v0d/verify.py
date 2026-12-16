"""Serial network-denied reproduction. Borrow V.0c's Python-only runner."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tool-r7-q3b-v0c"))
from verify import limits, measure


def main():
    limits.demand(len(sys.argv) == 1, "no arguments expected")
    first = measure(HERE / "exercise.py")
    repeat = measure(HERE / "exercise.py")
    for name in ("verdict.json", "external.json", "producer.json",
                 "intact.json", "shifted.json", "commands.log"):
        data = (first / name).read_bytes()
        limits.demand(data == (repeat / name).read_bytes(), "repeat drift " + name)
        if (HERE / "SHA256SUMS").exists():
            limits.demand(data == (HERE / "evidence" / name).read_bytes(), "published drift " + name)
        print(name, limits.digest(first / name))


if __name__ == "__main__":
    main()
