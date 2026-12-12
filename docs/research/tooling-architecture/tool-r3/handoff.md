# TOOL.R2 dependency boundary and R4 handoff

[Lifecycle contract](README.md) · [Accepted decisions](../tool-r1/decisions.md) · [Discovery](../../../../tools/internal/ctestsession/inputs.go) · [Fixture](../../../../tools/internal/ctestsession/inputs_test.go)

R2 and R3 share `codex/tool-r2-r3-base` at `5dd4d5718283af9f5621ff8b6ad5a69cc523ca77`. Neither implementation should depend on the other branch. R3 makes no parser, XML diagnostic, module declaration, v2 discovery or gate change.

## Inputs and settings

The job uses an official native Go 1.27.4 archive from the existing four-platform pins. Require native host and target equality, Linux or Darwin, amd64 with GOAMD64=v1 or arm64 with GOARM64=v8.0, and reject Rosetta. Compilation runs with an explicit environment, local toolchain, GOENV and GOWORK off, empty GOFLAGS, CGO disabled, proxies and checksum network access off, unavailable GOPATH and module cache, and private GOCACHE and GOTMPDIR. Only the bootstrap selects an installation. It cannot download or select another compiler.

R3 pins the exact dependency-free tools module text, rejects a go.sum or vendor inputs and passes `-mod=readonly -trimpath -buildvcs=false` to worker construction. The owner build additionally disables PGO and links the approved revision. Worker discovery accounts for the automatic main-package default.pgo. The trusted installation covers standard-library sources, generated compiler support and assembly. The receipt stores a digest of the ordered standard-package input descriptions for each closure. Reproduce it with the same driver, target, flags and distribution. Local packages must resolve physically inside the module. Bind all selected Go files and embed matches to their source hashes and reject active assembly, prebuilt objects, cgo and other non-Go compilation inputs throughout the nonstandard closure.

Discovery runs before and after the build. Both snapshots must agree with independent membership and content scans. Preserve exact selections.json bytes, the canonical selection pin, loader parity controls and the independent staged probe. Changing the canonical file or hash requires separate selection review. Preserve current nonstandard assembly rejection even when a file is present in a reviewed manifest. Build-excluded assembly may be present in a newly established closure. Later addition still invalidates the old session.

## One reviewed exception

The only candidate exception is `github.com/go-xml-experiment/xml/xmltext` at upstream revision `5b6beafd8ca94efda9d0e4961792d42877fc7c71`. R3's production review argument is nil. The bounded fixture uses an unrelated synthetic module, target-specific compiler discovery and independent hashes. It grants no authority to a runtime manifest.

R2 should supply the following review material for joint verification.

| Review input | Required evidence |
|---|---|
| Module, Version, Revision | Exact parent module and version corresponding to the reviewed commit. Include upstream source and license review. |
| ModuleSHA, Sum, ModSum | SHA-256 of the complete tools/go.mod and independently verified Go h1 checksums for the module and its go.mod. The fixture checks the exact two go.sum lines. |
| Vendor | Sorted repository-relative path to lowercase SHA-256 for every file under tools/vendor, including modules.txt, licensing, embeds and inactive platform files. Reconstruct the offline vendor tree from the verified archive and compare every byte. |
| Target, Packages | One native GOOS/GOARCH and the sorted exact external import closure actually selected there. Reject extras, replacements, missing packages and unsupported code shapes. A second external module needs another decision. |
| Build manifest | For both owner and worker, record package-to-source paths, standard closure digest, all selected file hashes through the source map, embed matches and profile input. Preserve the verified driver, archive, tree, flags and architecture settings. |

In separately authorized R4, review the actual R2 pin and vendor reproducibility first. Wire a single reviewed policy into both worker discoveries, use `-mod=vendor` consistently for worker discovery and build, verify linked Go dependency metadata against exactly that review and bind its digest and source closure in a reviewed receipt version. Keep the bootstrap owner dependency-free, with an independently reviewed module declaration. R3 currently rejects linked third-party metadata. Exercise actual added, removed, changed, target-specific and transitive inputs, the diagnostic contract and the complete resource campaign on the integrated revision.

## Combined revision validation

The [R3 acceptance](README.md#maintainer-acceptance) covers the standard-library witness. R4 must establish exact provenance for the actual xmltext dependency closure, use the same offline module mode for discovery and compilation, and verify the linked executable's dependency metadata against the reviewed closure.

On the exact combined R2/R3 revision, establish fresh sessions and rerun all applicable [lifecycle and omission controls](validation.md#what-the-controls-establish), including compiler and cache removal, source and dependency drift, publication failure, concurrent execution, interruption and retirement. Retain the separate historical replays at their original revisions.

Complete the [outstanding native platform checks](validation.md#platform-limits-and-unsuccessful-observations) on Darwin arm64 and amd64. Cover installation provenance and costs, Rosetta rejection, physical paths and ownership, native executable format, lock inheritance through exec, interruption, concurrency and retirement. Cross-builds and Linux observations cannot discharge these obligations. Hosted capacity requires separate authorization.

## Publication and consumption interface

The owner issues a 32-hex session ID and lowercase SHA-256 over exact canonical receipt bytes. The trusted caller also holds the job path and authenticated owner SHA-256. All fields are required. Go JSON v2 rejects duplicate and unknown names. A deterministic round trip rejects missing, noncanonical or null substitutions. The receipt is private to this job and schema, separate from v2.

| Field group | Meaning |
|---|---|
| Schema, Session, Job, Directory, Lock | Schema 1, explicit publication name, absolute owner root, owner digest, expected revision, directory and stable lock identities with UID, device and inode |
| Source, Selection | Physical root and administration identity, detached revision, sorted path/byte map with empty values for directory membership, canonical selection SHA-256 |
| Version, Release, Host, Target, Flags, BootstrapFlags | Exact compiler pin, archive, archive/tree/driver digests, host and target, ordered build arguments including owner revision injection |
| Owner, Worker | Package, independently measured SHA-256, file identity and inspected build settings |
| Bootstrap, Compilation | Package file lists plus standard-library discovery digest, respectively for launcher and worker |

Supply this capability to the [protected operation](README.md#job-protocol). Never accept a receipt discovered by directory traversal. Do not transfer executable bytes across jobs. Preserve reader CLI output and status, keep inventory access operation-local and retire only after all readers finish. R4 must recalculate the prospective qualification projection on the combined binary, source and external configuration. The actual parser adoption, native process retirement, producer admission, independent references and aggregate qualification each remain separate review obligations.
