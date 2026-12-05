"""Inputs shared by the native integration drivers within one invocation."""

import json
from pathlib import Path
import subprocess


class FixtureMetadata:
    """Read root PE header and export information used to prepare test inputs."""

    def __init__(self, root, forge):
        self.root = Path(root)
        self.forge = forge
        self.entries = {}

    def read(self, path):
        path = Path(path)
        data = path.read_bytes()
        shared = path.parent == self.root
        previous = self.entries.get(path) if shared else None
        if previous is None or previous[0] != data:
            output = subprocess.check_output([self.forge, "inspect", path, "--format", "json"], timeout=30)
            module = json.loads(output)["modules"][0]
            # Dependency reports and diagnostics belong to the invocation that observed them.
            fields = ("image_base_va", "entry_point_rva", "sections", "exports")
            previous = data, json.dumps({key: module[key] for key in fields if key in module})
            if shared:
                self.entries[path] = previous
        # Callers can edit their own metadata or construct a mutable copy of the PE.
        return data, json.loads(previous[1])


def verified_variants(opt, source):
    optimized = source.with_suffix(".o2.ll")
    subprocess.run([opt, "-S", "-passes=verify,default<O2>,verify", source, "-o", optimized],
                   check=True, timeout=30)
    return source, optimized
