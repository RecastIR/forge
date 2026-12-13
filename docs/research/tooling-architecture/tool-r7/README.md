# TOOL.R7 · Tracked CTest ownership

**Integration candidate only.** Python retains production authority. The build, sealed tooling session, direct children, guest retirement and independent verification have different owners.

## Decision

Use one post-build handoff on the normal Make test path. The trusted caller owns a private application checkout, a separate sealed checkout, an isolated configuration root and the job capability. Python acquires the original directory flock once, authenticates the managed request, and holds the lock while configuring and compiling. Go receives that open file description, observes the real CTest and Make results, and retains exclusion through evidence admission and publication. The private endpoint goes away when a separately reviewed build owner can retain this same exclusion and the complete outcome contract across configuration and compilation.

A new Go build owner delegating individual phases would have to reproduce Python's preset, cache, toolchain, provisioning and regeneration semantics or acquire a second lock. A child adapter inside Python could not observe the enclosing Make exit. Neither alternative warrants changing those responsibilities. Keep the [R6 fixture patch](../tool-r6/README.md) at its original revision for historical replay only.

## Review boundary

The common candidate at `356a63169d9c7c60c60078068fb8c69a6b99923c` has the accepted R6.1 tree. Reconciliation `34dcad2e1b13c1280f8babc14783b9f22aa2cb8a` merges `c2d0bf92e0e98f3f2ac95ba9e53e7fa93e548fc6` as its second parent. Tree `20983758a355bba956c40f2a319c7774cd523e41` includes 29 incoming A2.REC.2a paths with no overlapping tooling edits. Review R7 with `git diff 34dcad2e1b13c1280f8babc14783b9f22aa2cb8a...HEAD`.
