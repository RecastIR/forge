"""Exclude private CTest roots and unsettled configurations from ordinary callers."""
from pathlib import Path
import os
import stat
import sys


MARKERS = (".forge-ctest-managed", ".ctest-unsettled", "guest-process.active")


def reject_unowned(path):
    """Check both the requested location and its physical target before use.

    Missing components are allowed for newly created outputs. Any marker, even a
    dangling symlink, reserves its entire subtree. This grants no live ownership.
    """
    try:
        requested = Path(path).absolute()
        physical = requested.resolve()
        for directory in dict.fromkeys((requested, *requested.parents, physical, *physical.parents)):
            for name in MARKERS:
                marker = directory / name
                try:
                    marker.lstat()
                except FileNotFoundError:
                    continue
                except NotADirectoryError:
                    # A selected product or output file has no children.
                    if directory in (requested, physical):
                        break
                    raise
                raise ValueError(f"Managed or unsettled build ({marker}). Preserve it and use a fresh BUILD_ROOT.")
    except (OSError, RuntimeError) as error:
        raise ValueError(f"Cannot establish build ownership for {path}: {error}") from error


def reject_nested(path):
    """Check a tree before a recursive reset, clean, rename or publication."""
    def failed(error):
        raise ValueError(f"Cannot establish subtree ownership: {error}") from error

    path = Path(path)
    if path.is_symlink():
        raise ValueError(f"Refusing symbolic link in owned output: {path}")
    if not os.path.lexists(path):
        return
    for directory, folders, files in os.walk(path, onerror=failed, followlinks=False):
        for name in MARKERS:
            if name in folders or name in files:
                raise ValueError(f"Managed or unsettled build ({Path(directory) / name}). Preserve it.")


def reject_publication(path):
    """Check the writer's destination, including existing file aliases."""
    reject_unowned(path)
    # A hard link has no target ancestry to check. An in-place write would
    # also change every other name for that file.
    try:
        info = Path(path).stat()
    except FileNotFoundError:
        return
    except OSError as error:
        raise ValueError(f"Cannot establish publication ownership for {path}: {error}") from error
    if stat.S_ISREG(info.st_mode) and info.st_nlink != 1:
        raise ValueError(f"Refusing multiply linked publication file: {path}")


if __name__ == "__main__":
    try:
        arguments = sys.argv[1:]
        check = reject_unowned
        if arguments[:1] == ["--publication"]:
            check = reject_publication
            arguments = arguments[1:]
        for argument in arguments:
            if argument:
                check(argument)
    except ValueError as error:
        sys.exit(f"Forge: {error}")
