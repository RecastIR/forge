set -eu
cd "$W"
test "$(git rev-parse HEAD)" = "$WORKER_REV"
go -C tools build -trimpath -mod=vendor -buildvcs=false -o "$OUT/worker" ./ctest-junit
python3.12 -B "$R/offline.py" > "$O/checks/integrated.offline.json"
shasum -a 256 "$OUT/worker"
python3.12 -B "$D/junit-policy/selection_checks.py" --binary "$OUT/worker"
python3.12 -B "$R/corpus.py" "$OUT/bare.json" "$OUT/worker"
python3.12 -B "$S/stages.py" "$OUT/stages.json" "$OUT/worker"
"$VIRTUAL_ENV/bin/python" -B "$P/replay.py" live
"$VIRTUAL_ENV/bin/python" -B "$P/reuse.py"
python3.12 -B "$R/lifecycle.py" "$GO_ARCHIVE" "$DISPOSABLE" "$FIXTURES" > "$OUT/lifecycle.json"
