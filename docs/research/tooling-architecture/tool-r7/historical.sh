#!/bin/sh
# As in R4. Use only the pinned local image and independently verified local inputs.
set -eu
cmp "$INPUT/deny.py" "$R/deny.py"
test "$(shasum -a 256 "$INPUT/go.tar.gz" | cut -d' ' -f1)" = 3392582988a273a87ab5043ee1b2c9c17a2c3c00580bf9326c47a2e0aaaeac92
docker run --rm --user 1000:1000 -e HOME=/tmp --platform linux/arm64 --network none --pull never \
  -v "$INPUT:/input:ro" -v "$C:/current:ro" -v "$H:/history:ro" \
  python@sha256:dbbe4ceb97851e2e5fa83798b239811f871cb743b259ba3563737349f6bcfaa0 sh -ec '
    tar -C /tmp -xzf /input/go.tar.gz
    export FORGE_CTEST_JUNIT_GO=/tmp/go/bin/go PATH=/tmp/go/bin:$PATH
    for w in /history /current; do
      cd "$w"
      python -IB /input/deny.py tests/integration/test_ctest_junit_provisioning.py -v
    done'
