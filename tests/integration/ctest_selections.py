"""Load the shared CTest oracle selections once per stable checkout process."""

import json
from pathlib import Path


_SOURCE = Path(__file__).resolve().parents[2] / "tools/ctest-junit/selections.json"
_FIELDS = ("native", "release", "behavior", "lift_groups")


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate selection field {key!r}")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError(f"invalid JSON constant {value!r}")


def _decode(raw):
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys, parse_constant=_reject_constant)
    if type(data) is not dict or data.keys() != set(_FIELDS):
        raise ValueError("expected exactly native, release, behavior and lift_groups")
    for field in _FIELDS:
        names = data[field]
        if type(names) is not list or not names:
            raise ValueError(f"{field}: expected a nonempty array")
        for name in names:
            if type(name) is not str or not name:
                raise ValueError(f"{field}: expected a nonempty name")
            name.encode("utf-8")  # Reject escaped unpaired surrogates accepted by json.loads.
        if len(set(names)) != len(names):
            raise ValueError(f"{field}: duplicate name")

    native, release, behavior, groups = (tuple(data[field]) for field in _FIELDS)
    if not set(release) < set(native) or set(release).intersection(groups):
        raise ValueError("Release must be a proper native subset without lift groups")
    if behavior != ("codegen", "native", "differential") or not set(behavior).issubset(native):
        raise ValueError("invalid deterministic behavior selection")
    if groups != ("lift_general", "lift_cyclic_state", "lift_writable_code") or not any(
            native[i:i + len(groups)] == groups for i in range(len(native))):
        raise ValueError("invalid ordered lift-group selection")
    return native, release, behavior, groups


try:
    NATIVE, RELEASE, BEHAVIOR, LIFT_GROUPS = _decode(_SOURCE.read_bytes())
except (OSError, ValueError) as error:
    raise ValueError(f"invalid CTest selections at {_SOURCE}: {error}") from error
