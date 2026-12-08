"""Negative controls for supplemental lifetime evidence; no native qualification."""
import copy
import hashlib
import json
import unittest

import replay


def fixture():
    profile = {"pid": 42, "success": True, "stages": [
        {"stage": "ir_verification", "end_unix_ns": 10},
        {"stage": "ir_serialization", "start_unix_ns": 20, "end_unix_ns": 30},
        {"stage": "optimization", "start_unix_ns": 50},
        {"stage": "code_generation", "start_unix_ns": 60}]}
    lifetime = {"schema": "forge.compilation-lifetimes.v1", "pid": 42, "success": True,
                "releases": [{"owner": owner, "released_unix_ns": timestamp,
                              "parent_rss_bytes": 4096, "parent_lifetime_peak_rss_bytes": 8192}
                             for owner, timestamp in (("analyzed_image", 15), ("llvm_module", 35),
                                                       ("llvm_context", 40))]}
    return lifetime, profile, {"role": "candidate", "optimization": "O2"}


class LifetimeEvidence(unittest.TestCase):
    def test_selection_cannot_be_reassigned(self):
        selection = replay.expected_cells(1)["baseline-large-body-1000-O0-r1"]
        replay.validate_selection(dict(selection), selection)
        for field, value in (("role", "candidate"), ("optimization", "O2"),
                             ("workload", "dense-1000"), ("family", "wide"),
                             ("target", 3000), ("repetition", 2), ("repetition", True)):
            row = dict(selection)
            row[field] = value
            with self.assertRaises(ValueError):
                replay.validate_selection(row, selection)

    def test_command_cannot_be_reattributed(self):
        row = replay.expected_cells(1)["baseline-large-body-1000-O0-r1"]
        row["receipt"] = {"argv": ["/baseline/driver", "/capture/inputs/large-body-1000/input.exe",
            "/capture/runs/baseline-large-body-1000-O0-r1/work/program", "/llvm/opt", "/llvm/llc",
            "/archives/startup.a", "/archives/runtime.a", "O0", "object"]}
        manifest = {"capture_root": "/capture", "llvm_bin": "/llvm",
            "tools": [{"path": "/llvm/opt"}, {"path": "/llvm/llc"}],
            "sources": {"baseline": {"driver": "/baseline/driver"},
                        "candidate": {"driver": "/candidate/driver"}},
            "archive_paths": {"startup": "/archives/startup.a", "runtime": "/archives/runtime.a"},
            "unused_object_mode_archives": {"/archives/startup.a": "hash", "/archives/runtime.a": "hash"}}
        replay.validate_command(row, manifest)
        for index, value in ((0, "/candidate/driver"), (1, "/other/input.exe"),
                             (2, "/other/program"), (3, "/llvm/other-opt"),
                             (5, "/archives/other.a"), (7, "O2"), (8, "native")):
            changed = copy.deepcopy(row)
            changed["receipt"]["argv"][index] = value
            with self.assertRaises(ValueError):
                replay.validate_command(changed, manifest)

    def test_build_and_source_binding(self):
        config = {"CMAKE_C_COMPILER": "/llvm/clang", "CMAKE_CXX_COMPILER": "/llvm/clang++",
                  "CMAKE_CXX_FLAGS": "", "CMAKE_CXX_FLAGS_RELEASE": "-O3 -DNDEBUG",
                  "FORGE_ENABLE_SANITIZERS": "OFF", "LLVM_DIR": "/llvm/lib/cmake/llvm",
                  "CMAKE_COMMAND": "/cmake", "CMAKE_BUILD_TYPE": "Release"}
        cache = "".join(key + ":STRING=" + value + "\n" for key, value in config.items())
        cache += "CMAKE_HOME_DIRECTORY:INTERNAL=/source\n"
        source = {"root": "/source", "driver": "/build/tests/compilation_scalability_driver",
                  "compiler_configuration": config, "cmake_cache": cache,
                  "cmake_cache_sha256": hashlib.sha256(cache.encode()).hexdigest(),
                  "clean_build": {"returncode": 0, "argv": ["/cmake", "--build", "/build", "--target",
                      "compilation_scalability_driver", "forge_startup", "--clean-first", "--parallel", "2"]}}
        replay.validate_build(source)
        mutations = (
            lambda changed: changed.update(driver="/build/tests/stale_copy"),
            lambda changed: changed.update(root="/wrong-source"),
            lambda changed: changed.update(cmake_cache=cache + "changed\n"),
            lambda changed: changed["compiler_configuration"].update(CMAKE_CXX_FLAGS_RELEASE="-O0"),
            lambda changed: changed["clean_build"].update(returncode=1),
            lambda changed: changed["clean_build"]["argv"].__setitem__(2, "/stale-build"),
        )
        for mutate in mutations:
            changed = copy.deepcopy(source)
            mutate(changed)
            with self.assertRaises(ValueError):
                replay.validate_build(changed)

    def test_missing_measurement_remains_unavailable(self):
        value = replay.statistics_of([None, None])
        self.assertIsNone(value["median"])
        self.assertEqual(value["available"], 0)
        self.assertEqual(replay.statistics_of([None, 5])["median"], 5)

    def test_complete_ordered_release(self):
        lifetime, profile, row = fixture()
        self.assertEqual(len(replay.validate_releases([lifetime], profile, row)), 3)

    def test_missing_duplicate_or_extra_release_rejected(self):
        for mutate in (lambda value: value["releases"].pop(),
                       lambda value: value["releases"].append(value["releases"][-1]),
                       lambda value: value["releases"].reverse()):
            lifetime, profile, row = fixture()
            mutate(lifetime)
            with self.assertRaises(ValueError):
                replay.validate_releases([lifetime], profile, row)

    def test_unknown_ownership_or_rss_rejected(self):
        for field, value in (("owner", "all_frontend"), ("parent_rss_bytes", -1),
                             ("parent_lifetime_peak_rss_bytes", "8192")):
            lifetime, profile, row = fixture()
            lifetime["releases"][0][field] = value
            with self.assertRaises(ValueError):
                replay.validate_releases([lifetime], profile, row)

    def test_serialization_and_backend_boundaries(self):
        for index, timestamp in ((0, 25), (1, 25), (2, 34), (2, 51)):
            lifetime, profile, row = fixture()
            lifetime["releases"][index]["released_unix_ns"] = timestamp
            with self.assertRaises(ValueError):
                replay.validate_releases([lifetime], profile, row)

    def test_o0_does_not_invent_optimizer_boundary(self):
        lifetime, profile, row = fixture()
        row["optimization"] = "O0"
        profile["stages"] = [value for value in profile["stages"] if value["stage"] != "optimization"]
        self.assertEqual(len(replay.validate_releases([lifetime], profile, row)), 3)
        lifetime["releases"][-1]["released_unix_ns"] = 61
        with self.assertRaises(ValueError):
            replay.validate_releases([lifetime], profile, row)

    def test_reassigned_process_or_outcome_rejected(self):
        for field, value in (("pid", 43), ("success", False)):
            lifetime, profile, row = fixture()
            lifetime[field] = value
            with self.assertRaises(ValueError):
                replay.validate_releases([lifetime], profile, row)

    def test_baseline_cannot_claim_new_events(self):
        lifetime, profile, row = fixture()
        row["role"] = "baseline"
        self.assertEqual(replay.validate_releases([], profile, row), [])
        with self.assertRaises(ValueError):
            replay.validate_releases([lifetime], profile, row)

    def test_record_inventory_is_explicit(self):
        lifetime, _, _ = fixture()
        self.assertEqual(replay.records(json.dumps(lifetime)), [lifetime])
        unknown = copy.deepcopy(lifetime)
        unknown["schema"] = "forge.compilation-lifetimes.v2"
        for text in (json.dumps(unknown), '{"schema":"forge.compilation-profile.v1",',
                     '{"schema":"forge.compilation-lifetimes.v1","pid":42,"pid":43}'):
            with self.assertRaises(ValueError):
                replay.records(text)


if __name__ == "__main__":
    unittest.main()
