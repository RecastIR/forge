"""Passive native entry/return observation for the existing managed-process suite.

Instrument each *already selected* baseline/O2 module, then verify without another
optimization pipeline. Inlined guest bodies consequently have no invented frame.
The ordinary module is also executed with identical inputs and retained-effect
assertions. This observer has no terminal branches, cleanup, or guest-state writes.
"""

import re


DEFINITION = re.compile(r"^define .*?\b(i1|void) @(forge_[\w.]+)\((.*)\).*$")
RETURN = re.compile(r"^  ret (?:i1 (true|false|%[-\w.]+)|(void))(?:\s*;.*)?$")
DECLARATIONS = ("\ndeclare void @probe_native_enter(ptr, i64)\n"
                "declare void @probe_native_return(ptr, i64, i32)\n")


def _without_initializes(line):
    """An entry observer reads storage before initialization; drop that summary."""
    while "initializes(" in line:
        start = line.index("initializes(")
        end, depth = start + len("initializes"), 0
        for end in range(end, len(line)):
            depth += (line[end] == "(") - (line[end] == ")")
            if depth == 0:
                break
        else:
            raise ValueError("unbalanced LLVM initializes attribute")
        line = line[:start] + line[end + 1:]
    return line


def native_returns(ir):
    """Return observed IR and {body ID: original function name} for this module.

    Selection includes the generated root, surviving guest bodies, initializer
    thunks and the admitted initializer dispatcher. It deliberately excludes the
    image resolver and public artifact getter. Unknown return/attribute forms fail
    closed instead of producing a partial trace. musttail requires a separately
    designed transfer observer and is outside these fixtures.
    """
    if "@probe_native_" in ir or "%exec.retirement." in ir:
        raise ValueError("module already uses the native observation namespace")
    output, bodies = [], {}
    current = None
    for original in ir.splitlines():
        line = original
        definition = DEFINITION.match(_without_initializes(line))
        if definition:
            result_type, name, arguments = definition.groups()
            selected = (name == "forge_process_entry" or name.startswith("forge_guest_") or
                        name.startswith("forge_initterm_"))
            if selected:
                if current is not None:
                    raise ValueError("nested LLVM function definition")
                guest_body = bool(re.fullmatch(r"forge_guest_[0-9a-f]+", name))
                if result_type != ("i1" if guest_body else "void"):
                    raise ValueError(f"unreviewed return type for {name}")
                # The selected fixtures currently have no function attribute group.
                # Extending this contract requires reviewing summaries for the hooks.
                line = _without_initializes(line)
                close = line.index(")", line.index(f"@{name}("))
                if line[close + 1:].strip() not in ("{", "unnamed_addr {", "local_unnamed_addr {"):
                    raise ValueError(f"unreviewed function attributes on {name}")
                argument = re.match(r"ptr\s+(%[-\w.]+)(?:,|$)", arguments.strip())
                if not argument:
                    raise ValueError(f"unreviewed execution parameter on {name}")
                body = len(bodies) + 1
                bodies[body] = name
                current = [body, argument[1], result_type, False, 0]
        if current is not None:
            body, context, result_type, entered, returns = current
            if "musttail " in line:
                raise ValueError("musttail transfers need a distinct observation contract")
            if not entered and re.match(r"^[-\w.]+:", line):
                output.append(line)
                output.append(f"  call void @probe_native_enter(ptr {context}, i64 {body})")
                current[3] = True
                continue
            returned = RETURN.match(line)
            if returned:
                value, is_void = returned.groups()
                if bool(is_void) != (result_type == "void"):
                    raise ValueError("return type disagrees with selected function")
                if is_void:
                    normal = "2"  # No ordinary guest-return bit at a void boundary.
                elif value in ("true", "false"):
                    normal = "1" if value == "true" else "0"
                else:
                    normal = f"%exec.retirement.{returns}"
                    output.append(f"  {normal} = zext i1 {value} to i32")
                output.append(f"  call void @probe_native_return(ptr {context}, i64 {body}, "
                              f"i32 {normal})")
                current[4] += 1
            elif line.lstrip().startswith("ret "):
                raise ValueError(f"unreviewed native return: {line}")
            if line == "}":
                if not current[3] or not current[4]:
                    raise ValueError("selected function has no observed entry/return")
                current = None
        output.append(line)
    if current is not None or "forge_process_entry" not in bodies.values():
        raise ValueError("incomplete managed module")
    observed = "\n".join(output) + "\n" + DECLARATIONS
    # Prove the observer edit itself adds only hooks/conversions and removes the
    # initializes summary. Every original instruction and terminator is retained.
    stripped = "\n".join(line for line in output
                         if "call void @probe_native_" not in line and
                         not re.match(r"  %exec\.retirement\.\d+ = zext i1 ", line))
    expected = "\n".join(_without_initializes(line) if DEFINITION.match(
        _without_initializes(line)) and any(f"@{name}(" in line for name in bodies.values())
                         else line for line in ir.splitlines())
    if stripped != expected:
        raise ValueError("observation changed original LLVM instructions")
    return observed, bodies


def validate_trace(events, bodies, expected_result, *, traced):
    """Replay actual admissions/returns; reject missing, duplicate or stale events."""
    if not events or events[0]["event"] != "admitted" or events[-1]["event"] != "retired":
        raise ValueError("trace must begin at admission and end after retirement")
    identity = events[0]["execution"], events[0]["invocation"]
    if identity[0] <= 0 or identity[1] <= 0:
        raise ValueError("missing execution/admission identity")
    stack, admitted, returned = [], set(), set()
    sealed, boundary, maximum = False, False, 0
    root = next((body for body, name in bodies.items() if name == "forge_process_entry"), None)
    if traced and root is None:
        raise ValueError("missing managed entry identity")
    for event in events[1:-1]:
        if (event["execution"], event["invocation"]) != identity or boundary:
            raise ValueError("stale identity or execution after native boundary return")
        kind = event["event"]
        if kind == "enter":
            frame = event["activation"]
            if (not traced or sealed or frame <= 0 or frame in admitted or event["body"] not in bodies or
                    event["parent"] != (stack[-1][0] if stack else 0)):
                raise ValueError("invalid native admission")
            if not stack and (admitted or event["body"] != root):
                raise ValueError("managed entry must enclose every native activation")
            admitted.add(frame)
            stack.append((frame, event["body"]))
            maximum = max(maximum, len(stack))
        elif kind == "return":
            frame = event["activation"]
            if not stack or stack.pop() != (frame, event["body"]) or frame in returned:
                raise ValueError("missing, duplicate or out-of-order native return")
            returned.add(frame)
            if event["normal"] not in (0, 1, 2) or (sealed and event["result"] != expected_result):
                raise ValueError("invalid return discriminator or lost terminal outcome")
            guest_body = bool(re.fullmatch(r"forge_guest_[0-9a-f]+", bodies[event["body"]]))
            if (event["normal"] == 2) == guest_body:
                raise ValueError("return discriminator disagrees with native function type")
            if event["result"][0]:
                if event["result"] != expected_result:
                    raise ValueError("original terminal outcome was replaced")
                sealed = True
            if event["normal"] == 0 and not event["result"][0]:
                raise ValueError("failed guest return without a terminal outcome")
            if event["normal"] == 1 and event["result"][0]:
                raise ValueError("ordinary guest return after a terminal outcome")
        elif kind == "boundary":
            if stack or admitted != returned or event["result"] != expected_result:
                raise ValueError("native entry returned with incomplete retirement/outcome")
            boundary = True
        else:
            raise ValueError(f"unexpected lifecycle event {kind}")
    final = events[-1]
    if ((final["execution"], final["invocation"]) != identity or not boundary or
            (traced and not admitted) or final["result"] != expected_result or
            final["entered"] != len(admitted) or final["returned"] != len(returned) or
            final["depth"] != maximum or
            any(final[key] != 0 for key in ("active", "routing", "callback", "stacks"))):
        raise ValueError("incomplete terminal retirement")
    return final
