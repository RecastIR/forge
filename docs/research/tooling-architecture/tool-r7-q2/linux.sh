#!/bin/sh
set -eu
image=sha256:7dd1a6bbb87704066bcc2b7dfdbe047334e205685bf35d1e76dcec8488a4a5aa
docker run --init --rm --pull=never --platform=linux/arm64 --network=none --read-only --cap-drop=ALL \
    --tmpfs /tmp:rw,exec,nosuid,nodev -v "$PWD:/checkout:ro" -w /checkout "$image" \
    python -B docs/research/tooling-architecture/tool-r7-q2/linux.py --fixture-only
