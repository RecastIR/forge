"""Versioned BUILD evidence semantics, selected by exact producer identities.

Hash declarations choose a parser contract; they do not authenticate a capture.
The historical verifier additionally checks committed sources and the execution
ledger. A later capture cannot opt into legacy omissions by copying an old hash.
"""

import hashlib
import io
from pathlib import Path
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[3]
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
    try:
        raw = SOURCE_FIXTURE.read_bytes()
    except OSError as error:
        raise ValueError("pinned BUILD.0 source fixture unavailable") from error
    if hashlib.sha256(raw).hexdigest() != SOURCE_FIXTURE_SHA256:
        raise ValueError("pinned BUILD.0 source fixture digest mismatch")
    expected = {**SOURCE_CONTRACT,
                **{f"{PRODUCER_DIRECTORY}/{name}": digest for name, digest in PRODUCERS.items()},
                f"{PRODUCER_DIRECTORY}/measure.py": CURRENT_OBSERVER,
                CALIBRATION_WORKFLOW: HISTORICAL_WORKFLOWS[SOURCE_FIXTURE_REVISION]}
    try:
        with ZipFile(io.BytesIO(raw)) as archive:
            if len(archive.namelist()) != len(expected) or set(archive.namelist()) != set(expected):
                raise ValueError("pinned BUILD.0 source fixture inventory mismatch")
            sources = {name: archive.read(name) for name in expected}
    except (BadZipFile, KeyError) as error:
        raise ValueError("invalid pinned BUILD.0 source fixture") from error
    for name, digest in expected.items():
        if hashlib.sha256(sources[name]).hexdigest() != digest:
            raise ValueError("pinned BUILD.0 source fixture member mismatch: " + name)
    return sources


def hosted_matrix_contract(workflow_hash, committed):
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
        "producer_sha256": {name: PRODUCERS[name] for name in ("run.py", "workloads.py", "components.py")},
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
    for name, expected in PRODUCERS.items():
        if producers.get(name) != expected:
            raise ValueError("unqualified compilation producer contract: " + name)
    observer = LEGACY_OBSERVERS.get(revision, CURRENT_OBSERVER)
    if producers.get("measure.py") != observer:
        raise ValueError("observer producer contract is not applicable to measurement revision")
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
        for name, expected in producers.items():
            if (not isinstance(name, str) or Path(name).name != name or not name.endswith(".py")
                    or hashlib.sha256(history.read(revision, f"{PRODUCER_DIRECTORY}/{name}")).hexdigest() != expected):
                raise ValueError("producer differs from its committed capture source: " + str(name))
        for name, expected in SOURCE_CONTRACT.items():
            if hashlib.sha256(history.read(revision, name)).hexdigest() != expected:
                raise ValueError("unqualified compiler observation contract: " + name)
        diagnostic_source = history.read(revision, "compiler/src/diagnostics.def")
    if hashlib.sha256(diagnostic_source).hexdigest() != SOURCE_CONTRACT["compiler/src/diagnostics.def"]:
        raise ValueError("pinned diagnostic vocabulary unavailable; supply historical source verification")
    workflow_hash = HISTORICAL_WORKFLOWS.get(revision)
    if hosted_workflow is not None and hosted_workflow != CALIBRATION_WORKFLOW:
        raise ValueError("unqualified native compilation workflow contract: " + str(hosted_workflow))
    if history is not None:
        committed_hash = hashlib.sha256(history.read(revision, CALIBRATION_WORKFLOW)).hexdigest()
        if workflow_hash is not None and committed_hash != workflow_hash:
            raise ValueError("historical workflow differs from its exact recorded contract")
        workflow_hash = committed_hash
        if workflow_hash not in CALIBRATION_WORKFLOW_HASHES:
            raise ValueError("unqualified native calibration workflow contract")
    hosted_matrix = None
    if hosted_workflow is not None:
        hosted_matrix = hosted_matrix_contract(workflow_hash, history is not None)
    calibration = None
    if workflow_hash is not None:
        # Both reviewed workflows explicitly request three repetitions at these
        # targets. Their pinned calibrate.py supplies timeout=60 and interval=.02.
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
        "source_sha256": dict(SOURCE_CONTRACT),
        "committed_source_contract_verified": history is not None,
        "limitations": limitations,
    }
