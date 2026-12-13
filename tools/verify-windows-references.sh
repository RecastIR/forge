#!/bin/sh
# Observe the standalone executables on native Windows x64 (the windows-integer-reference stages).
#
# Usage: verify-windows-references.sh EXECUTABLES FIXTURES AMSG_OBSERVER EVIDENCE
# Requires PE_MANIFEST_SHA256 and AMSG_OBSERVER_SHA256. Each completed stage is
# appended as `<stage>=success` to $GITHUB_OUTPUT when it is set; the first
# failing stage stops the sequence, so later stages remain unreported (not_run).
set -eu
repo=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
executables=$1 fixtures=$2 observer=$3 evidence=$4
output=${GITHUB_OUTPUT:-/dev/null}
: "${PE_MANIFEST_SHA256:?}" "${AMSG_OBSERVER_SHA256:?}"

python -B "$repo/cmake/build_guard.py" --publication "$evidence" "${GITHUB_OUTPUT:-}" "${FORGE_LIFECYCLE_EVIDENCE:-}"

integration() {
    python -B "$repo/tests/integration/test_executable.py" "$@"
}
reference() {
    script=$1
    shift
    python -B "$repo/tests/differential/reference/$script.py" "$@"
}
passed() {
    echo "$1=success" >> "$output"
}

integration windows-cmp16mi "$executables"
passed cmp16mi
integration windows-prefixed-nop "$executables"
passed prefixed_nop
integration windows-app-type "$executables"
passed app_type
reference amsg_exit verify-windows "$executables" "$observer" "$AMSG_OBSERVER_SHA256" \
    "$evidence/amsg-windows-observations.json"
passed amsg_exit
integration windows-bounded-call "$executables"
passed bounded_call
integration windows-guest-buffers "$executables"
passed guest_buffers
integration windows-tail-jump "$executables"
passed tail_jump
integration windows-critical-section "$executables"
passed critical_section
integration windows-dynamic-tls "$executables"
passed dynamic_tls
integration windows-matherr "$executables"
passed math_registration
# A writable parent stdin must never receive a guest fwrite.
probe=$evidence/stream-probe-stdin
: > "$probe"
reference crt_streams "$executables" "$evidence/stream-observations" 0<> "$probe"
test ! -s "$probe"
rm "$probe"
passed crt_streams
reference crt_vfprintf "$executables" "$evidence/stream-observations"
passed crt_vfprintf
reference virtual_protect "$executables"
passed virtual_protect
integration windows-startup "$fixtures"
passed startup
reference provider_pair "$executables" "$evidence/provider-pair"
passed provider_pair
