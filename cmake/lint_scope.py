"""Select the translation units and diagnostic phases required by Forge."""

import hashlib
import json
from pathlib import Path
import re

from style import NATIVE_ROOTS, git, native, sources


MANIFEST = Path("cmake/analysis-owners.json")
NATIVE_CLASSIFICATIONS = {"platform-sensitive", "Darwin-specific", "unqualified"}
DEFINITION_PATHS = (".clang-tidy", "CMakePresets.json", "Makefile", "conanfile.py", "conan.lock", "requirements-build.txt",
                    ".github/workflows/ci.yml", ".github/actions/llvm/action.yml",
                    ".github/actions/native-setup/action.yml", "cmake/lint.py", "cmake/lint_scope.py",
                    "cmake/style.py", "cmake/workflow.py")


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate key: {key}")
        result[key] = value
    return result


def first_party_units():
    return {path for path in sources() if native(path) and path.suffix in {".c", ".cpp"}}


def ownership(units):
    owners = json.loads(MANIFEST.read_text(), object_pairs_hook=unique_keys)
    if not isinstance(owners, dict):
        raise ValueError(f"{MANIFEST}: expected translation-unit classifications")
    entries = {Path(path): value for path, value in owners.items()}
    if len(entries) != len(owners):
        raise ValueError(f"{MANIFEST}: non-canonical or duplicate translation units")
    missing = sorted(str(path) for path in units - entries.keys())
    extra = sorted(str(path) for path in entries.keys() - units)
    if missing or extra:
        raise ValueError(f"{MANIFEST}: missing analysis ownership {missing}, unexpected entries {extra}")
    for path, value in entries.items():
        portable = (isinstance(value, dict) and value.keys() == {"classification", "headers", "sha256"}
                    and value["classification"] == "portable" and isinstance(value["headers"], list)
                    and all(isinstance(name, str) and not Path(name).is_absolute() and ".." not in Path(name).parts
                            and Path(name).as_posix() == name for name in value["headers"])
                    and len(set(value["headers"])) == len(value["headers"])
                    and isinstance(value["sha256"], str) and re.fullmatch("[0-9a-f]{64}", value["sha256"]))
        if (not portable and not (isinstance(value, str) and value in NATIVE_CLASSIFICATIONS)
                or path.as_posix() not in owners):
            raise ValueError(f"{MANIFEST}: invalid analysis classification for {path}")
    return entries


def input_fingerprint(unit, headers, definition_paths):
    digest = hashlib.sha256()
    for path in sorted({unit, *map(Path, headers), *definition_paths}):
        if path.absolute() != path.resolve():
            raise FileNotFoundError(f"Analysis input is no longer a regular checkout path: {path}")
        digest.update(path.as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def analysis_definitions():
    names = git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    return {Path(name) for name in names.decode(errors="surrogateescape").split("\0")
            if name in DEFINITION_PATHS or name.endswith("/CMakeLists.txt") or name == "CMakeLists.txt"
            or name.startswith("conan/profiles/") or (name.startswith("cmake/") and name.endswith(".cmake"))}


def qualified_portable(owners):
    definitions = analysis_definitions()
    portable = set()
    for path, entry in owners.items():
        if not isinstance(entry, dict):
            continue
        try:
            if input_fingerprint(path, entry["headers"], definitions) == entry["sha256"]:
                portable.add(path)
        except FileNotFoundError:
            # A removed dependency invalidates the qualification.
            continue
    return portable


def needs_full_macos(base):
    # Include deletions and both sides of a rename, including untracked build inputs.
    names = git("diff", "--name-only", "-z", "--no-renames", base, "--")
    names += git("ls-files", "-z", "--others", "--exclude-standard")
    roots = tuple(root + "/" for root in NATIVE_ROOTS)
    for raw in names.decode(errors="surrogateescape").split("\0"):
        name = Path(raw).name
        if (raw.startswith(roots) and raw.endswith((".h", ".h.in", ".def"))
                or raw.startswith(("cmake/", "conan/"))
                or raw in DEFINITION_PATHS
                or name in {"CMakeLists.txt", "CMakePresets.json", "conanfile.py",
                            "conan.lock", "requirements-build.txt", ".clang-tidy"}):
            return True
    return False


def owned_units(units, system, base, changes):
    owners = ownership(units)
    portable = qualified_portable(owners)
    if system == "Linux":
        return portable
    if system == "Darwin":
        if not portable or needs_full_macos(base):
            return units
        return (units - portable) | (portable & changes.keys())
    raise ValueError(f"Unknown quality analysis platform: {system}")


def phases(units, changes):
    inputs = {path for path in changes if native(path)}
    # Header diagnostics are produced by the translation units that include them.
    changed = units if any(path.suffix == ".h" for path in inputs) else units & inputs
    return {"whole": sorted(units), "changed": sorted(changed)}


if __name__ == "__main__":
    # Used by the Linux job to provision the database only when it owns analysis.
    print(len(owned_units(first_party_units(), "Linux", None, None)))
