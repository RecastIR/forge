# Independently bound producers

The [frozen inputs](baseline.txt) and [candidate reconstruction](evidence/impact.json) are separate from producer output. [impact.py](impact.py) restores the 28 Q2a maps, verifies the Q2a.1 deltas and adds Q4a's seven package files and guarded directory. All 28 hashes, the prospective map and the Q4a tools tree must match the integrated base. The candidate check requires a clean tools directory, exact changed paths, committed preimages and replacement bytes. No live worker or archived executable is used as a verifier.

## BUILD

The producer and trusted reader include `tools/go.mod`, all immediate Go files under `tools/compilation-units`, `tools/internal/research`, `tools/internal/reservedwait` and its `testkit` directory, plus the four compilation-unit LLVM files. Include tests and both platforms even when inactive. The supported shapes and coupled native v5 and runner-build v3 remain unchanged. The source digest, revision, tree, linked flags, retained runner and build manifest still distinguish producers.

[provenance.go](../../../../tools/compilation-units/provenance.go) now checks the paths in the producing Git tree in both directions in addition to the trusted checkout, input snapshots and each committed blob. The same omission in two local copies can otherwise survive per-file comparison. Git replacement objects are disabled for these checks.

The independent selector uses directory and suffix rules over the Git tree and hashes each blob. It sorts paths and hashes UTF-8 path, NUL, lowercase SHA-256 and LF per entry. It compares that map and digest with [the actual Go snapshot](evidence/snapshot.json) from an injected capture. BUILD digest `f38abef4a3a186b4ff3ba3091547c85fda7cb302fecd79ca130ef6e6110f1dc5`. A private copy with only the selected inputs supports read-only offline dependency listing for both ARM64 targets. The 15 project files per target include only one platform observer and no test support.

## R7

[Guarded checkout](../../../../tools/internal/ctestsession/source.go) already binds all of tools, directory membership, tracked bytes and the extra contract and handoff records. The application projection excludes those extra records and directories. The independently reconstructed application SHA-256 is `3aa41fcca027099f1d03e964df78dcc0ce0bdbb213426f4518393c66a8cabbaa`. The staged launcher has a synthetic dependency-free module. Its own code changes through the [compiler selector](../../../../tools/internal/ctestsession/inputs.go). It does not import the shared package.

The worker now requires seven local packages plus the existing reviewed vendor set. Its compiler inputs must be bound in the authenticated tree. For the new package the active Go files must be observe.go, the target's observe_darwin.go or observe_linux.go and owner.go. Unexpected assembly or embed files still fail selection. The new CTest adapter is selected through cteststage. The canonical embedded selections, process inventory, dependency review, vendor tree, distribution pins, target checks, linked metadata and launcher/worker authentication paths remain in force. Rebuilding changes the expected producer identities. No binary identity or distribution qualification is inferred from source evidence alone.

Cross-target offline `go list` independently verifies project, vendor and embedded file membership for four worker targets, plus Darwin ARM64 bootstrap. It does not run the staged launcher. The [source mutations](evidence/impact.json) remove and replace each shared input and add an unapproved file per map. All 61 recomputed proposals fail the independent comparison against the trusted selection. Injected Go controls test committed inventory, worker selection, source digest sensitivity and artifact integrity separately. A sealed producer still requires end-to-end verification.

## Generation boundaries

[history.py](history.py) and [results](evidence/history.json) reopen the three frozen archives without extracting or executing members. The archive hashes also cover adjacent development and validation material. The reader compares recorded source maps to Git objects, two sets of captured bytes, retained file maps, command order, terminal samples, preparation, executable hashes, flags and the original blocked verdicts. V.1 used 29 inputs and v4/v2. V.1a and V.2 each used 30 and v5/v3 at different commits. The V.2 sealed record is checked at its own revision, including its bootstrap, 54 worker inputs and official distribution. Eight R7 inventory files retain the 89/89/88/7 counts in both modes.

These are independent consistency checks on immutable data. They do not rerun old readers, certify compiler behavior, authorize a schema upgrade or replace earlier historical decisions. A Q3b producer cannot adopt an older pin merely by matching its schema.
