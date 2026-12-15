"""Lower executable-driver assertions into a byte contract for the controlled twin.

Concrete addresses, tags and unasserted output portions used for unavailable
PEs/harnesses are simulation parameters, never historical measurements.
"""
import ast
import struct
import subprocess

from obligations import result
from origins import check, encode
from programs import pure


def inline(e, node):
    """Consume an inline exact status/stdout/stderr assertion at its actual site."""
    calls = sorted((n for n in ast.walk(node) if isinstance(n, ast.Call)
                    and e.line < n.lineno < e.line+6 and ast.unparse(n.func) == "self.assertEqual"
                    and ".returncode" in ast.unparse(n.args[0])), key=lambda n: n.lineno)
    if calls:
        lhs, rhs = calls[0].args[:2]
        if isinstance(lhs, ast.Tuple) and [getattr(x, "attr", "") for x in lhs.elts] == [
                "returncode", "stdout", "stderr"]:
            return pure(rhs, e.values)
    return None


def exact(triple):
    code, out, err = triple
    return result(code, out.encode() if isinstance(out, str) else out,
                  err.encode() if isinstance(err, str) else err)


def memory(address, access=1, reason=2):
    return f"forge: guest memory fault address={address:#x} access={access} reason={reason}\n".encode()


def bounded(e):
    v = e.values
    site, cell = 0x1100, 0x3000
    detail = b"forge: guest control fault\n"
    if e.line == 2705:
        root = v["root"]
        if v["walk"] == "single":
            site, cell = 0x1200, 0x3100
        if v["walk"] == "empty":
            site, cell = 0x1300, 0x3200
        positions = {"misaligned": (0x140003001, 6), "outside": (0x140003040, 5), "null_cursor": (0, 5),
                     "replace_end": (0x140003110, 5)}
        if root in positions:
            location, reason = positions[root]
            detail = memory(location, reason=reason)
    elif e.line == 2725:
        detail = memory(0x140003011, reason=6)
    elif e.line == 3044:
        detail = memory(0x140003000, 2, 3)
    elif e.line == 3081:
        site, cell = 0x1400, 0x3300
    elif e.line == 3096:
        if not v["fault"]:
            return result(v["code"])
        detail = f"forge: guest {v['fault']} fault\n".encode()
    elif e.line == 3116:
        if v["header"] == "mixed_table":
            site, cell = 0x1500, 0x3400
    elif e.line == 3183:
        target = v["target"]
        if target in ("terminal", "all_terminal", "shorten_mixed"):
            return result(42 if target == "shorten_mixed" else 57)
        if target == "tamper_scan":
            site, cell = 0x1300, 0x3200
        if target == "bad_nonvolatile":
            detail = b"forge: guest ABI fault\n"
    else:
        raise ValueError(e.line)
    return result(125, err=f"forge: bounded call RVA {site:#x} table RVA {cell:#x}\n".encode()+detail)


def header_result():
    # test_executable.header_result and executable-headers.s on an explicit
    # model layout. The actual PE and upper status bits are unavailable.
    dos = b"MZx\0"
    signatures = dos.index(0) + int.from_bytes(dos, "little") + int.from_bytes(b"PE\0\0", "little")
    return ((signatures ^ 0x40000000) + int.from_bytes(b".tex", "little")) & 0xffffffff


def harness(e, refs):
    v, line = e.values, e.line
    if line == 3293:
        return result(out=b"RBexit 3\n"*2, route="stdout-file")
    if line == 3749:
        return result(out=v["expected"][1] + f"exit {v['expected'][0]}\n".encode(), route="stdout-file")
    if line == 3859:
        slots = {"handler_a": 0x1000, "handler_b": 0x1100}
        values = [hex(v["base"]+slots[h]) if h else "0" for h in v["calls"]]
        output = [*(f"matherr {value}" for value in values), "exit 42", f"retained {values[-1]}"]
        return result(out=(("\n".join(output)+"\n")*2).encode())
    if line == 4102:
        return result(out=f"exit {0xcafe002a}\n".encode()*2, err=(v["BINARY"]+b"!")*2, route="stderr-file")
    if line == 4255:
        return result(out=f"entry {v['base']}\nexit 42\n".encode())
    if line in (4321, 4543):
        return result(out=b"exit 42\n"*2)
    if line == 4482:
        return result(out=f"BAAexit {0xcafe002a}\n".encode()*2, route="stdout-file")
    if line == 4732:
        return result(out=b"exit 9\nexit 4\n")
    if line == 4836:
        return result(out=b"exit 41\n"*2)
    if line == 4895:
        return result(out=f"exit {header_result()}\n".encode())
    if line == 4955:
        return result(out=("entry\n"+(v["expected"]+"\n")*2).encode())
    if line == 5149:
        records = v["LIFECYCLE_TRANSLATED"][v["fixture_id"]][2]
        return result(out=(v["expected"]+"\n").encode(), err=refs.records(records), route="stderr-file")
    raise ValueError(line)


def program(e, node, refs):
    v, line = e.values, e.line
    if line in (2705, 2725, 3044, 3081, 3096, 3116, 3183):
        return bounded(e)
    if line in (3293, 3749, 3859, 4102, 4255, 4321, 4482, 4543, 4732, 4836, 4895, 4955, 5149):
        return harness(e, refs)
    if line in (2742, 2888):
        return result(57) if v.get("target") == "terminal" else result(125, err=memory(1))
    if 3196 <= line <= 3336 or 3375 <= line <= 3486 and line != 3408:
        return refs.console(e)
    if line == 3349:
        return result(len(v["expected"]), v["expected"])
    if line == 3531:
        return result(42, refs.query_bytes(v["name"], v["markers"], v["base"]))
    if line == 3546:
        if v["displacement"] == 4088:
            return result(42, bytes(5*112))
        return result(125, bytes(4*112), b"unsupported guest memory query")
    if line == 3580:
        return result(42, refs.protect)
    if line == 3614:
        return result(125, err=memory(0x140003000, v["access"], 3))
    if line == 3689:
        faults = {"newmode": b"forge: unsupported MSVCRT __getmainargs new-handler mode\n",
                  "partial": memory(0xffffffff40002100), "uninitialized": memory(0x70000f84, 1, 4)}
        return result(125, err=faults[v["arg"]]) if v["arg"] in faults else result(42)
    if line in (3785, 3791):
        return result(42, bytes.fromhex("00 46 01 12 01 87 00 12 00 86"))
    if line == 3804:
        if v["mode"] in ("console", "gui"):
            return result(42, b"".join(struct.pack("<II", 700+i, 100+i) for i in range(0, 48, 8)))
        if v["expected"] is None:
            return refs.message(v["filename"], "pipe")
    if line in (3928, 3936, 3946, 3954, 3961):
        return refs.message(v["filename"], {3946: "file", 3954: "invalid", 3961: "broken-pipe"}.get(line, "pipe"))
    if line == 3987:
        return result(len(v["BINARY"]), **{"out" if v["stream"] == "stdout" else "err": v["BINARY"]})
    if line == 3992:
        return result(len(v["BINARY"]), route=v["stream"]+"-file", effects={"redirected.bin": v["BINARY"].hex()})
    if line == 4024:
        return result(125, err=memory(0x140003200) if v["name"] == "bad_buffer" else memory(0x70000fd8, 2, 4))
    if line == 4033:
        return result(109, route="broken", effects=dict(reader_closed=True))
    if line == 4044:
        return result(5, route=v["stream"]+"-readonly", effects=dict(bytes_written=0))
    if line == 4060:
        return result(112, route="stdout-file", effects=dict(file=v["BINARY"][:2].hex(), rlimit_fsize=2))
    if line == 4185:
        return exact(v["expected"])
    if line == 4287:
        return result()
    if line in (4366, 4497):
        return refs.termination(v["name"], "captured" if line == 4366 else "clear")
    if line == 4515:
        return result(41, route="stdout-closed")
    if line == 4759:
        faults = {"released": memory(0x20010), "protect_write": memory(0x140003000, 2, 3)}
        return result(v["code"], err=faults.get(v["name"], b""))
    if line == 4776:
        return result(125, err=memory(0x40003001))
    if line == 4819:
        return result(125, err=memory(v["base"] + v["target"]))
    if line == 4863:
        checksum = 0
        for byte in subprocess.list2cmdline([r"C:\guest original.exe", *v["args"]]).encode("ascii"):
            checksum = (checksum * 33 + byte) & 255
        return result(checksum)
    if line in (4899, 4903):
        return result(header_result() & 255)
    if line == 4933:
        return result(v["status"], err=f"forge: guest memory fault {v['detail']}\n".encode() if v["detail"] else b"")
    if line == 5130:
        return result(v["status"], v["stdout"], refs.records(v["records"]))
    triple = inline(e, node)
    check(isinstance(triple, tuple) and len(triple) == 3 and None not in triple, (line, triple))
    return exact(triple)


def refusal(e):
    line, v = e.line, e.values
    context, preserved, message = {}, None, ""
    code = "LIFT_UNSUPPORTED_CONTROL_FLOW"
    if line == 2817:
        context.update(instruction_rva="0x1104", revoked_branch_proofs=True)
    elif line == 2835:
        context.update(branch_proofs=[], calls=[dict(target_rva="0x1100")],
                       revoked_branch_proofs=[dict(reason="callback")] if v["root"] == "independent" else [])
    elif line == 2992:
        code, message = "LIFT_IMAGE_MEMORY", "invalid guest pointer table at 0x3000"
    elif line == 3018:
        code = "LIFT_UNSUPPORTED_PREFIX"
        context.update(instruction_rva="0x1010")
    elif line == 3022:
        code, message = "LIFT_IMAGE_MEMORY", "writable virtual limit"
        context.update(instruction_rva="0x1010")
    elif line == 3370:
        code, message = "LIFT_IMAGE_MEMORY", "CALL64m section .unused exceeds module limit"
    elif line == 3565:
        return result(1, err=b"exceeds writable virtual limit", effects={"published": False})
    elif line == 3583:
        message = "cannot recover leaf at 0x1000"
        context.update(entry_rva="0x1010", uncatalogued=["GetSystemInfo", "VirtualAlloc", "VirtualFree"])
    elif line == 3891:
        context.update(import_dll="msvcrt.dll", import_symbol="sqrt")
    elif line == 4205:
        code, preserved = v["code"], "previous output"
    elif line == 4353:
        code, message = v["code"], v["reason"]
    elif line == 4385:
        code = "LIFT_INVALID_CALL_TARGET"
        context.update(import_symbol="_onexit", termination_target_rva="0x1000")
    elif line == 4422:
        context.update(instruction_rva="0x100d", branch_target=0x1230)
    elif line == 4431:
        context.update(function_rva="0x1000", block_rva="0x1000", instruction_rva="0x1005",
                       caller_rva="0x1230", call_site_rva="0x1240", branch_target=0x1230, import_dll="msvcrt.dll",
                       import_symbol="_onexit", iat_slot_rva="0x2080", unresolved_calls=[
                           dict(caller_rva="0x1000", instruction_rva="0x1005", target_rva="0x1230")])
    elif line == 4442:
        return result(1, err=b"function 0x1000 calls 0x1230, import msvcrt.dll!_onexit at 0x1240",
                      effects={"published": False})
    elif line == 4462:
        code, message = "LIFT_INVALID_CALL_TARGET", "PE header"
    elif line == 4467:
        context.update(import_symbol="fopen")
    elif line == 4803:
        code, message, preserved = "LIFT_IMAGE_MEMORY", "module limit for immutable extent", "previous artifact"
    elif line == 5054:
        code, message = "NATIVE_ARTIFACT_INCOMPATIBLE", "missing native implementation-member observation"
        preserved = "bytes, mode and archive"
    elif line == 5073:
        code, message, preserved = "NATIVE_TOOL_UNAVAILABLE", str(v["broken"][v["index"]]), "previous output"
    elif line == 5082:
        code, preserved = "NATIVE_LINK_FAILED", "previous output"
    elif line == 5088:
        code, preserved = "OUTPUT_ALIAS", "PE"
    elif line == 5160:
        defines = v["fixture"]["defines"]
        if "THREADS" in defines:
            context.update(import_dll="KERNEL32.dll", import_symbol="GetCurrentThreadId")
        elif "DLL_HOST" in defines:
            context.update(import_dll="lifecycle-dll.dll", import_symbol="lifecycle_mark")
        else:
            context.update(import_dll="KERNEL32.dll", import_symbol="ExitThread")
    else:
        raise ValueError(line)
    diagnostic = dict(code=code, context=context, message=message)
    if line == 4353:
        diagnostic.update(stage="lifting", category="unsupported")
    return result(1, err=encode(diagnostic), effects=dict(preserved=preserved, published=False, leaks=[]))
