# Local replay and limits

## Independent checks

| Boundary | Result and evidence |
|---|---|
| Current candidate | Unchanged current.py reproduced 54 Python matches, 38 Go status discrepancies and the separate 14 lazy controls against its stored record. Candidate 40 selection controls, exact Make/CTest transport, 31 provisioning tests, module tests and vet passed. [Record](results/validation-reference.json) |
| Historical controls | In 00e7906 only, 53 frozen, 87 additional policy, 34 inventory/precedence, 14 lazy, three retained reports, 15 compiled policy and two inventory mutants and all 11 probes passed. No 57-name binary was substituted for the 54-name historical reader. |
| XML | [Frozen dispositions and supplemental controls](xml/checks.json) passed on all four adapters. Each also passed independent ordered direct stream comparison on all 54 cases, including emptiness and repetition. See [method](xml/README.md). |
| Current admission | [216 comparisons](results/parity.json) matched exact exit status, stdout, stderr and summary bytes against authenticated current expectations. Raw hashes identify each note and stderr. Stage file writes are enabled for these comparisons. CLI timing uses captured stderr and no summary environment variable. |
| Omission sensitivity | [16 compiled single omissions](results/controls.json) caused the mutated reader to accept an independently rejected input in every instance. The unmodified prototype rejected each corresponding input. These include streams, timing, membership, nonmandatory success, intervals, receipts, method summaries, fixture setup and lifts. These are representative, not exhaustive. |
| Lifetime and access | [17 controls](results/controls.json) passed. Launcher and disposable modules passed vet. All four workers passed race-enabled Go tests. Three 15-second, two-worker fuzz runs passed on the xmltext variant. They cover scanner, mandatory and lift behavior. No Darwin or native process sanitizer claim. [Staging results](results/validation-staging.json) |
| Integrated regressions | Process inventory 15, workspace 12, workspace reference 2, coverage 59 and qualification evidence 66 passed. Structural and historical qualification replay returned success. The 13 historical candidate drift failures remain [recorded upstream](https://github.com/RecastIR/forge/blob/3e7fca9a113c5dadccb4b7405dcc48244a5f7440/docs/research/tooling-architecture/junit-integration/reconciliation-results.json). No assertions were changed. [Integrated results](results/validation-integrated.json) |
| Formatting | Research Go formatting and diff whitespace passed. Normal make format-check failed before formatting because LLVM 23 was unavailable. make lint requires the unprovisioned lint preset. The standalone quality check with clang-format 23.1.5 passed. No production C++ changes. |

### Memory and resource safety

The session owner retains the trusted launch tuple and owns the private directory. The shared descriptor survives exec until exit. The independent writer control verified exclusion and release on interruption. Under the cooperating writer model a failed construction yields no published tuple. The controlled file tree must remain stable throughout each launch or batch. The reader owns parsed facts, copies transient stream bytes and releases the representation at operation end. No cross-operation XML storage. Peak RSS includes runtime overhead. CPU/heap profiles and Go race tests exercise offline analysis, not the live native test harness. The renderer returns failure on a summary write failure. The proof does not extend to a hostile filesystem, general cross-process retirement or concurrent source changes inside a batch.

## Reproduce

Use a clean disposable clone of the research head. Scripts write only their own new research observations, temporary roots and normal ignored build products. Save existing sample files before a repeat. Do not run multiple campaigns together. Use Linux amd64 with an explicit directory for each checkout. From the research clone root, after making the pinned Git objects available, run

```sh
export F="$PWD" M="$PWD/../main" C="$PWD/../candidate" H="$PWD/../historic"
export D=docs/research/tooling-architecture
export R="$F/$D/tool-r1"
git fetch origin 4229677841f8036888e3594e48a7541e592ee59c 266b3377029bb005b3edf36969c9b497425c5a00 \
  refs/pull/46/head:refs/r1/pr46 refs/pull/48/head:refs/r1/pr48 refs/pull/65/head:refs/r1/pr65
git worktree add --detach "$M" 8ad875fa00ec1c9030191f0a828325993e09a683
git worktree add --detach "$C" 3e7fca9a113c5dadccb4b7405dcc48244a5f7440
git worktree add --detach "$H" 00e7906d8ec7bc1a27661a16a4cc4ddbbdb7e6ec
```

Use CPython 3.12.14 as python and python3.12, Git, GNU Make, file, strace, CMake/CTest 4.5.1, Unicorn 2.1.4 for integrated tests and a C compiler for race tests. The official go1.27.4.linux-amd64.tar.gz passed SHA-256 7226736c2339719cda28fbf3a54d71aa63bcefe376e98cef00034268dab24840 before extraction. Set GO_ROOT to that private installation. The candidate verifies tree and driver pins before building. This host's /usr/bin/go was an unrelated program.

```sh
export PATH="$GO_ROOT/bin:$PATH" FORGE_CTEST_JUNIT_GO="$GO_ROOT/bin/go"
export GOENV=off GOWORK=off GOTOOLCHAIN=local GOFLAGS= PYTHONDONTWRITEBYTECODE=1
export GOPATH="$F/../gopath" GOCACHE="$F/../cache"
mkdir -p "$GOPATH" "$GOCACHE"
export GOPROXY=off
(cd "$C" && receipt=$(make --no-print-directory tools-ctest-junit) && \
  python3.12 -B "$D/junit-integration/current.py" --receipt "$receipt")
cd "$R"
# Explicit module acquisition only. Skip with an independently populated cache.
(cd xml && GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org go mod download all)
(cd xml && go mod verify)
python baseline.py
python builds.py
python campaign.py
python campaign.py trace
python inprocess.py
python repeat.py
python controls.py
python inventory.py
python compact.py
python summarize.py > observations.md
python validation.py staging
python validation.py reference
FORGE_STYLE_BASE=8ad875fa00ec1c9030191f0a828325993e09a683 python validation.py integrated
```

Use the [XML replay instructions](xml/README.md#reproduce) in a subshell for the separate two-scheduler parser campaign. The parent campaign uses the host's default Go scheduler. Only tracing requires permission to observe the local process tree. The [validation driver](validation.py) preserves each command, status and output tail and returns nonzero for any failed check including tooling availability. The standalone formatter command from the repository root is

```sh
FORGE_STYLE_BASE=8ad875fa00ec1c9030191f0a828325993e09a683 \
  cmake -DFORGE_RUNTIME_ONLY=ON -DACTION=format-check -P cmake/quality.cmake
```

## Unsuccessful observations retained

- The first fresh clone lacked the original CI.6c.3 producer. Its actual object and other retained heads were fetched before rerunning authenticity checks. The initial selection control lacked CMake and was repeated with the documented release.
- The first admission implementation rejected valid method records. Raw nested JSON order differed from sorted Python digests. Explicit deterministic ordering of raw objects fixed the observed mismatch. The first supplemental mutation changed an incidental string without provoking the expected rejection. Restricting edits to decoded process records made the adverse controls independent and observable.
- Automatic VCS stamping failed in a disposable workspace. Isolated discovery and compilation now use the reviewed no-stamping setting. Sandbox ptrace denial blocked the initial trace after timings had been saved. The trace-only repeat used the pinned checkout's normal build root for the filter and fresh temporary roots for build traces. The older trace parser later failed when an exec changed thread identity. Raw [launcher traces](results/images.json) retain the exact observations.
- The first inventory invocation ran Git from a subtree, enumerating only 81 entries. Repeating from the repository root restored complete trees. Empty TSV fields are marked with a dash. Prior XML normalization and memory accounting failures and the benchmark limitations are retained in the parser report.
