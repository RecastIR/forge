# Recheck each accepted archive at its original location and on the joined tree.
set -eu
for ledger in "$1/docs/research/tooling-architecture/tool-r7/evidence" "$2/$DOC/retirement" "$2/$DOC/retirement-f1"; do
 (cd "$ledger" && shasum -a 256 -c SHA256SUMS)
done
report=$1/docs/research/tooling-architecture/tool-r7/f1.md
if [ -n "${F1_RAW:-}" ]; then
 (cd "$F1_RAW" && awk -F'`' '/^### Local evidence identities/{enabled=1;next}/^### Regression/{exit}enabled && NF==5{print $4 "  " $2}' "$report" | shasum -a 256 -c -)
fi
