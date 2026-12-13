set -eu
cd "$B"
test "$(git rev-parse HEAD)" = "$WORKER_REV"
f=$O/checks
go -C tools build -mod=vendor -buildvcs=false ./...
go -C tools test -mod=vendor -buildvcs=false -count=1 -v -p 2 ./... > "$f/go.log" 2>&1
go -C tools vet -mod=vendor -buildvcs=false ./...
test -z "$(git ls-files 'tools/*.go' ':!tools/vendor/' | xargs gofmt -l)"
CGO_ENABLED=1 GORACE=atexit_sleep_ms=0 go -C tools test -race -mod=vendor -buildvcs=false -count=1 -v -p 2 ./... > "$f/race.log" 2>&1
go -C tools/compilation-units test -mod=readonly -count=1 -v -run '^TestTerminal' . > "$f/focused.log" 2>&1
go -C tools/compilation-units test -mod=readonly -run '^$' -fuzz '^FuzzRetirementReplay$' -fuzztime=15s -parallel=2 . > "$f/fuzz.log" 2>&1
go -C tools test -mod=vendor -buildvcs=false -run '^$' -fuzz '^FuzzReceipt$' -fuzztime=15s -parallel=2 ./internal/ctestsession > "$f/fuzz-receipt.log" 2>&1
mkdir -p build/tmp
python3.12 -B "$DOC/retirement/omissions.py" > "$f/original-omissions.json"
go run "$DOC/retirement-f1/omissions/main.go" > "$f/omissions.json"
GOOS=linux GOARCH=arm64 go -C tools/compilation-units test -mod=readonly -c -o "$O/owner-linux.test" .
GOOS=linux GOARCH=arm64 go -C tools/compilation-units build -mod=readonly -o "$O/linux-runner" .
shasum -a 256 "$O/owner-linux.test" "$O/linux-runner"
image=sha256:10e4e5c703ae64f9436e671f066cbd14bafc78b668f2ccc74d7ca2a24a2aa9f4
docker run --rm --init --platform=linux/arm64 --network=none --pull=never --read-only --tmpfs /tmp:rw,exec,nosuid,nodev --mount type=bind,src="$PWD",dst=/checkout,readonly --mount type=bind,src="$O/owner-linux.test",dst=/owner.test,readonly -e GOMAXPROCS=2 -w /checkout/tools/compilation-units "$image" /owner.test -test.v -test.timeout=90s -test.run '^Test(Terminal|RunReleases|Observe|Owner|InstrumentedRetirement|RemainingDescendant|PositiveCommand|UnexpectedFailures|ExpectedRejection|Timeout|InputsAre|GeneratedArtifact|ExpectedInventory|FailFast|InterruptedCommand|OfflineHistorical|OfflineProcess|OfflineInventory)' > "$f/linux.log" 2>&1
tail -2 "$f/linux.log"
