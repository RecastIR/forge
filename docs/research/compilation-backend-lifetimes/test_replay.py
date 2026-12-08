"""Lightweight negative controls for the retained paired-capture contract.

Fixtures are retained bytes. No historical checkout, compiler executable,
external backend, native runner or new resource measurement is needed.
"""
import copy
import hashlib
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch

import capture_contract as capture
import replay


def changed_cache(source, old, new):
    assert old in source["cmake_cache"]
    source["cmake_cache"] = source["cmake_cache"].replace(old, new)
    source["cmake_cache_sha256"] = capture.sha256(source["cmake_cache"].encode())


class PairedEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        archive = Path(__file__).parent / "linux-object-22702b8.tar.xz"
        with tarfile.open(archive) as source:
            def raw(name):
                return source.extractfile("linux-object-22702b8/" + name).read()
            cls.manifest = json.loads(raw("manifest.json"))
            cls.plan = json.loads(raw("plan.json"))["cells"]
            cls.results = json.loads(raw("results.json"))
            cls.streams = {row["role"]: raw("runs/" + row["id"] + "/stderr.txt").decode()
                           for row in cls.results[:2]}
            cls.object_bytes = raw(cls.results[0]["retained_output"])

    def test_inventory_comes_from_pinned_git_scopes(self):
        history = Mock()
        with patch.object(capture, "git", return_value=b"compiler/a.cpp\0cli/b.h\0") as git:
            self.assertEqual(capture.source_inventory(history, capture.REVISIONS["baseline"]),
                             {"compiler/a.cpp", "cli/b.h"})
            git.assert_called_once_with(history, "ls-tree", "-r", "-z", "--name-only",
                                        capture.REVISIONS["baseline"], "--", *capture.SOURCE_SCOPE)

    def test_missing_and_unexpected_sources_rejected(self):
        expected = {"compiler/a.cpp", "cli/b.h", "tests/CMakeLists.txt"}
        actual = {name: "a" * 64 for name in expected}
        capture.validate_inventory(actual, expected, "source")
        for name in expected:
            missing = dict(actual)
            del missing[name]
            with self.assertRaisesRegex(ValueError, "inventory differs"):
                capture.validate_inventory(missing, expected, "source")
        substituted = dict(actual)
        del substituted["compiler/a.cpp"]
        substituted["runtime/src/startup.cpp"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            capture.validate_inventory(substituted, expected, "source")

    def test_source_paths_reject_aliases_before_git(self):
        for path in ("/compiler/a.cpp", "../compiler/a.cpp", "compiler/../a.cpp", "compiler//a.cpp",
                     "compiler/./a.cpp", "compiler\\a.cpp", "compiler/a.cpp/", "", "compiler/\0a.cpp"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                capture.validate_inventory({path: "a" * 64}, {"compiler/a.cpp"}, "source")

    def test_absolute_paths_reject_unresolved_aliases(self):
        self.assertEqual(str(capture.absolute_path("/source/build", "source")), "/source/build")
        for path in ("//source/build", "///source/build", "/source//build", "/source/./build",
                     "/source/../build", "/source/build/", "source/build"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                capture.absolute_path(path, "source")

    def test_validator_identity_tracks_committed_dependency_bytes_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            committed = {}
            for name in replay.VALIDATOR_DEPENDENCIES:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                committed[name] = ("validator " + name).encode()
                path.write_bytes(committed[name])
            history = Mock()
            history.commit.return_value = "a" * 40
            history.object_id.side_effect = lambda revision, name: "blob" if name in committed else None
            history.read.side_effect = lambda revision, name: committed[name]
            with patch.object(replay, "ROOT", root), patch.object(capture, "History", return_value=history):
                result = replay.validation_identity()
                self.assertEqual(result["revision"], "a" * 40)
                self.assertEqual(set(result["dependency_sha256"]), set(replay.VALIDATOR_DEPENDENCIES))
                self.assertTrue(result["dependencies_match_revision"])
                (root / "new-derived-report.json").write_text("{}")
                self.assertEqual(replay.validation_identity(), result)

                changed = "tests/benchmarks/compilation/contracts.py"
                (root / changed).write_text("uncommitted validator changes")
                result = replay.validation_identity()
                self.assertFalse(result["dependencies_match_revision"])
                self.assertEqual(result["uncommitted_dependencies"], [changed])
                self.assertEqual(result["committed_dependency_sha256"][changed], capture.sha256(committed[changed]))

                (root / changed).write_bytes(committed[changed])
                extra = "docs/research/compilation-backend-lifetimes/verify_ir.py"
                (root / extra).write_text("uncommitted supplemental validator")
                result = replay.validation_identity(extra_dependencies=(extra,))
                self.assertIn(extra, result["dependency_sha256"])
                self.assertIsNone(result["committed_dependency_sha256"][extra])
                self.assertEqual(result["uncommitted_dependencies"], [extra])
                self.assertFalse(result["dependencies_match_revision"])

    def test_source_hash_is_checked_against_recorded_revision(self):
        revision, name = capture.REVISIONS["candidate"], "compiler/a.cpp"
        history = Mock()
        history.read.return_value = b"committed source"
        identity = {name: capture.sha256(b"committed source")}
        capture.verify_inventory(identity, {name}, history, revision, "source")
        history.read.assert_called_once_with(revision, name)
        identity[name] = capture.sha256(b"other valid bytes")
        with self.assertRaisesRegex(ValueError, "recorded revision"):
            capture.verify_inventory(identity, {name}, history, revision, "source")

    def test_required_producer_cannot_be_omitted_or_substituted(self):
        for name in capture.PRODUCERS:
            manifest = copy.deepcopy(self.manifest)
            del manifest["producer_sha256"][name]
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "inventory differs"):
                capture.verify_sources(manifest, Mock())
        actual = dict(capture.PRODUCERS)
        actual["tests/benchmarks/compilation/verify.py"] = actual.pop(capture.DIRECTORY + "/capture.py")
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            capture.validate_inventory(actual, capture.PRODUCERS, "producer")

    def test_revision_and_role_bindings_rejected_before_source_reads(self):
        for role in ("baseline", "candidate"):
            manifest = copy.deepcopy(self.manifest)
            manifest["sources"][role]["revision"] = capture.REVISIONS["candidate" if role == "baseline" else "baseline"]
            history = Mock()
            with self.assertRaisesRegex(ValueError, "wrong comparison role"):
                capture.verify_sources(manifest, history)
            history.read.assert_not_called()

    def test_complete_source_checks_reject_valid_but_inapplicable_declarations(self):
        manifest = copy.deepcopy(self.manifest)
        producer_name = capture.DIRECTORY + "/capture.py"
        producer = {producer_name: capture.sha256(b"pinned producer")}
        manifest["producer_sha256"] = producer
        committed = {}
        expected = {"compiler/a.cpp", "compiler/src/diagnostics.def"}
        for role, source in manifest["sources"].items():
            files = {"compiler/a.cpp": (role + " source").encode(),
                     "compiler/src/diagnostics.def": source["diagnostic_contract"].encode()}
            source["source_sha256"] = {name: capture.sha256(raw) for name, raw in files.items()}
            committed[source["revision"]] = files
        committed[capture.REVISIONS["candidate"]][producer_name] = b"pinned producer"
        history = Mock()
        history.read.side_effect = lambda revision, name: committed[revision][name]
        with patch.object(capture, "PRODUCERS", producer), patch.object(capture, "source_inventory", return_value=expected):
            capture.verify_sources(manifest, history)
            mutations = (
                lambda m: m["sources"]["baseline"]["source_sha256"].pop("compiler/a.cpp"),
                lambda m: m["sources"]["baseline"]["source_sha256"].update({"compiler/unexpected.cpp": "a" * 64}),
                lambda m: m["sources"]["candidate"].update(source_sha256=m["sources"]["baseline"]["source_sha256"]),
                lambda m: m.update(identity_rechecked_after_capture=False),
            )
            for mutate in mutations:
                changed = copy.deepcopy(manifest)
                mutate(changed)
                with self.assertRaises(ValueError):
                    capture.verify_sources(changed, history)

    def test_duplicate_json_inventory_fields_rejected_at_load(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.json"
            for contents in ('{"source_sha256":{"compiler/a.cpp":"a","compiler/a.cpp":"b"}}',
                             '{"producer_sha256":{},"producer_sha256":{}}'):
                path.write_text(contents)
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    replay.read(path)

    def test_complete_retained_build_records(self):
        for source in self.manifest["sources"].values():
            capture.validate_build(source)
        capture.validate_pair_builds(self.manifest["sources"],
            {role: capture.validate_build(source) for role, source in self.manifest["sources"].items()})

    def test_driver_identity_is_required_and_valid(self):
        for value in (None, "", "a" * 63, "g" * 64, 42):
            source = copy.deepcopy(self.manifest["sources"]["baseline"])
            if value is None:
                source.pop("driver_sha256")
            else:
                source["driver_sha256"] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "SHA-256"):
                capture.validate_build(source)

    def test_recomputed_cache_cannot_contradict_build(self):
        original = self.manifest["sources"]["baseline"]
        for old, new in (("CMAKE_BUILD_TYPE:STRING=Release", "CMAKE_BUILD_TYPE:STRING=Debug"),
                         ("FORGE_ENABLE_SANITIZERS:BOOL=OFF", "FORGE_ENABLE_SANITIZERS:BOOL=ON"),
                         ("CMAKE_HOME_DIRECTORY:INTERNAL=" + original["root"], "CMAKE_HOME_DIRECTORY:INTERNAL=/wrong"),
                         ("CMAKE_CACHEFILE_DIR:INTERNAL=", "CMAKE_CACHEFILE_DIR:INTERNAL=/wrong")):
            source = copy.deepcopy(original)
            changed_cache(source, old, new)
            with self.subTest(old=old), self.assertRaises(ValueError):
                capture.validate_build(source)

    def test_duplicate_cache_assignment_is_not_hidden_by_rehash(self):
        source = copy.deepcopy(self.manifest["sources"]["baseline"])
        source["cmake_cache"] += "\nCMAKE_BUILD_TYPE:STRING=Debug\n"
        source["cmake_cache_sha256"] = capture.sha256(source["cmake_cache"].encode())
        with self.assertRaisesRegex(ValueError, "duplicate CMake"):
            capture.validate_build(source)

    def test_stale_or_other_role_driver_cannot_select_build(self):
        for driver in ("/build/tests/stale_copy", self.manifest["sources"]["candidate"]["driver"]):
            source = copy.deepcopy(self.manifest["sources"]["baseline"])
            source["driver"] = driver
            source["clean_build"]["argv"][2] = str(Path(driver).parent.parent)
            with self.assertRaises(ValueError):
                capture.validate_build(source)

    def test_clean_status_and_successful_exact_build_are_required(self):
        mutations = (
            lambda s: s["git_status"].update(stdout=" M compiler/a.cpp\n"),
            lambda s: s["git_status"]["argv"].__setitem__(2, "/other/source"),
            lambda s: s["clean_build"].update(returncode=1),
            lambda s: s["clean_build"].update(returncode=False),
            lambda s: s["clean_build"]["argv"].remove("--clean-first"),
            lambda s: s["clean_build"]["argv"].__setitem__(4, "different_target"),
        )
        for mutate in mutations:
            source = copy.deepcopy(self.manifest["sources"]["baseline"])
            mutate(source)
            with self.assertRaises(ValueError):
                capture.validate_build(source)

    def test_role_configuration_mismatch_even_outside_original_subset(self):
        sources = copy.deepcopy(self.manifest["sources"])
        changed_cache(sources["candidate"], "CMAKE_C_FLAGS_RELEASE:STRING=-O3 -DNDEBUG",
                      "CMAKE_C_FLAGS_RELEASE:STRING=-O0")
        caches = {role: capture.validate_build(source) for role, source in sources.items()}
        with self.assertRaisesRegex(ValueError, "mixed compiler"):
            capture.validate_pair_builds(sources, caches)

    def test_cmake_declaration_and_version_are_bound(self):
        for mutate in (lambda s: s.update(cmake_sha256="bad"),
                       lambda s: s["cmake_version"]["argv"].__setitem__(0, "/other/cmake"),
                       lambda s: s["cmake_version"].update(stdout="cmake version 3.0.0\n"),
                       lambda s: s["cmake_version"].update(returncode=1)):
            source = copy.deepcopy(self.manifest["sources"]["baseline"])
            mutate(source)
            with self.assertRaises(ValueError):
                capture.validate_build(source)

    def test_complete_llvm_and_archive_inventory(self):
        capture.validate_tools(self.manifest)
        for name in capture.TOOLS:
            manifest = copy.deepcopy(self.manifest)
            manifest["tools"] = [tool for tool in manifest["tools"] if Path(tool["path"]).name != name]
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "LLVM tool identity"):
                capture.validate_tools(manifest)
        manifest = copy.deepcopy(self.manifest)
        manifest["unused_object_mode_archives"].pop(manifest["archive_paths"]["runtime"])
        with self.assertRaisesRegex(ValueError, "archive identity"):
            capture.validate_tools(manifest)
        manifest = copy.deepcopy(self.manifest)
        manifest["unused_object_mode_archives"][manifest["archive_paths"]["runtime"]] = "bad"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            capture.validate_tools(manifest)

    def test_duplicate_contradictory_and_malformed_tools(self):
        mutations = (
            lambda m: m["tools"].append(m["tools"][-1]),
            lambda m: m["tools"].__setitem__(-1, m["tools"][-2]),
            lambda m: m["tools"][-1].update(sha256="bad"),
            lambda m: m["tools"][-1].update(returncode=1),
            lambda m: m["tools"][-1]["argv"].__setitem__(0, "/other/llc"),
            lambda m: m["tools"][-1].update(stdout="LLVM version 22.0.0\n"),
            lambda m: m["tools"][-1].update(stdout="LLVM version 23.1.5\nLLVM version 22.0.0\n"),
        )
        for mutate in mutations:
            manifest = copy.deepcopy(self.manifest)
            mutate(manifest)
            with self.assertRaises(ValueError):
                capture.validate_tools(manifest)

    def test_selected_compilers_and_llvm_package_are_bound_to_tools(self):
        for key, path in (("CMAKE_C_COMPILER", "/other/clang"),
                          ("CMAKE_CXX_COMPILER", "/other/clang++"), ("LLVM_DIR", "/other/lib/cmake/llvm")):
            manifest = copy.deepcopy(self.manifest)
            source = manifest["sources"]["candidate"]
            old = source["compiler_configuration"][key]
            source["compiler_configuration"][key] = path
            changed_cache(source, old + "\n", path + "\n")
            capture.validate_build(source)
            with self.assertRaisesRegex(ValueError, "selected tool identities"):
                capture.validate_tools(manifest)

    def test_selection_and_commands_cannot_be_reassigned(self):
        row = copy.deepcopy(self.results[0])
        expected = replay.expected_cells(3)[row["id"]]
        replay.validate_selection(row, expected)
        replay.validate_command(row, self.manifest)
        for field, value in (("role", "candidate"), ("workload", "dense-1000"), ("family", "wide"),
                             ("target", 3000), ("optimization", "O2"), ("repetition", 2), ("repetition", True)):
            changed = copy.deepcopy(row)
            changed[field] = value
            with self.assertRaises(ValueError):
                replay.validate_selection(changed, expected)
        for index in range(len(row["receipt"]["argv"])):
            changed = copy.deepcopy(row)
            changed["receipt"]["argv"][index] = "/other/argument"
            with self.subTest(index=index), self.assertRaisesRegex(ValueError, "process command"):
                replay.validate_command(changed, self.manifest)

    def test_capture_invocation_binds_declarations(self):
        replay.validate_invocation(self.manifest)
        for field in ("root", "driver"):
            manifest = copy.deepcopy(self.manifest)
            manifest["sources"]["baseline"][field] = manifest["sources"]["candidate"][field]
            with self.assertRaises(ValueError):
                replay.validate_invocation(manifest)
        manifest = copy.deepcopy(self.manifest)
        manifest["invocation"] += ["--out", manifest["capture_root"]]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            replay.validate_invocation(manifest)

    def test_complete_planned_and_observed_order(self):
        expected = replay.expected_cells(3)
        replay.validate_order(self.plan, self.results, expected)
        for target in ("plan", "results", "both"):
            plan, results = copy.deepcopy(self.plan), copy.deepcopy(self.results)
            if target in {"plan", "both"}:
                plan[0], plan[1] = plan[1], plan[0]
            if target in {"results", "both"}:
                results[0], results[1] = results[1], results[0]
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, "reordered"):
                replay.validate_order(plan, results, expected)
        for rows in (self.results[:-1], self.results[:-1] + self.results[:1]):
            with self.assertRaises(ValueError):
                replay.validate_order(self.plan, rows, expected)
        results = copy.deepcopy(self.results)
        results[1]["receipt"]["started_unix_ns"] = results[0]["receipt"]["started_unix_ns"]
        with self.assertRaisesRegex(ValueError, "observed experiment order"):
            replay.validate_order(self.plan, results, expected)

    def test_retained_object_bytes_are_independently_checked(self):
        row = copy.deepcopy(self.results[0])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / row["retained_output"]
            path.parent.mkdir()
            path.write_bytes(self.object_bytes)
            replay.validate_output(root, row)
            path.write_bytes(b"!" + self.object_bytes[1:])
            with self.assertRaisesRegex(ValueError, "object identity"):
                replay.validate_output(root, row)
            row["output_sha256"] = capture.sha256(path.read_bytes())
            with self.assertRaisesRegex(ValueError, "object identity"):
                replay.validate_output(root, row)

    def test_measured_source_history_and_published_tree_are_distinct(self):
        history = Mock()
        history.commit.side_effect = lambda revision: revision
        def git(_history, *args):
            if args[:2] == ("bundle", "verify"):
                return b""
            if args[:2] == ("bundle", "list-heads"):
                return (capture.REVISIONS["candidate"] + " refs/qualifications/build-1a-measured-source\n").encode()
            if args[0] == "rev-parse":
                return capture.IMPLEMENTATION_TREE.encode()
            return capture.REVISIONS["baseline"].encode()
        with patch.object(capture, "git", side_effect=git):
            result = capture.verify_history(history)
            self.assertTrue(result["complete_trees_equal"])
            self.assertNotEqual(result["measured_revision"], result["published_revision"])
        def wrong_tree(_history, *args):
            if args[0] == "rev-parse" and args[1].startswith(capture.PUBLISHED_REVISION):
                return b"0" * 40
            return git(_history, *args)
        with patch.object(capture, "git", side_effect=wrong_tree):
            with self.assertRaisesRegex(ValueError, "published implementation tree"):
                capture.verify_history(history)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "changed.bundle"
            path.write_bytes(capture.BUNDLE.read_bytes() + b"!")
            with self.assertRaisesRegex(ValueError, "bundle identity"):
                capture.verify_history(history, path)
        history.commit.side_effect = capture.MissingEvidence("missing measured revision")
        with self.assertRaises(capture.MissingEvidence):
            capture.verify_history(history)

    def test_shared_lifetime_validator_used_with_role_applicability(self):
        for row in self.results[:2]:
            role = row["role"]
            source = self.manifest["sources"][role]
            contract = replay.contracts.resolve_observation_contract(
                source["revision"], source_sha256=source["source_sha256"])
            stream = replay.records(self.streams[role], contract)
            profile = next(value for value in stream if value["schema"] == replay.observation.PROFILE_SCHEMA)
            releases = replay.validate_releases(stream, profile, row, contract, row["receipt"])
            self.assertEqual(len(releases), 3 if role == "candidate" else 0)
            if role == "candidate":
                with self.assertRaises(ValueError):
                    replay.validate_releases([profile], profile, row, contract, row["receipt"])
                lifetime = next(value for value in stream if value["schema"] == "forge.compilation-lifetimes.v1")
                with self.assertRaises(ValueError):
                    replay.validate_releases([lifetime, lifetime, profile], profile, row, contract, row["receipt"])

    def test_missing_measurement_remains_unavailable(self):
        value = replay.statistics_of([None, None])
        self.assertIsNone(value["median"])
        self.assertEqual(value["available"], 0)
        self.assertEqual(replay.statistics_of([None, 5])["median"], 5)


if __name__ == "__main__":
    unittest.main()
