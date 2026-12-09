"""Passive native entry/return observation for the existing managed-process suite.

Instrument each *already selected* baseline/O2 module, then verify without another
optimization pipeline. Inlined guest bodies consequently have no invented frame.
The ordinary module is also executed with identical inputs and retained-effect
assertions. This observer has no terminal branches, cleanup, or guest-state writes.
"""

import re


DEFINITION = re.compile(r"^define .*?\b(i1|void) @(forge_[\w.]+)\((.*)\).*$")
FUNCTION = re.compile(r"^define .*?@([\w.]+)\(")
RETURN = re.compile(r"^  ret (?:i1 (true|false|%[-\w.]+)|(void))(?:\s*;.*)?$")
DECLARATIONS = ("\ndeclare void @probe_native_enter(ptr, i64, i64)\n"
                "declare void @probe_native_return(ptr, i64, i32)\n")
PENDING = [0] * 7
SCENARIO_SCHEMA = "forge.execution-retirement-scenario.v3"

# These roles come from executable-execution-retirement.s, independently of the
# generated call graph and the observed trace. PE exports bind them to guest RVAs.
SCENARIOS = {
    "direct": ("direct", "direct_b", "scalar_c"),
    "before_call": ("before_call", "direct_b", "scalar_c"),
    "indirect": ("indirect", "indirect_b", "scalar_c"),
    "runtime": ("runtime", "runtime_b", "runtime_c"),
    "runtime_then_fault": ("runtime_then_fault", "runtime_then_fault_b", "runtime_then_fault_c"),
    "callback": ("callback", "callback_b", "scalar_c", "later_initializer"),
    "repeat": ("repeat", "repeat_b", "repeat_c"),
    "repeat_down": ("repeat_down", "repeat_down_b", "repeat_down_c"),
    "exit_root": ("exit_root", "exit_b", "exit_c"),
}


def _selected(name):
    return name == "forge_process_entry" or name.startswith(("forge_guest_", "forge_initterm_"))


def _body_kind(name):
    if name == "forge_process_entry":
        return "entry"
    if re.fullmatch(r"forge_guest_[0-9a-f]+", name):
        return "guest"
    if re.fullmatch(r"forge_guest_[0-9a-f]+_initializer", name):
        return "initializer"
    if re.fullmatch(r"forge_initterm_[0-9a-f]+", name):
        return "dispatcher"
    raise ValueError(f"unreviewed translated body identity {name}")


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
        function = FUNCTION.match(line)
        definition = DEFINITION.match(_without_initializes(line))
        if function and _selected(function[1]) and not definition:
            raise ValueError(f"unreviewed function definition for {function[1]}")
        if definition:
            result_type, name, arguments = definition.groups()
            if _selected(name):
                if current is not None:
                    raise ValueError("nested LLVM function definition")
                kind = _body_kind(name)
                guest_body = kind == "guest"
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
                target = "0"
                if kind == "dispatcher":
                    dispatcher = re.fullmatch(r"ptr\s+(%[-\w.]+),\s*i64\s+(%[-\w.]+)", arguments.strip())
                    if not dispatcher:
                        raise ValueError(f"unreviewed initializer target parameter on {name}")
                    target = dispatcher[2]
                body = len(bodies) + 1
                bodies[body] = name
                current = [body, argument[1], result_type, False, 0, target]
        if current is not None:
            body, context, result_type, entered, returns, target = current
            if "musttail " in line:
                raise ValueError("musttail transfers need a distinct observation contract")
            if not entered and re.match(r"^[-\w.]+:", line):
                output.append(line)
                output.append(f"  call void @probe_native_enter(ptr {context}, i64 {body}, i64 {target})")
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


def _functions(ir):
    functions, current = {}, None
    for line in ir.splitlines():
        if line.startswith("define "):
            definition = FUNCTION.match(line)
            if current is not None or not definition or definition[1] in functions:
                raise ValueError("unreviewed managed function definition")
            current = definition[1]
            functions[current] = []
        if current is not None:
            functions[current].append(line)
            if line == "}":
                current = None
    if current is not None:
        raise ValueError("unfinished managed function")
    return functions


def _projected_events(tree, surviving, *, terminal_body=None):
    events, admitted = [], 0
    active = []
    terminal_observation = None

    def visit(node, parent):
        nonlocal admitted, terminal_observation
        name, target, children = node
        activation = parent
        if name in surviving:
            admitted += 1
            activation = admitted
            events.append(dict(event="enter", body=name, activation=activation, parent=parent, target=target))
            active.append(dict(body=name, activation=activation, target=target))
        for child in children:
            visit(child, activation)
        if name == terminal_body:
            # The reviewed operation belongs to this fixture body, even when it
            # has inlined. Its nearest surviving ancestor must expose the outcome
            # at return. This identifies an observation boundary, not a store.
            if terminal_observation is not None or children or not active:
                raise ValueError("unreviewed terminal operation projection")
            terminal_observation = dict(operation_body=name, **active[-1])
        if name in surviving:
            terminal = terminal_observation is not None
            normal = (0 if terminal else 1) if _body_kind(name) == "guest" else 2
            outcome = "expected" if terminal or name == "forge_process_entry" else "pending"
            events.append(dict(event="return", body=name, activation=activation, normal=normal, result=outcome))
            active.pop()

    visit(tree, 0)
    if terminal_body is not None and terminal_observation is None:
        raise ValueError("terminal operation is absent from the reviewed scenario")
    return events, terminal_observation


def scenario_contract(root, exports, ir, bodies, *, optimized, image_base):
    """Bind reviewed fixture roles to the selected module, never to its execution.

    Only ordinary inlining of these named bodies is representable. Surviving
    call edges must equal the projected fixture graph; clones, alternate wrappers,
    duplicated static call sites and changed dispatcher forms fail closed. The
    dispatcher target remains observed even when its thunk and guest body inline.
    """
    if (root not in SCENARIOS or type(optimized) is not bool or
            type(image_base) is not int or not 0 <= image_base < 2**64):
        raise ValueError("unknown retirement fixture scenario")
    symbols = SCENARIOS[root]
    if any(type(exports.get(symbol)) is not int or not 0 < exports[symbol] < 2**32 for symbol in symbols):
        raise ValueError("missing independent fixture export identity")
    if len({exports[symbol] for symbol in symbols}) != len(symbols):
        raise ValueError("aliased fixture body identities")
    if any(image_base + exports[symbol] >= 2**64 for symbol in symbols):
        raise ValueError("fixture body address overflows the guest address space")
    names = {symbol: f"forge_guest_{exports[symbol]:x}" for symbol in symbols}
    functions = _functions(ir)
    surviving = set(bodies.values())
    if (len(surviving) != len(bodies) or any(type(body) is not int or body <= 0 for body in bodies) or
            surviving != {name for name in functions if _selected(name)} or "forge_process_entry" not in surviving):
        raise ValueError("selected module and observer body inventory disagree")
    if set(functions) - surviving - {"forge_image_address", "forge_lifted_artifact"}:
        raise ValueError("unreviewed helper or outlined function in retirement module")

    def node(name, *children, target=0):
        return name, target, children

    provider = [(caller, line) for caller, lines in functions.items() for line in lines
                if "@forge_rt_msvcrt_initterm(" in line]
    if root == "callback":
        if len(provider) != 1:
            raise ValueError("callback scenario needs one selected initializer provider call")
        dispatcher = re.search(r"ptr(?: nonnull)? @(forge_initterm_[0-9a-f]+)\)", provider[0][1])
        if not dispatcher:
            raise ValueError("unreviewed initializer dispatcher operand")
        dispatcher = dispatcher[1]
        site = int(dispatcher.removeprefix("forge_initterm_"), 16)
        if dispatcher not in surviving or not exports["callback_b"] <= site < exports["later_initializer"]:
            raise ValueError("initializer dispatcher does not belong to the fixture call site")
        body = "\n".join(functions[dispatcher])
        switches = re.findall(r"switch i64 (%[-\w.]+), label %[-\w.]+ \[([^]]*)\]", body)
        definition = DEFINITION.match(functions[dispatcher][0])
        arguments = re.fullmatch(r"ptr\s+%[-\w.]+,\s*i64\s+(%[-\w.]+)", definition[3].strip()) if definition else None
        if len(switches) != 1 or not arguments or switches[0][0] != arguments[1]:
            raise ValueError("unreviewed initializer dispatch selection")
        targets = re.findall(r"^\s*i64 (\d+), label %[-\w.]+\s*$", switches[0][1], re.M)
        expected_targets = [image_base + exports[name] for name in ("scalar_c", "later_initializer")]
        entries = [line for line in switches[0][1].splitlines() if line.strip()]
        if sorted(map(int, targets)) != sorted(expected_targets) or len(entries) != len(targets):
            raise ValueError("initializer targets differ from independent fixture exports")
        initializers = [node(dispatcher, node(names[symbol] + "_initializer", node(names[symbol])), target=target)
                        for symbol, target in zip(("scalar_c", "later_initializer"), expected_targets)]
        successful = node("forge_process_entry", node(names[root], node(names["callback_b"], *initializers)))
        terminal = node("forge_process_entry", node(names[root], node(names["callback_b"], initializers[0])))
    else:
        if provider:
            raise ValueError("unexpected initializer provider in fixture scenario")
        chain = node(names[symbols[-1]])
        for symbol in reversed(symbols[:-1]):
            chain = node(names[symbol], chain)
        successful = node("forge_process_entry", chain)
        terminal = (node("forge_process_entry", node(names[root])) if root == "before_call" else successful)

    def inventory(tree):
        return {tree[0]} | set().union(*(inventory(child) for child in tree[2]))

    intended = inventory(successful)
    if not surviving <= intended or (not optimized and surviving != intended):
        raise ValueError("native body inventory differs from the reviewed fixture roles")
    complete, _ = _projected_events(successful, surviving)
    # Each admitted terminal schedule reaches the operation in C, except the
    # before-call schedule which faults in A before admitting B. Callback C is
    # the first initializer; a terminal completion suppresses the later one.
    if root == "before_call":
        terminal_body = names[root]
    elif root == "callback":
        terminal_body = names["scalar_c"]
    else:
        terminal_body = names[symbols[-1]]
    terminal_events, terminal_observation = _projected_events(terminal, surviving, terminal_body=terminal_body)
    paths = dict(returned=None if root == "exit_root" else complete, terminal=terminal_events)
    parents = {event["activation"]: event["body"] for event in complete if event["event"] == "enter"}
    expected_edges = {(parents[event["parent"]], event["body"]) for event in complete
                      if event["event"] == "enter" and event["parent"]}
    actual_edges = []
    for caller, lines in functions.items():
        for line in lines[1:]:
            for callee in re.findall(r"@(forge_(?:guest|initterm)_[\w.]+)", line):
                direct = re.search(r"\bcall\b[^@]*@" + re.escape(callee) + r"\(", line)
                callback = root == "callback" and (caller, line) == provider[0] and callee == dispatcher
                if caller not in surviving or callee not in surviving or not (direct or callback):
                    raise ValueError("unreviewed translated function reference")
                actual_edges.append((caller, callee))
    if len(actual_edges) != len(set(actual_edges)) or set(actual_edges) != expected_edges:
        raise ValueError("selected native calls do not match projected fixture relationships")
    return dict(schema=SCENARIO_SCHEMA, root=root, optimized=optimized, image_base=image_base,
                surviving={name: _body_kind(name) for name in sorted(surviving)},
                edges=[list(edge) for edge in sorted(expected_edges)], paths=paths,
                terminal_observation=terminal_observation)


def _result(event):
    result = event.get("result")
    widths = (32, 32, 64, 32, 64, 32, 32)
    if (type(result) is not list or len(result) != len(widths) or
            any(type(value) is not int or not 0 <= value < 2**width for value, width in zip(result, widths))):
        raise ValueError("missing or malformed execution outcome observation")
    return result


def _integer(event, field, *, positive=False):
    value = event.get(field)
    if type(value) is not int or not int(positive) <= value < 2**64:
        raise ValueError(f"missing or malformed {field} identity")
    return value


def validate_trace(events, bodies, expected_result, *, traced, contract):
    """Replay actual admissions/returns; reject missing, duplicate or stale events."""
    if contract.get("schema") != SCENARIO_SCHEMA:
        raise ValueError("scenario contract lacks the required v3 return outcome obligations")
    if not events or events[0]["event"] != "admitted" or events[-1]["event"] != "retired":
        raise ValueError("trace must begin at admission and end after retirement")
    identity = tuple(_integer(events[0], key, positive=True) for key in ("execution", "invocation"))
    if _result(events[0]) != PENDING:
        raise ValueError("occurrence admitted with a nonpending execution outcome")
    _result(dict(result=expected_result))
    if contract["surviving"] != {name: _body_kind(name) for name in bodies.values()}:
        raise ValueError("scenario contract belongs to a different selected module")
    path = "returned" if expected_result[0] == 1 else "terminal"
    terminal_kind = 5 if contract["root"] == "exit_root" else 2
    expected = contract["paths"][path]
    if expected is None or expected_result[0] not in (1, terminal_kind):
        raise ValueError("execution outcome is outside the selected fixture scenario")
    expected_sequence = []
    for obligation in expected:
        resolved = dict(obligation)
        if obligation["event"] == "return":
            if (obligation.get("result") not in ("pending", "expected") or
                    type(obligation.get("normal")) is not int or obligation["normal"] not in (0, 1, 2)):
                raise ValueError("scenario contract has malformed return outcome obligations")
            # Select the existing seven-field result; these selectors describe
            # obligations and do not create another execution-outcome model.
            resolved["result"] = PENDING if obligation["result"] == "pending" else expected_result
        expected_sequence.append(resolved)
    stack, admitted, returned = [], set(), set()
    ordinals, sequence = {}, []
    observed_terminal, boundary, maximum = False, False, 0
    root = next((body for body, name in bodies.items() if name == "forge_process_entry"), None)
    if traced and root is None:
        raise ValueError("missing managed entry identity")
    for event in events[1:-1]:
        if tuple(_integer(event, key, positive=True) for key in ("execution", "invocation")) != identity or boundary:
            raise ValueError("stale identity or execution after native boundary return")
        kind = event["event"]
        if kind == "enter":
            # Publication can precede its first observed return. Read the actual
            # admission snapshot independently; the return-derived flag is not a gate.
            if _result(event) != PENDING:
                raise ValueError("native activation admitted with a nonpending execution outcome")
            frame = _integer(event, "activation", positive=True)
            parent = _integer(event, "parent")
            body = _integer(event, "body", positive=True)
            target = _integer(event, "target")
            if (not traced or observed_terminal or frame in admitted or body not in bodies or
                    parent != (stack[-1][0] if stack else 0)):
                raise ValueError("invalid native admission")
            if not stack and (admitted or body != root):
                raise ValueError("managed entry must enclose every native activation")
            admitted.add(frame)
            ordinals[frame] = len(admitted)
            sequence.append(dict(event="enter", body=bodies[body], activation=ordinals[frame],
                                 parent=ordinals.get(parent, 0), target=target))
            stack.append((frame, body))
            maximum = max(maximum, len(stack))
        elif kind == "return":
            frame = _integer(event, "activation", positive=True)
            body = _integer(event, "body", positive=True)
            if not stack or stack.pop() != (frame, body) or frame in returned:
                raise ValueError("missing, duplicate or out-of-order native return")
            returned.add(frame)
            result = _result(event)
            normal = _integer(event, "normal")
            observed = dict(event="return", body=bodies[body], activation=ordinals[frame], normal=normal, result=result)
            obligation = expected_sequence[len(sequence)] if len(sequence) < len(expected_sequence) else None
            if (obligation is not None and
                    all(observed[key] == obligation.get(key) for key in ("event", "body", "activation")) and
                    observed != obligation):
                raise ValueError(f"native return violates scenario-specific outcome obligation: "
                                 f"{bodies[body]} activation {ordinals[frame]} "
                                 f"requires normal={obligation['normal']} result={obligation['result']}, "
                                 f"observed normal={normal} result={result}")
            sequence.append(observed)
            if (normal not in (0, 1, 2) or
                    (observed_terminal and result != expected_result)):
                raise ValueError("invalid return discriminator or lost terminal outcome")
            guest_body = _body_kind(bodies[body]) == "guest"
            if (normal == 2) == guest_body:
                raise ValueError("return discriminator disagrees with native function type")
            if result[0]:
                if result != expected_result:
                    raise ValueError("original terminal outcome was replaced")
                observed_terminal = True
            if normal == 0 and not result[0]:
                raise ValueError("failed guest return without a terminal outcome")
            if not result[0] and result != PENDING:
                raise ValueError("malformed pending result at native return")
            if normal == 1 and result[0]:
                raise ValueError("ordinary guest return after a terminal outcome")
        elif kind == "boundary":
            if stack or admitted != returned or _result(event) != expected_result:
                raise ValueError("native entry returned with incomplete retirement/outcome")
            boundary = True
        else:
            raise ValueError(f"unexpected lifecycle event {kind}")
    final = events[-1]
    if (tuple(_integer(final, key, positive=True) for key in ("execution", "invocation")) != identity or not boundary or
            (traced and not admitted) or _result(final) != expected_result or
            _integer(final, "entered") != len(admitted) or _integer(final, "returned") != len(returned) or
            _integer(final, "depth") != maximum or
            any(_integer(final, key) != 0 for key in ("active", "routing", "callback", "stacks"))):
        raise ValueError("incomplete terminal retirement")
    if traced and sequence != expected_sequence:
        raise ValueError("native activation sequence does not match the selected fixture scenario")
    return final
