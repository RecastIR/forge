#!/bin/bash
# Reuse the focus objects from the corresponding source and profile.
set -euo pipefail
umask 077
ulimit -c 0
for mode in "$@"; do
    for side in reference candidate; do (
        extra=()
        if [[ "$side" = reference ]]; then
            cd "$B/source"
            D="$B/$mode"
        else
            cd "$R"
            D="$T/$mode"
            extra=(-DCHECKED_CALL_OBSERVER)
        fi
        export TMPDIR="$D/tmp"
        sed -n '/^core=(/,/^objs=()/p; /^libs=(/,+1p' "$T/focus.bash" > "$D/cost-flags.bash"
        source "$D/cost-flags.bash"
        for unit in "${core[@]}" "${ir[@]}"; do objs+=("$D/obj/${unit##*/}.o"); done
        "$CXX" "${flags[@]}" "${san[@]}" ${extra[@]+"${extra[@]}"} -c "$X/measure.cpp" -o "$D/measure.o"
        sed -n '/^"\$CXX" -arch arm64/,$p' "$T/focus.bash" |
            sed 's|/obj/contract\.o|/measure.o|;s|/out/contract|/out/measure|' > "$D/link-cost.bash"
        source "$D/link-cost.bash"
    ); done
done
