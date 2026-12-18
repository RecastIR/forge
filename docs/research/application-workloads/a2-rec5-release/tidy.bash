#!/bin/bash
# Use the ordinary focused compile flags with the existing two-phase lint driver.
set -euo pipefail
export DB=$(mktemp -d "$T/lint-XXXXXXXX")
echo "${DB##*/}"
export FORGE_LINT_EVIDENCE="$DB/check"
"$L/clang-tidy" --verify-config "--config-file=$R/.clang-tidy"
INC=$("$LLVM_CONFIG" --includedir)
files=(compiler/src/lift/{cfg,guarded_call,frame_store,jump_table,recovery}.cpp tests/unit/local_call.cpp)
common=("$CXX" -std=c++20 -O0 -arch arm64 -fno-rtti -fexceptions -Wall -Wextra -Wpedantic -Wconversion -Wshadow -Icompiler/src -Iruntime/include -Iruntime/src -I"$T/focus/generated" -isystem "$INC" -fno-omit-frame-pointer -isysroot "$SDKROOT")
python3.12 -B - "${common[@]}" -- "${files[@]}" <<'PY'
import json
import os
import sys
from pathlib import Path

db = Path(os.environ["DB"])
k = sys.argv.index("--")
entries = [dict(file=p, directory=str(Path.cwd()),
                arguments=sys.argv[1:k] + ["-c", p, "-o", str(db / (Path(p).stem + ".o"))])
           for p in sys.argv[k + 1:]]
(db / "compile_commands.json").write_text(json.dumps(entries))
PY
python3.12 -B cmake/lint.py "$INC" "$L/clang-tidy" -p "$DB" "${files[@]}" >"$DB/driver.log" 2>&1 || { tail -30 "$DB/driver.log"; exit 1; }
head -1 "$DB/driver.log"
python3.12 -B - <<'PY'
import json
import os
from pathlib import Path

a = json.loads(Path(os.environ["FORGE_LINT_EVIDENCE"], "analysis.json").read_bytes())
counts = {key: len(value) for key, value in a["phases"].items()}
print(a["complete"], a["base"], a["workers"], counts)
if (not a["complete"] or a["base"] != os.environ["BASE"] or a["workers"] != 1
        or counts != {"whole": 6, "changed": 6}):
    raise ValueError("incomplete focused lint evidence")
PY
