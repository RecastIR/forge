"""Versioned BUILD evidence semantics, selected by exact producer identities.

Hash declarations choose a parser contract; they do not authenticate a capture.
The historical verifier additionally checks committed sources and the execution
ledger. A later capture cannot opt into legacy omissions by copying an old hash.
"""

import hashlib
import io
from pathlib import Path
import re
from zipfile import BadZipFile, ZipFile

from validate_lifetimes import BUILD0, BUILD1A


ROOT = Path(__file__).resolve().parents[3]
# A watchdog for local source-object operations, not a compilation performance
# requirement. Each BUILD validation invocation owns a fresh History reader.
GIT_TIMEOUT_SECONDS = 5
PRODUCER_DIRECTORY = "tests/benchmarks/compilation"
PRODUCERS = {
    "run.py": "b85d86bd6219f60a6074e04602ad9a0d480fc76339ef7077b6bbe45dd4c57122",
    "workloads.py": "07aceb591562206615127484d330c5676174e645a5c473c68f0e0258759601c1",
    "calibrate.py": "ce458b99b1efbbc979a7643b447af932f141319fb4df760565b59aac3639fb09",
    "components.py": "1563844125a4ebb4b284def0f45c9ad2a0477195dc693002be37ea1c065dedba",
}
CURRENT_OBSERVER = "3a43ecea983afa5da9741a8ac269e56a9407bd0a492f20537051582cafc61a6c"
LEGACY_OBSERVERS = {
    "2eeb9ebf71a980068490abc70602b061ef30b84e":
        "fe9c331c74fb6654b6d01152aa8e6068ac8012641639ee61b510f72fc4a1015e",
    "177c453b4dca0a7f27564e66b593a573ac11a276":
        "fe9c331c74fb6654b6d01152aa8e6068ac8012641639ee61b510f72fc4a1015e",
    "673631e7b10f39d49969e6c7e7625307581adc48":
        "3f5a229b7d0a1edc461b38a7a9bd5edf448d0ac48c7da7c3f483ef07f3851696",
}
CALIBRATION_WORKFLOW = ".github/workflows/compilation-scalability-native.yml"
CALIBRATION_WORKFLOW_HASHES = {
    "69a15e784fa8bf7f523ef0d6f42766c33c5ad1ac25d51733b1e86fff1173c0d8",
    "07f9f266aa4f1be880b40844b0f50aefa50a3b5bee3becd70c7295b96da31d50",
}
HISTORICAL_WORKFLOWS = {
    "2eeb9ebf71a980068490abc70602b061ef30b84e":
        "69a15e784fa8bf7f523ef0d6f42766c33c5ad1ac25d51733b1e86fff1173c0d8",
    "177c453b4dca0a7f27564e66b593a573ac11a276":
        "07f9f266aa4f1be880b40844b0f50aefa50a3b5bee3becd70c7295b96da31d50",
    "673631e7b10f39d49969e6c7e7625307581adc48":
        "07f9f266aa4f1be880b40844b0f50aefa50a3b5bee3becd70c7295b96da31d50",
    "a36f45fc547cafec611944129648a08d11ed9e95":
        "07f9f266aa4f1be880b40844b0f50aefa50a3b5bee3becd70c7295b96da31d50",
}
WORKLOAD_FAMILIES = ("independent", "wide", "deep", "dense", "large-body", "branches", "data", "recursive")
# These producer sources determine the emitted profile, diagnostic vocabulary
# and stage order. They are identical in all four retained BUILD.0 captures.
SOURCE_CONTRACT = {
    "tests/benchmarks/compilation/driver.cpp": "c65786b7fea3ce1e9361d22466264dadc43c5045089885c1447e6a614a7f214d",
    "compiler/src/compilation_profile.cpp": "e151c29a85b23b065f131dd1519e1c419ba2d9f3c0f03cc0c0a873d1a68f060d",
    "compiler/src/compilation_profile.h": "9ae803b344a07bac32cb36e5cda32912458c699ad62057f8ba509442958f83a2",
    "compiler/src/diagnostics.def": "69277165e984ab2aa3c93d8a8e66e31be4abd957e68d4e1212ca44945b3f78df",
    "compiler/src/lift/lift.cpp": "165d0afdf068bd47f784fda4c098bd5cd9be4270f90456eab45943e4a43be135",
    "compiler/src/output/executable.cpp": "7f872b6f6a2ba41cc769715a0deae1ca0a485508d668e877a2b66ccd7af04470",
    "compiler/src/output/publication.cpp": "6d72bce6df7aebcf307c493848aec9350af856f6c75065f11c22d2baeff0e735",
    "cli/src/analysis_input.cpp": "b7d644d1a5b8c4e6c37d070b8d9c01c30a7e4d1f44f882830fc9ba19af74f7c1",
    "cli/src/diagnostic.cpp": "cb3985c11ee937df42a3df552a39cb6c9f59f50a13af167a0182433ce4b11674",
    "cli/src/commands/lift.cpp": "db951216bced4affb689644ec6ceec2bb1833bb685a8f6fe694135e6c1adf5e5",
}
SOURCE_FIXTURE = Path(__file__).with_name("fixtures") / "build0-observation-v1.zip"
SOURCE_FIXTURE_REVISION = "a36f45fc547cafec611944129648a08d11ed9e95"
SOURCE_FIXTURE_SHA256 = "eefb449a357599c31c474b5de77164557df2eb4caab92ba993a3ef64b5e3ef8d"


def read_source_fixture():
    """Read the immutable BUILD.0 vocabulary and hermetic historical sources.

    This fixture selects the existing v1 semantics. It never proves that a
    capture used these sources; only the historical Git verifier does that.
    A later compiler/producer needs a separately reviewed source contract.
    """
    expected = {**SOURCE_CONTRACT,
                **{f"{PRODUCER_DIRECTORY}/{name}": digest for name, digest in PRODUCERS.items()},
                f"{PRODUCER_DIRECTORY}/measure.py": CURRENT_OBSERVER,
                CALIBRATION_WORKFLOW: HISTORICAL_WORKFLOWS[SOURCE_FIXTURE_REVISION]}
    return _read_source_fixture(SOURCE_FIXTURE, SOURCE_FIXTURE_SHA256, expected, "BUILD.0")


def _read_source_fixture(path, digest, expected, contract):
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise ValueError(f"pinned {contract} source fixture unavailable") from error
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"pinned {contract} source fixture digest mismatch")
    try:
        with ZipFile(io.BytesIO(raw)) as archive:
            if len(archive.namelist()) != len(expected) or set(archive.namelist()) != set(expected):
                raise ValueError(f"pinned {contract} source fixture inventory mismatch")
            sources = {name: archive.read(name) for name in expected}
    except (BadZipFile, KeyError) as error:
        raise ValueError(f"invalid pinned {contract} source fixture") from error
    for name, digest in expected.items():
        if hashlib.sha256(sources[name]).hexdigest() != digest:
            raise ValueError(f"pinned {contract} source fixture member mismatch: " + name)
    return sources


# BUILD.0's retained hashes above remain immutable. The paired experiment used
# a later baseline with the same observation semantics and an already separated
# CLI executor. These additional sources bind that baseline's ownership path.
PAIRED_BASELINE = "7cfd438fa77baa7feff14261b03a206b8738ffe5"
BASELINE_SOURCE_CONTRACT = {
    **SOURCE_CONTRACT,
    "compiler/src/output/executable.h": "bac16aeba97eb08996a2abc588a09f1c0a51af130247b2ec1b1c258b0eef2f7c",
    "compiler/src/output/publication.h": "3ef8e7fa9d29723dd480582fbd33a42751d3c22904a145ecae3d7802f35eebd5",
    "cli/src/analysis_input.h": "74ebeeceb02d602b9ff0ccae3c79392675ad48bc31c28dfc77d6b2fbccf8b3ae",
    "cli/src/commands/lift_execution.cpp": "6aad3360c0c1e86107965d2ba67466c1d4aa1efa81f336fe92a3cd456991222d",
}
BUILD1A_SOURCE_CONTRACT = {
    **BASELINE_SOURCE_CONTRACT,
    "tests/benchmarks/compilation/driver.cpp": "71f8485309b6d60cbdddf9a6dff71389be8c0903ed3aa90a19b96e6797c26ffe",
    "compiler/src/compilation_profile.cpp": "cfcff8c8dc762c3a03068fbcedebb52b3cc8a8e9473283426a1e5e243fcfffb9",
    "compiler/src/compilation_profile.h": "80b0bfc8645bd6e811e5398a7ce424b4bf7b4545cb717028b6d53ccf39959592",
    "compiler/src/output/executable.cpp": "514c0afef29a29a72b22f23cf292c17c01e62e20eed713fedf9f6392104c020d",
    "compiler/src/output/executable.h": "ea6db0b48a1560cf45824fba16fcafc2244f1cf5f6418748bf8ea183e78cc864",
    "compiler/src/output/publication.cpp": "42c113814070db7c9a80a920aaa810b262ca63a267cbf7b9bd03a7489c7e714c",
    "compiler/src/output/publication.h": "44e8b6cf3efaeef7a7589c0a3f10114245eb92fe4a54d79565eb0111c1e8176b",
    "cli/src/commands/lift_execution.cpp": "9aa9a2b529fca0bf9f91bcade7559bd635760d88e621a78f03c61afc3e9c9a43",
}
# Reviewed helper bytes, independently of the compiler contract.
# A source-preserving documentation/validation revision can reuse BUILD.1a;
# arbitrary future compiler or measurement helper changes cannot opt into it.
BUILD1A_PRODUCERS = {
    **PRODUCERS,
    "run.py": "b2e46674e95185c636ffc9d2e383649df79474f9c0e820fff52c1ff7ece2d6f4",
    "calibrate.py": "f43696ac533064f158ebd47e0cf7758f357bd1cc0bed4b6bb831a4d2acdf877f",
    "validate_observations.py": "e20bb886d70ff6ab76cbfcc4ef17809ba98fecb7fb26a19ef3cd096f37c6f6a1",
    "validate_lifetimes.py": "d2630466dda1481c576376a0524576bf65f6a70ebbc94fc85a4fdafed1379716",
}
BUILD1A_SOURCE_FIXTURE = Path(__file__).with_name("fixtures") / "build1a-observation-v1.zip"
BUILD1A_SOURCE_FIXTURE_REVISION = "9922c203d352dc5d20288d81103f142a4a7515ce"
BUILD1A_SOURCE_FIXTURE_SHA256 = "4c78ce0d8eb823031ed359d71de85edc9d7de36c71e3b367dbbffa74b6d6be4d"


def read_build1a_source_fixture():
    """Read reviewed BUILD.1a bytes for hermetic synthetic-source tests.

    Later compiler sources cannot replace this contract. Actual capture
    verification still binds the recorded revision through its Git objects.
    """
    expected = {**BUILD1A_SOURCE_CONTRACT,
                **{f"{PRODUCER_DIRECTORY}/{name}": digest for name, digest in BUILD1A_PRODUCERS.items()},
                f"{PRODUCER_DIRECTORY}/measure.py": CURRENT_OBSERVER,
                CALIBRATION_WORKFLOW: HISTORICAL_WORKFLOWS[SOURCE_FIXTURE_REVISION]}
    return _read_source_fixture(BUILD1A_SOURCE_FIXTURE, BUILD1A_SOURCE_FIXTURE_SHA256, expected, "BUILD.1a")


def _observation_sources(revision):
    if not isinstance(revision, str) or re.fullmatch(r"[0-9a-f]{40}", revision) is None:
        raise ValueError("compiler observation contract requires an exact committed revision")
    if revision in HISTORICAL_WORKFLOWS:
        return SOURCE_CONTRACT, BUILD0
    if revision == PAIRED_BASELINE:
        return BASELINE_SOURCE_CONTRACT, BUILD0
    return BUILD1A_SOURCE_CONTRACT, BUILD1A


def resolve_observation_contract(revision, history=None, source_sha256=None, *, committed_sources=None):
    """Select compiler semantics from reviewed, optionally committed sources.

    A verified complete inventory may be supplied by the paired capture replay;
    this narrow contract requires its relevant subset, not a competing inventory.
    BUILD.0 remains restricted to its recorded revisions. BUILD.1a is reusable
    only while all reviewed compiler/CLI/driver source identities still match.
    The ordinary resolver supplies its invocation-owned committed snapshot so
    compiler and helper validation share one bounded source read.
    """
    expected, selected = _observation_sources(revision)
    if source_sha256 is not None:
        if not isinstance(source_sha256, dict):
            raise ValueError("compiler source_sha256 must be an identity mapping")
        for path, digest in expected.items():
            if source_sha256.get(path) != digest:
                raise ValueError("unqualified compiler observation contract: " + path)
    elif history is None and selected == BUILD1A:
        raise ValueError("unqualified compiler observation contract: current source identities are required")
    if history is not None:
        if committed_sources is None:
            committed_sources = history.read_many(revision, expected)
        for path, digest in expected.items():
            if hashlib.sha256(committed_sources[path]).hexdigest() != digest:
                raise ValueError("unqualified compiler observation contract: " + path)
    return {"profile_contract": selected, "source_sha256": dict(expected),
            "committed_source_contract_verified": history is not None}


def hosted_matrix_contract(workflow_hash, committed, producers=PRODUCERS):
    """Reviewed semantics of the two pinned workflows and their exact producers.

    These are historical facts, not imports from today's producer CLI. The
    workflow digests select its explicit arguments; PRODUCERS selects the
    defaults and fixed native O0/O2 schedule in run.py and components.py.
    Inventory reconstruction still derives workload/cell identities rather
    than accepting a claimed canonical count.
    """
    if workflow_hash not in CALIBRATION_WORKFLOW_HASHES:
        raise ValueError("unqualified native compilation workflow contract")
    return {
        "workflow": CALIBRATION_WORKFLOW,
        "workflow_sha256": workflow_hash,
        "committed_workflow_verified": committed,
        "workflow_values": {
            "sizes": "1000,3000,10000,100000,1000000", "repetitions": 3,
            "inputs": "build/tmp/compilation-scalability-components/inputs.json",
            "timeout": 30, "total_seconds": 1200, "memory_limit_mib": 4096,
        },
        "producer_defaults": {
            "families": ",".join(WORKLOAD_FAMILIES), "repeat_max_target": 10000,
            "mode": "native", "interval": 0.02, "functions": 0, "body": 0,
            "fanout": 0, "data_bytes": 0,
        },
        "producer_sha256": {name: producers[name] for name in ("run.py", "workloads.py", "components.py")},
        "optimization_configurations": ["O0", "O2"],
        "optimization_order": "O0,O2 on odd repetitions; O2,O0 on even repetitions",
        "external_source_revision": "0784374d561435f7c787a555aeab8ede699ed298",
        "external_workloads": ["musl-strcmp-source-O0", "musl-strcmp-source-O2"],
    }


def resolve_contract(manifest, history=None, *, hosted_workflow=None):
    """Select known semantics; optionally bind every source to recorded Git.

New producer behavior needs an explicitly reviewed contract. Merely declaring
the old schema or omitting cleanup fields cannot downgrade a new capture.
The historical verifier explicitly supplies the hosted workflow after binding
the run identity. A local experiment at the same revision may select another
matrix; producer/source identity alone does not select hosted configuration.
"""
    from validate_observations import parse_diagnostic_contract

    revision = manifest.get("measurement_revision")
    producers = manifest.get("producer_sha256", {})
    if not isinstance(producers, dict):
        raise ValueError("producer_sha256 must be an identity mapping")
    observer = LEGACY_OBSERVERS.get(revision, CURRENT_OBSERVER)
    if producers.get("measure.py") != observer:
        raise ValueError("observer producer contract is not applicable to measurement revision")
    historical = revision in HISTORICAL_WORKFLOWS or revision == PAIRED_BASELINE
    expected_producers = PRODUCERS if historical else BUILD1A_PRODUCERS
    expected_sources, _ = _observation_sources(revision)
    sources = None
    if history is not None:
        for name in producers:
            if not isinstance(name, str) or Path(name).name != name or not name.endswith(".py"):
                raise ValueError("producer differs from its committed capture source: " + str(name))
        # One read-only snapshot, owned by this call, binds all declared
        # producers and the selected compiler/workflow sources to one commit.
        # No bytes or successful validation are retained for the next capture.
        sources = history.read_many(revision, [*(f"{PRODUCER_DIRECTORY}/{name}" for name in producers),
                                               *expected_sources, CALIBRATION_WORKFLOW])
        for name, expected in producers.items():
            if hashlib.sha256(sources[f"{PRODUCER_DIRECTORY}/{name}"]).hexdigest() != expected:
                raise ValueError("producer differs from its committed capture source: " + str(name))
    for name, expected in expected_producers.items():
        if producers.get(name) != expected:
            raise ValueError("unqualified compilation producer contract: " + name)
    observations = resolve_observation_contract(revision, history, manifest.get("source_sha256"),
                                                committed_sources=sources)
    legacy = revision in LEGACY_OBSERVERS
    limitations = []
    if legacy:
        limitations.append("This exact historical producer retained no cleanup state scans or signal-acceptance record; "
                           "cleanup success and the cause of observer errors cannot be reconstructed beyond its receipt.")
    if history is None:
        limitations.append("Producer behavior is selected by recorded digests; run verify.py with Git history to "
                           "bind declarations to their committed measurement revision.")
        diagnostic_source = read_source_fixture()["compiler/src/diagnostics.def"]
    else:
        diagnostic_source = sources["compiler/src/diagnostics.def"]
    if hashlib.sha256(diagnostic_source).hexdigest() != observations["source_sha256"]["compiler/src/diagnostics.def"]:
        raise ValueError("pinned diagnostic vocabulary unavailable; supply historical source verification")
    workflow_hash = HISTORICAL_WORKFLOWS.get(revision)
    if hosted_workflow is not None and hosted_workflow != CALIBRATION_WORKFLOW:
        raise ValueError("unqualified native compilation workflow contract: " + str(hosted_workflow))
    if history is not None:
        committed_hash = hashlib.sha256(sources[CALIBRATION_WORKFLOW]).hexdigest()
        if workflow_hash is not None and committed_hash != workflow_hash:
            raise ValueError("historical workflow differs from its exact recorded contract")
        workflow_hash = committed_hash
        if workflow_hash not in CALIBRATION_WORKFLOW_HASHES:
            raise ValueError("unqualified native calibration workflow contract")
    hosted_matrix = None
    if hosted_workflow is not None:
        hosted_matrix = hosted_matrix_contract(workflow_hash, history is not None, expected_producers)
    calibration = None
    native_calibration = (historical or manifest.get("configuration", {}).get("mode") == "native"
                          and manifest.get("native_darwin_arm64") is True)
    if workflow_hash is not None and native_calibration:
        # Both reviewed workflows explicitly request three repetitions at these
        # targets. Their pinned calibrate.py supplies timeout=60 and interval=.02.
        # Current portable object/IR experiments do not inherit a native-only
        # calibration obligation merely by generating a large-body input.
        calibration = {"targets": [1000, 10000], "repetitions": 3, "timeout_seconds": 60,
                       "sample_interval_seconds": 0.02, "workflow": CALIBRATION_WORKFLOW,
                       "workflow_sha256": workflow_hash, "committed_workflow_verified": history is not None}
    return {
        "contract_id": "forge.compilation-observer.legacy" if legacy else "forge.compilation-observer.drain-v1",
        "inventory_contract": "forge.compilation-inventory.v1",
        "hosted_matrix": hosted_matrix,
        "calibration": calibration,
        "cleanup_required": not legacy,
        "provenance_required": not legacy,
        "workload_families": list(WORKLOAD_FAMILIES),
        "external_inputs_record": "components/inputs.json",
        "external_inputs_configuration_suffix": "build/tmp/compilation-scalability-components/inputs.json",
        "diagnostics": parse_diagnostic_contract(diagnostic_source.decode()),
        **observations,
        "limitations": limitations,
    }
