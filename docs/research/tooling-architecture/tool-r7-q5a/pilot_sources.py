"""Additional immutable inputs for the controlled CPU.3c comparison."""
import json

from origins import HERE, PILOT, PINS, check, encode, git, imports, sha

TEST_INPUTS = (PILOT+"test_independent_reference.py", PILOT+"evidence/darwin-exe.json")
ROLES = ("parent", "jump")


def project(folder):
    root = folder/"parent"
    with imports(root, PILOT):
        import pilot
        import qualification_evidence as evidence
        sources = {name: sha((root/name).read_bytes()) for name in pilot.INDEPENDENT_PRODUCERS}
        scope = (*pilot.SOURCE_SCOPE, *evidence.ADDITIONAL_APPLICABILITY_SCOPE)
        baseline = pilot.BASELINE
    objects = {}
    for subject in ROLES:
        revision = PINS[subject]
        check(git("merge-base", baseline, revision).decode().strip() == baseline, "pilot lineage")
        items = git("ls-tree", "-z", revision, "--", *scope).decode().split("\0")[:-1]
        objects[subject] = {row.split("\t")[1]: row.split("\t")[0].split()[2] for row in items}
        check(set(objects[subject]) == set(scope), subject+" applicability")
        for path, digest in sources.items():
            check(sha(git("show", revision+":"+path)) == digest, "pilot source "+path)
    examples = {}
    for path in TEST_INPUTS:
        key = PINS["parent"]+":"+path
        length = int(git("cat-file", "-s", key))
        check(length <= 256*1024, path)
        data = git("show", key)
        check(length == len(data), path)
        examples[path] = dict(sha256=sha(data), bytes=length)
        target = root/path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(data)
    return dict(baseline=baseline, sources=sources, objects=objects, examples=examples)


def bind(folder):
    expected = json.loads((HERE/"pilot-sources.json").read_bytes())
    check(encode(project(folder)) == encode(expected), "pilot source bindings")
