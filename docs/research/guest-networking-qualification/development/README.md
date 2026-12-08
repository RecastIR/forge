# Preserved prepublication development captures

The first local producer was committed as
`1b172af74789ebae9459282cc91e7dc7a5a56c0d` before the Windows/Darwin capture
workflow was published. Its local model and Linux portability receipts are
preserved byte-for-byte here, with the original Git objects in
`producer-1b172af.bundle`. The bundle requires the audited main baseline
`20b0d8d984ec8a35e253c034d59194d252bf93bb`.

These are **standalone development records**, not registered authoritative
qualification, not Windows/Darwin execution, and not final-source applicability.
Independent review subsequently strengthened the model/hosted binding and
corrected interpretation of a failed Windows overlapped result's untouched byte
count. No Windows or Darwin execution occurred at this local revision.

The authoritative inventory is separately limited to `../evidence/` and
`../captures.json`; no development record contributes to `--require-native`.
The development manifest binds these archived bytes without relabeling them.

Restore the exact original source history if needed:

```sh
git fetch docs/research/guest-networking-qualification/development/producer-1b172af.bundle \
  refs/heads/evidence/net1-local-producer-1b172af
```

The native API, logical model, development validation and final production CI
remain distinct evidence domains.
