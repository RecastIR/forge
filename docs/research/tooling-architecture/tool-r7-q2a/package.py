"""Public checks only. Excludes executable entries, private sealed jobs and owner capabilities."""
import os
from pathlib import Path
import shutil
import tarfile

root = Path(os.environ["O"])
evidence = Path(__file__).parent / "evidence"
for name in ("bindings.json", "regression.json", "membership.json.gz", "qualification.json", "prospective.json", "review.json"):
    shutil.copyfile(root / "package" / name, evidence / name)
files = [p for p in (root / "checks").iterdir()
         if p.is_file() and p.suffix in (".log", ".exit", ".txt", ".json") and p.name != "test_differential.final.log"]
files += [root / "tool" / (name + ".json") for name in
          ("bare", "protected", "stages", "live", "live-guard", "reuse", "lifecycle")]
with tarfile.open(evidence / "checks.tar.gz", "w:gz") as archive:
    for path in sorted(files):
        assert not path.is_symlink()
        archive.add(path, arcname=str(path.relative_to(root)), recursive=False)
print(len(files), "public files")
