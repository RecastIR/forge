"""Compare retained A1 input bindings. This does not renew a native result."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: bindings.py A1_REPLAY_INPUT_DIRECTORY")
    inputs = Path(sys.argv[1])
    producer = "4229677841f8036888e3594e48a7541e592ee59c"
    preflight = Path("docs/research/compilation-validation/ci6c3/preflight.json")
    frozen = json.loads(preflight.read_text())
    require(git("rev-parse", producer + "^{tree}") == frozen["integration_tree"], "CI.6 tree")
    for key in ("source_bindings", "frozen_workload_sha256"):
        for path, digest in frozen[key].items():
            require(sha256(Path(path).read_bytes()).hexdigest() == digest, path)
        print(key, len(frozen[key]))

    for config, digest in frozen["frozen_pe_sha256_from_build_receipts"].items():
        pe = inputs / (config + "-1") / "bin/a1_adler32.exe"
        require(sha256(pe.read_bytes()).hexdigest() == digest, f"{config} PE differs")
        print(config, digest)

    for path, obj in frozen["frozen_implementation_objects"].items():
        require(git("rev-parse", producer + ":" + path) == obj, path)
        current = git("rev-parse", "HEAD:" + path)
        if current != obj:
            change = git("diff", "--name-status", obj, current)
            require(path == "docs/research/application-workloads/a1-exec1" and
                    change == "A\tqualification-closure.md", f"{path} differs: {change}")
            print(path, change)

    baseline = "tests/differential/qualification-baseline.json"
    require(git("rev-parse", producer + ":" + baseline) == git("hash-object", baseline), baseline)
    contracts = json.loads(Path(baseline).read_text())["observation_contracts"]
    active = [row for row in contracts if row["active"]]
    require(len(contracts) == frozen["retained_contract_count"] and
            active == frozen["active_successors"], "observation history differs")
    print("contracts", len(contracts), "active", len(active))
    print("Review the non-documentation delta since A1.2's accepted base")
    print(git("diff", "--name-status", "8ad875fa00ec1c9030191f0a828325993e09a683",
              "HEAD", "--", ".", ":(exclude)docs"))


if __name__ == "__main__":
    main()
