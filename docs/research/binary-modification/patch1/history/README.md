# Exact PATCH.1 producer and capture history

The connected GitHub publisher creates a new publication commit. Command-line
Git in the capture environment has no GitHub push credentials, so the validated
local commits are retained in this bounded bundle without rewriting their
identities, source, observations or historical receipt.

| Item | Identity |
| --- | --- |
| Bundle | [producer-capture.bundle](producer-capture.bundle), 90,733 bytes |
| Bundle SHA-256 | `11b32d9816b1e23202ea7d86a7af3e8d963f511401852dc3bab72d91c447e893` |
| Required existing baseline | `9860bc2bac5a7536ffa863abd8b00b4685ccf24b` |
| Advertised ref | `refs/heads/docs/patch1-transformation-contracts` |
| Advertised local tip | `e66ddc48dd773aada9eb22d9c6f51a10cf884433` |
| Original model producer | `85657905a3389ed2dc8065b59076968edd10f7a6` |
| Independently selected capture | `77327eff401cc129d09e692cc413d66849a65e80` |

Only the three local task commits above the baseline are bundled. The baseline
is a prerequisite, not copied history. The bundle lives outside the original
19-file evidence directory, whose inventory and bytes remain unchanged.

From a complete published checkout, import the exact objects under a separate
local ref; this does not replace the checked-out publication branch:

```sh
git bundle verify docs/research/binary-modification/patch1/history/producer-capture.bundle
git fetch --no-tags \
  ./docs/research/binary-modification/patch1/history/producer-capture.bundle \
  refs/heads/docs/patch1-transformation-contracts:refs/patch1/recorded-capture
python3 -B docs/research/binary-modification/patch1/verify_history.py \
  --history . \
  --producer 85657905a3389ed2dc8065b59076968edd10f7a6 \
  --capture 77327eff401cc129d09e692cc413d66849a65e80 \
  --evidence docs/research/binary-modification/patch1/evidence/linux-amd64-v1 \
  --applicability HEAD
```

A shallow checkout must first obtain the named baseline and its required history.
Missing original objects produce incomplete historical verification until the
bundle is imported. A GitHub publication commit is not relabeled as the original
producer or capture. Applicability compares the original producer's source scope
with the actual publication revision; historical integrity uses the original
objects. Import and replay execute no retained native artifact.

The [publication verification record](publication-verification.json) retains
an independent checkout of actual GitHub commit
`5297dc4eb040d81ee2a09046fdb8f9113fee1256`. Its tree exactly matched the reviewed
local tree. Before importing the published bundle, historical verification was
incomplete; after import it was valid, with unchanged source applicability and
all 170 Go test/subtest outcomes and 70 model cases retained. Raw command outputs
and the failed full-clone attempt followed by a successful sparse retry are
embedded in that separate record. The record was added after the verified
publication checkpoint and changes no original source or capture observation.
