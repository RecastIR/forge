#!/bin/sh
# Job-owned entry point. Invoke a trusted copy from the detached checkout root.
set -eu
umask 077
unset TAR_OPTIONS GZIP CDPATH PERL5OPT PERL5LIB
export GIT_NO_REPLACE_OBJECTS=1
export PATH=/usr/bin:/bin:/usr/sbin:/sbin LC_ALL=C
fail() { echo "sealed-ctest: $*" >&2; exit 70; }
digest() {
    case "$(uname -s)" in
        Linux) line=$(sha256sum <"$1") ;;
        Darwin) line=$(shasum -a 256 <"$1") ;;
        *) fail "unsupported OS" ;;
    esac
    printf '%s\n' "${line%% *}"
}

case "${1-}" in
    establish|run|retire)
        [ "$#" -ge 3 ] || fail "expected operation JOB OWNER_SHA256"
        op=$1 job=$2 want=$3
        shift 3
        [ -f "$job/owner" ] && [ ! -L "$job/owner" ] &&
            [ "$(digest "$job/owner")" = "$want" ] || fail "owner identity"
        exec "$job/owner" "$op" "$job" "$want" "$@"
        ;;
    bootstrap) [ "$#" = 3 ] || fail "bootstrap REVISION ARCHIVE" ;;
    *) fail "expected bootstrap, establish, run or retire" ;;
esac

rev=$2 archive=$3
[ "$(git rev-parse HEAD)" = "$rev" ] && [ -f .git ] && [ ! -L .git ] &&
    [ "$(cat "$(git rev-parse --absolute-git-dir)/HEAD")" = "$rev" ] ||
    fail "expected detached linked worktree"
check_source() {
    status=$(git status --porcelain --untracked-files=all --ignored)
    [ -z "$status" ] || fail "unclean checkout"
    cmp "$0" tools/sealed-ctest.sh || fail "bootstrap drift"
}
check_source
[ ! -e "$(git rev-parse --absolute-git-dir)/locked" ] || fail "worktree already owned"
case "$(uname -s)" in
    Linux) os=linux ;;
    Darwin)
        os=darwin
        translated=$(sysctl -in sysctl.proc_translated)
        [ "${translated:-0}" = 0 ] || fail "Rosetta"
        ;;
    *) fail "unsupported OS" ;;
esac
case "$(uname -m)" in
    x86_64) arch=amd64 feature=GOAMD64=v1 machine=x86-64 ;;
    aarch64|arm64) arch=arm64 feature=GOARM64=v8.0 machine='(ARM )?(aarch64|arm64)' ;;
    *) fail "unsupported architecture" ;;
esac

# Fresh private installation only. Never execute the caller's installed Go.
job=$(mktemp -d /tmp/forge-ctest.XXXXXXXXXX)
job=$(cd "$job" && pwd -P)
# Until handoff, only this bootstrap owns the fresh private directory.
trap 'rm -rf "$job"' EXIT
trap 'exit 70' HUP INT TERM
git archive --format=tar "$rev" tools/ctest-session tools/internal/ctestsession \
    tools/sealed-ctest.sh tools/ctest-junit-go-distributions.json >"$job/bootstrap.tar"
mkdir "$job/src"
tar -xf "$job/bootstrap.tar" -C "$job/src"
src=$job/src/tools
# Only the reviewed entry supplies this minimal declaration. Never copy the
# worker's go.mod, go.sum or vendor tree into the private launcher build.
printf 'module github.com/RecastIR/forge/tools\n\ngo 1.27\n\ntoolchain go1.27.4\n' >"$src/go.mod"
compare_inputs() {
    cmp "$0" "$src/sealed-ctest.sh"
    [ "$(digest "$src/go.mod")" = 00dce77c503c5f5491bafab22e091259ef7a4ab4325ece373de92d04176b6e63 ] ||
        fail "bootstrap module"
    for dir in "$src/ctest-session" "$src/internal/ctestsession"; do
        unexpected=$(find "$dir" ! -path "$dir" \( ! -type f -o ! -name '*.go' \) -print)
        [ -z "$unexpected" ] || fail "unexpected bootstrap source"
    done
    cmp tools/ctest-junit-go-distributions.json "$src/ctest-junit-go-distributions.json"
    diff -r tools/ctest-session "$src/ctest-session"
    diff -r tools/internal/ctestsession "$src/internal/ctestsession"
}
compare_inputs
pin() {
    awk -F '"' -v target="$os/$arch" -v key="$1" '
        $2 == target { selected=1 }
        selected && $2 == key { print $4; exit }
        /}/ { selected=0 }
    ' "$src/ctest-junit-go-distributions.json"
}
[ "$(pin archive)" = "go1.27.4.$os-$arch.tar.gz" ] &&
    [ "$(digest "$archive")" = "$(pin archive_sha256)" ] || fail "official archive identity"
tar -xzf "$archive" -C "$job"
driver=$job/go/bin/go
[ "$(digest "$driver")" = "$(pin driver_sha256)" ] || fail "driver identity"
mkdir "$job/cache" "$job/tmp"
compiler() {
    env -i PATH="$PATH" LC_ALL=C GOENV=off GOFLAGS= GOTOOLCHAIN=local GOWORK=off \
        GOPROXY=off GOSUMDB=off CGO_ENABLED=0 GOOS="$os" GOARCH="$arch" "$feature" \
        GOROOT="$job/go" GOPATH=/dev/null GOMODCACHE=/dev/null GOCACHE="$job/cache" \
        GOTMPDIR="$job/tmp" "$driver" "$@"
}
(
    cd "$src"
    [ "$(compiler version)" = "go version go1.27.4 $os/$arch" ] || fail "version"
    closure=$(compiler list -deps -mod=readonly -trimpath -buildvcs=false -pgo=off \
        -f '{{if not .Standard}}{{.ImportPath}}{{end}}' ./ctest-session)
    [ "$closure" = 'github.com/RecastIR/forge/tools/internal/ctestsession
github.com/RecastIR/forge/tools/ctest-session' ] || fail "bootstrap closure"
    compiler build -mod=readonly -trimpath -buildvcs=false -pgo=off \
        -ldflags "-X main.revision=$rev" -o "$job/owner" ./ctest-session
    compiler version -m "$job/owner" >"$job/metadata"
    for field in go1.27.4 'github.com/RecastIR/forge/tools/ctest-session' 'CGO_ENABLED=0' \
        'GOOS='"$os" 'GOARCH='"$arch" "$feature" '-trimpath=true' '-compiler=gc' '-buildmode=exe'; do
        grep -Fq -- "$field" "$job/metadata" || fail "owner metadata: $field"
    done
    if grep -q '^[[:space:]]*dep[[:space:]]' "$job/metadata"; then fail "owner dependency"; fi
    case "$os/$arch" in
        linux/*) format="^ELF 64-bit .*executable, ($machine)" ;;
        darwin/amd64) format='^Mach-O 64-bit .*x86_64' ;;
        darwin/arm64) format='^Mach-O 64-bit .*arm64' ;;
    esac
    file -b "$job/owner" | grep -Eq "$format" || fail "owner target"
)
chmod 500 "$job/owner"
check_source
compare_inputs
owner=$(digest "$job/owner")
# Cooperating jobs reserve the linked tree. Git's lock does not prevent edits.
git worktree lock --reason "forge-ctest:$job" "$(pwd -P)"
trap - EXIT HUP INT TERM
printf '%s\n%s\n' "$job" "$owner"
