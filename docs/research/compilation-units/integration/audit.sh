set -eu
cd "$B"
mkdir -p "$O/audit"
cp "$DOC/retirement-f1/review.go" "$O/audit/"
cp "$O/package/receipt_test.go.txt" "$O/audit/receipt_test.go"
cp "$O/package/preparation_test.go.txt" "$O/preparation_test.go"
printf '{"Replace":{"%s/tools/compilation-units/combined_test.go":"%s/preparation_test.go"}}\n' "$B" "$O" > "$O/prep-overlay.json"
PREPARATION="$O/capture/producer" go -C tools/compilation-units test -mod=readonly -overlay "$O/prep-overlay.json" -count=1 -v -run '^TestCombinedPreparation$' .
go test -count=1 -v "$O/audit/review.go" "$O/audit/receipt_test.go"
