#!/bin/sh
set -eu

fail() {
    printf 'tools-shared-scalar: %s\n' "$*" >&2
    exit 1
}

# Resolve existing aliases and normalize missing components before creating anything.
physical_root() {
    remaining=$1
    resolved=/
    while [ -n "$remaining" ]; do
        component=${remaining%%/*}
        case "$remaining" in
            */*) remaining=${remaining#*/} ;;
            *) remaining= ;;
        esac
        case "$component" in
            ''|.) continue ;;
            ..)
                resolved=${resolved%/*}
                resolved=${resolved:-/}
                ;;
            *)
                candidate=${resolved%/}/$component
                if [ -L "$candidate" ]; then
                    resolved=$(CDPATH= cd -P -- "$candidate" && pwd -P) ||
                        fail "BUILD_ROOT contains an unusable directory link: $candidate"
                elif [ -e "$candidate" ] && [ ! -d "$candidate" ]; then
                    fail "BUILD_ROOT contains a file where a directory is required: $candidate"
                else
                    resolved=$candidate
                fi
                ;;
        esac
    done
    printf '%s\n' "$resolved"
}

check_build_root() {
    case "$build_root/" in
        */.[gG][iI][tT]/*) fail "BUILD_ROOT would write into Git metadata: $build_root" ;;
    esac
    ancestor=$repo
    while :; do
        if [ "$build_root" -ef "$ancestor" ]; then
            fail 'choose a BUILD_ROOT separate from the checkout and its ancestors'
        fi
        [ "$ancestor" = / ] && break
        ancestor=${ancestor%/*}
        ancestor=${ancestor:-/}
    done
    if [ -e "$build_root/.git" ]; then
        fail "BUILD_ROOT is itself a Git checkout: $build_root"
    fi

    # Compare directory identity so case aliases on Darwin cannot bypass the check.
    child=$build_root
    while [ "$child" != / ]; do
        # Keep this offline launcher independent of Python.
        for claim in .forge-ctest-managed .ctest-unsettled guest-process.active; do
            if [ -e "$child/$claim" ] || [ -L "$child/$claim" ]; then
                fail "Managed or unsettled build ($child/$claim). Preserve it and use a fresh BUILD_ROOT."
            fi
        done
        parent=${child%/*}
        parent=${parent:-/}
        if [ "$parent" -ef "$repo" ] || { [ -e "$parent/.git" ] &&
            env -i PATH="$PATH" git -C "$parent" rev-parse --show-toplevel >/dev/null 2>&1; }; then
            top=${child##*/}
            tracked=$(env -i PATH="$PATH" git -C "$parent" ls-files -- ":(icase,literal)$top")
            if [ -n "$tracked" ]; then
                fail "BUILD_ROOT would write into the tracked source tree: $build_root"
            fi
        fi
        child=$parent
    done
}

owned_directory() {
    if [ -L "$1" ] || { [ -e "$1" ] && [ ! -d "$1" ]; }; then
        fail "expected a build-owned directory at $1"
    fi
    mkdir -p -- "$1"
}

local_go() {
    env -i PATH="$PATH" LC_ALL=C GOTOOLCHAIN=local GOWORK=off GOENV=off \
        GOPROXY=off GOSUMDB=off GOFLAGS= GOCACHE="$go_cache" \
        GOOS="$target_os" GOARCH="$target_arch" CGO_ENABLED=0 go "$@"
}

check_destination() {
    if [ -L "$product" ] || { [ -e "$product" ] && [ ! -f "$product" ]; }; then
        fail "expected a regular shared-scalar executable at $product"
    fi
    if [ -f "$product" ]; then
        if [ ! -x "$product" ] || ! info=$(local_go version -m "$product") ||
            ! printf '%s\n' "$info" | awk -F '\t' -v command="$package" '
                $2 == "path" && $3 == command { found = 1 }
                END { exit !found }
            '; then
            fail "refusing to replace an unrelated file at $product; choose another BUILD_ROOT"
        fi
    fi
}

cleanup() {
    result=$?
    if [ -n "$staged" ] && ! rm -f -- "$staged"; then
        printf 'tools-shared-scalar: could not remove temporary output %s\n' "$staged" >&2
        if [ "$result" -eq 0 ]; then
            result=1
        fi
    fi
    exit "$result"
}

repo=$(CDPATH= cd -P -- "$(dirname -- "$0")/.." && pwd -P)
requested=${BUILD_ROOT:-build}
case "$requested" in
    /*) ;;
    *) requested=$repo/$requested ;;
esac
build_root=$(physical_root "$requested")
check_build_root

case "$(uname -s)" in
    Linux) target_os=linux ;;
    Darwin)
        target_os=darwin
        if [ "$(sysctl -in sysctl.proc_translated 2>/dev/null || :)" = 1 ]; then
            fail 'use a native terminal and Go installation instead of Rosetta'
        fi
        ;;
    *) fail 'the offline tool build supports Linux and Darwin hosts' ;;
esac
case "$(uname -m)" in
    x86_64|amd64) target_arch=amd64 ;;
    aarch64|arm64) target_arch=arm64 ;;
    *) fail 'the offline tool build supports amd64 and arm64 hosts' ;;
esac

cd -- "$repo/tools"
pin=$(awk '$1 == "toolchain" { count++; pin = $2 }
    END {
        if (count != 1 || pin !~ /^go[0-9]+\.[0-9]+\.[0-9]+$/) exit 1
        print pin
    }' go.mod) || fail 'expected an exact toolchain pin in tools/go.mod'
host=$target_os/$target_arch
tool_dir=$build_root/tools
bin_dir=$tool_dir/bin
go_cache=$tool_dir/cache/$pin-$target_os-$target_arch
product=$bin_dir/shared-scalar
module=github.com/RecastIR/forge/tools
package=$module/shared-scalar
version=$(local_go version) || fail "install $pin for $host and put its bin directory first on PATH"
if [ "$version" != "go version $pin $host" ]; then
    fail "need local $pin for $host, found '$version'; put the pinned Go bin directory first on PATH"
fi

for directory in "$build_root" "$tool_dir" "$bin_dir" "$tool_dir/cache" "$go_cache"; do
    owned_directory "$directory"
done

check_destination
staged=
trap cleanup 0
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
staged=$(mktemp "$bin_dir/.shared-scalar.XXXXXXXX")
local_go build -mod=readonly -trimpath -buildvcs=false -o "$staged" ./shared-scalar

if [ -L "$staged" ] || [ ! -f "$staged" ] || [ ! -x "$staged" ]; then
    fail 'Go did not produce a regular executable'
fi
kind=$(LC_ALL=C file -b -- "$staged")
case "$host:$kind" in
    linux/amd64:ELF\ 64-bit\ *executable*,\ x86-64,*|linux/arm64:ELF\ 64-bit\ *executable*,\ ARM\ aarch64,*|\
    darwin/amd64:Mach-O\ 64-bit\ *executable*x86_64*|darwin/arm64:Mach-O\ 64-bit\ *executable*arm64*) ;;
    *) fail "Go output has the wrong executable format or architecture for $host: $kind" ;;
esac
info=$(local_go version -m "$staged") || fail "could not read Go build information for $package"
if ! printf '%s\n' "$info" | awk -F '\t' -v pin="$pin" -v command="$package" -v module="$module" \
    -v os="$target_os" -v arch="$target_arch" '
        NR == 1 && substr($0, length($0) - length(pin) - 1) == ": " pin { version = 1 }
        $2 == "path" && $3 == command { path = 1 }
        $2 == "mod" && $3 == module { module_path = 1 }
        $2 == "build" && $3 == "GOOS=" os { target_os = 1 }
        $2 == "build" && $3 == "GOARCH=" arch { target_arch = 1 }
        $2 == "build" && $3 == "CGO_ENABLED=0" { cgo_off = 1 }
        END { exit !(version && path && module_path && target_os && target_arch && cgo_off) }
    '; then
    fail "Go output does not identify $package built with $pin for $host"
fi

check_destination
mv -f -- "$staged" "$product"
staged=
printf 'Built %s\n' "$product"
