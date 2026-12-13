# Saved import controls

[Case records](../evidence/controls.json) · [Assembly](import.s) · [Runner](run.py) · [Investigation](../README.md)

These are opt-in characterizations of the integrated compiler. They require
no application files or Windows DLLs. On Apple Silicon, use Forge's provisioned
LLVM 23.1.5, Python 3.12 and Dev build. From the repository root, follow
[local setup](../validation.md#local-setup) through the Dev build, then run

```bash
N="$PWD/docs/research/application-workloads/a2-rec2b"
python3 -B "$N/controls/run.py" "$PWD/build/dev" >"$PWD/build/tmp/controls.json"
cmp "$N/evidence/controls.json" "$PWD/build/tmp/controls.json"
```

The runner reads the configured `fixtures` and `native_executable` commands
via CTest's JSON listing. No CTest is registered or run by the script. The
[fixture generator](../../../../../tests/fixtures/generate.py) scopes assembly
and linking inside its full generation pass. For these standalone variants
we use its configured llvm-dlltool, llvm-mc and lld-link directly, with
the same Windows target, zero timestamp, single linker thread and no SDK
libraries. The reference is [executable-import-register.s](../../../../../tests/fixtures/executable-import-register.s).
An import library supplies PE names and thunks only. The inspection helper may
report a missing local msvcrt.dll on stderr. The compiler's IAT validation
and service catalogue decide admission independently.

## How to read a case

Each case defines the space-separated assembly switches in its name. The
common entry allocates 72 bytes and sets last error to 42. Its default save
is a qword at caller RSP + 56. The exported `site` identifies the final
CALL independently of recovery. The runner checks the linked opcode, site
and exact diagnostic, verifies prior-output preservation on refusal, then
repeats CLI admission. For both guest bases it compares the opt-in trace
with the ordinary executable contract and checks the result of lifting.

`walk` gives decimal CALL RVA, distinct positions visited, bound, outcome
and the current tentative RIP slot RVA (zero when absent). A failed walk
may have seen a slot before finding a conflict. Only successful agreement
can pass that candidate to the binder. `deferred` records the original
import exception at the point where recovery retains it. The trace
includes repeated walks for guard revalidation. See [probe.cmake](../probe.cmake).

The `current` field is the production disposition. The `proposed` field is
a future requirement and never decides whether the run passes. A `reload`
result checks that recovery stopped at the intended CALL immediately after
a stack load. **It gives no credit for a deeper proof that never ran.**

## Results and promotion criteria

| Cases | Current observation | Required after resumption |
|---|---|---|
| `direct`, `direct split` | Complete graph, return 42. Both definitions agree at the join. | Keep admission and the live check. |
| `direct limit`, `direct exhausted` | 255 padding NOPs plus CALL consume 256 positions. Another NOP causes refusal at position 257. | Preserve the register limit. |
| `direct split different`, including `resumed` | Initial GetLastError candidate lost on the late SetLastError path. The helper must return to expose the resumed path. | Reject before publication. |
| `direct bad_slot` | Binder rejects a load one byte into a slot at the exact CALL. | Keep exact slot ownership checks. |
| `direct missing_binding` | The synthetic ordinary import reaches a structured msvcrt.dll!_stricmp rejection with its own slot. | Keep attributable refusal until binding is available. |
| `observe across`, `observe output` | Saving and reloading as data works. A returning GetLastError preserves the value. An eight-byte memcpy replaces it with SetLastError. Both compare against the expected value and use a fresh load for the last call. | Preserve checked memory and these distinct observations. |
| `saved`, `disjoint`, `across`, `split`, `split terminal` | Reload refusal. | Admit exact saves including an adjacent disjoint write, a proved returning import, compatible predecessors and a branch with no returning continuation. |
| `split bypass`, `split different`, `split resumed different` | Reload refusal before full join validation. | Reject missing initialization, differing imports and late conflicts. |
| `narrow`, `partial`, `overlap`, `shifted` | Reload refusal. | Reject a dword save, a one-byte clobber, a crossing dword and a changed RSP. A write that happens to leave equal bits still invalidates the fact. |
| `alias`, `guest`, `output` | Reload refusal. | Reject a write via a mutable pointer cell, an ordinary guest overwriting the caller's save, and an overlapping service output. |
| `outgoing`, `across shadow`, `across return_slot` | Reload refusal. | Exclude WriteFile's fifth argument, the home area and the hardware push range. The outgoing case is static only. |
| `exhausted` | Reload refusal after one position. | Charge the entire saved proof and reject exhaustion. |
| `saved missing_binding` | Reload refusal without an intervening call. | Prove the slot, then report its missing binding. Once bound, use an uncatalogued synthetic import for the same separation test. |
| `missing_binding unresolved` | The first CALL's missing binding is deferred. The second fails at the reload. | No preservation without an applicable effect contract. Reassess both sites with the qualified service. |

The [catalogue](../../../../../runtime/include/forge/service_signature.h)
defines GetLastError as a zero-argument U32 result that reads last error.
It has no guest output argument. SetLastError takes U32 and writes last
error. The memcpy contract preserves last error and writes the destination
extent given by its third argument. The data controls check both the
preserving and overwriting cases with the same final result of 42.

The five admitted images run through [verified_variants](../../../../../tests/integration/native_inputs.py)
and the configured native link inputs. The two values per base are baseline
and O2 exit codes. Each normal run must return 42 with both streams empty.
For `direct`, the runner changes only the first GetLastError address read
in the emitted IR to the already observed SetLastError address. The separate
guard still reads GetLastError. All four mutated runs must return 125, empty
stdout and exactly `forge: guest control fault` followed by a newline.
The negative control is applied before verification and optimization.

After the service and effect prerequisite is met, promote the applicable cases
to the existing recovery, import and executable suites in the resumed
A2.REC.2b change. Require correct final slot and block evidence on every
accepted path, stage-specific refusals, real saved-target execution and a
live mismatch after reload at both bases and optimization levels. Preserve
the observations here as the pre-change record.
