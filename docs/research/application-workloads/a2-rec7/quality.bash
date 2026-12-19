#!/bin/bash
# Same scope and worker policy as the corrected #157 checks, with this diff's units.
set -euo pipefail
cd "$R"
export BASE=554f38bb9b7cf0e53107b781e3d4ddbbb1dfb761
export FORGE_STYLE_BASE="$BASE" FORGE_LINT_JOBS=1
make format-check LLVM_CONFIG="$LLVM_CONFIG"
"$L/clang-format" --dry-run --Werror "$X"/{site.inc,scalar.cpp,measure.cpp}
PYTHONPATH=cmake python3.12 -B -c 'import lint_scope as l; u=l.first_party_units(); print(len(l.ownership(u)),len(u))'
python3.12 -B -Werror tests/integration/test_process_inventory.py Admission -v
for script in "$X"/*.bash; do bash -n "$script"; done
python3.12 -B -Werror - "$X" <<'CHECK'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
for file in Path(sys.argv[1]).glob("*.py"):
    compile(file.read_bytes(), str(file), "exec")
import release
from events import require
require(len(release.ledger()) == 13 and release.MANIFEST["Release"] ==
        {"bytes": 483138, "sha256": release.PIN}, "public pins")
sys.argv = ["release.py"]
try:
    release.main()
except ValueError as refusal:
    require("requires separate clearance" in str(refusal), "clearance guard")
else:
    raise ValueError("no clearance guard")
print("public pins and default refusal passed")
CHECK
git diff --check "$BASE"
git diff --exit-code "$BASE" -- .github runtime tests/differential tests/fixtures cmake
test "$(grep -c -- --require-qualified .github/workflows/ci.yml | tr -d ' ')" = 24
sed 's/{cfg,guarded_call,frame_store,jump_table,recovery}/{call_flow,executable,group_analysis,lift,local_call,recovery}/;s/"whole": 6, "changed": 6/"whole": 7, "changed": 7/;s/Path(p).stem/Path(p).parent.name + "-" + Path(p).stem/' \
    "$D/tidy.bash" > "$T/tidy.bash"
bash "$T/tidy.bash"
