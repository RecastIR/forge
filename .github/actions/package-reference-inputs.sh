#!/bin/bash
set -eu

list=$1
dest=$2
test -s "$list"
python3 -B cmake/build_guard.py build/dev/fixtures/Debug "$dest"
# The summary redirection below runs from inside the package.
case "$GITHUB_OUTPUT" in
    /*) output=$GITHUB_OUTPUT ;;
    *) output=$dest/$GITHUB_OUTPUT ;;
esac
python3 -B cmake/build_guard.py --publication "$output"
mkdir "$dest"
while IFS= read -r pe; do
    cp "build/dev/fixtures/Debug/$pe" "$dest/"
done < "$list"

cd "$dest"
xargs shasum -a 256 < "$list" > SHA256SUMS
digest=$(shasum -a 256 SHA256SUMS)
echo "sha256=${digest%% *}" >> "$GITHUB_OUTPUT"
