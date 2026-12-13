set -eu
image=sha256:10e4e5c703ae64f9436e671f066cbd14bafc78b668f2ccc74d7ca2a24a2aa9f4
for gen in v3 v4; do
 rc=0
 docker run --rm --init --platform=linux/arm64 --network=none --pull=never --read-only --tmpfs /tmp --mount type=bind,src="$O/linux-runner",dst=/review/reader,readonly --mount type=bind,src="$O/$gen",dst=/review/source,readonly "$image" /review/reader -root /review/source/capture/producer/inputs -verify /review/source/capture > "$O/checks/$gen-linux.json" || rc=$?
 test "$rc" = 2
 jq -e '.native_qualified==false and .status=="blocked"' "$O/checks/$gen-linux.json"
done
