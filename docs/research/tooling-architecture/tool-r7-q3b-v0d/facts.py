"""Shared wire format and immutable V.0 inputs. No timing or admission decision."""
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
V0 = HERE.parent / "tool-r7-q3b-v0"
V0A = HERE.parent / "tool-r7-q3b-v0a"
sys.path.insert(0, str(V0))
from bindings import digest, require, sha, unique

NS = 1_000_000_000


def pinned(path, expected):
    raw = path.read_bytes()
    require(sha(raw) == expected, "binding " + path.name)
    return json.loads(raw, object_pairs_hook=unique)


POLICY = pinned(HERE / "policy.json", "4a6f42d132334f2eb2ce937ed6d80a26c4fe83dbb13776e69b3e027f440babdb")
TEST = POLICY["synthetic_only"]
ALLOCATION = pinned(V0 / "allocation.json", POLICY["allocation_sha256"])
ROWS = pinned(V0 / "preparation.json", POLICY["descriptors_sha256"])
SCHEDULE = pinned(V0A / "evidence/bundle/schedule.json", POLICY["schedule_sha256"])
ORACLE = pinned(V0 / "oracle.json", "71603147e23eb3e3b139e8dd50f329b799d304eb3b9501c4fafeab9147f94338")
GO = ALLOCATION["distribution"]["go1.27.4"]["darwin/arm64"]
SUBJECT = {k: POLICY[k] for k in ("subject", "tree", "tools")}


def natural(n):
    return type(n) is int and n >= 0


def identity(item):
    return (isinstance(item, dict) and natural(item.get("device"))
            and natural(item.get("inode")) and item["inode"] > 0)


def check_inputs(external, producer):
    """Bind the output to an independently reopened artifact in this attempt."""
    require(isinstance(external, dict) and isinstance(producer, dict), "record shape")
    require(external.get("kind") in ("synthetic", "external"), "record kind")
    require(producer.get("source") == SUBJECT, "subject")
    require(producer.get("go") == GO, "official distribution")
    checkout = producer.get("checkout")
    require(identity(checkout) and digest(checkout) == digest(external.get("checkout"))
            and checkout.get("clean") is True and checkout.get("detached") is True
            and checkout.get("linked") is True and checkout.get("overlays") is False, "checkout")
    cache = producer.get("cache")
    require(identity(cache) and digest(cache) == digest(external.get("cache"))
            and cache.get("state") in ("cold", "warm"), "cache state")
    require(producer.get("command") == ROWS[0], "bootstrap command")
    require(type(producer.get("exit")) is int and producer["exit"] == 0, "bootstrap exit")
    artifact = producer.get("artifact")
    require(identity(artifact) and artifact.get("path") == ROWS[0]["argv"][-2]
            and artifact.get("fresh") is True and natural(artifact.get("bytes"))
            and artifact["bytes"] > 0 and isinstance(artifact.get("sha256"), str)
            and re.fullmatch("[0-9a-f]{64}", artifact["sha256"])
            and digest(artifact) == digest(external.get("artifact")), "bootstrap artifact")


def readings(external, producer, *, observation=False):
    start = external.get("start")
    first = external.get("first_work")
    handoff = external.get("handoff")
    decision = external.get("decision")
    origin = producer.get("origin")
    require(isinstance(start, dict), "missing external start")
    require(isinstance(first, dict), "missing first work")
    require(isinstance(handoff, dict), "missing handoff")
    require(isinstance(origin, dict), "missing producer start")
    points = [start, first, handoff, origin]
    if not observation:
        require(isinstance(decision, dict), "missing decision")
        points.append(decision)
    for stamp in points:
        clock = stamp.get("clock")
        attempt = stamp.get("attempt")
        require(isinstance(clock, str) and clock.startswith("monotonic/")
                and clock.removeprefix("monotonic/").strip(), "missing clock")
        require(clock == start["clock"], "mixed clock")
        require(isinstance(attempt, str) and attempt.strip() and attempt == start.get("attempt"),
                "mixed attempt")
        require(natural(stamp.get("ns")), "invalid timestamp")
        require(natural(stamp.get("error_ns")), "timing uncertainty")
    require(first["ns"] - first["error_ns"] >= start["ns"] + start["error_ns"], "work before origin")
    require(first["ns"] <= handoff["ns"] and (observation or handoff["ns"] <= decision["ns"]),
            "clock order")
    return start, handoff, decision
