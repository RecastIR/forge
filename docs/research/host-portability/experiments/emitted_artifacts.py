"""Bounded text replay for the original HOST0-LLVM19-CAPI-1 fixture.

The historical fixture, supplied by the caller from the producer's Git tree,
owns the IR structure. The assembly contracts below describe this capture's
ordered statements, including their section and label boundaries. They are not
requirements for other LLVM releases or proofs of native machine-code identity.
"""

import re


WINDOWS = "x86_64-pc-windows-msvc"
DARWIN = "arm64-apple-macosx15.0.0"
LAYOUTS = {
    WINDOWS: "e-m:w-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128",
    DARWIN: "e-m:o-i64:64-i128:128-n32:64-S128-Fn32",
}

# Keep sigils attached to identifiers: an invalid '% rsi' must not become the
# executable register operand '%rsi' merely by removing whitespace. LLVM IR
# and the two assembly dialects share only this lexical helper, not a grammar.
TOKEN = re.compile(
    r'"(?:\\.|[^"\\])*"|[%@!#][A-Za-z0-9_.$]+|\$-?(?:0x[0-9a-fA-F]+|\d+)'
    r'|[A-Za-z_.$][A-Za-z0-9_.$@]*|-?(?:0x[0-9a-fA-F]+|\d+)|[^\s]'
)
ATTRIBUTES = {"noinline", "nounwind", "uwtable"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def strip_comment(line, markers):
    """Remove only a dialect's comments outside quoted strings."""
    quoted = False
    escaped = False
    for index, character in enumerate(line):
        if escaped:
            escaped = False
        elif quoted and character == "\\":
            escaped = True
        elif character == '"':
            quoted = not quoted
        elif not quoted and any(line.startswith(marker, index) for marker in markers):
            return line[:index]
    require(not quoted, "unterminated quoted text")
    return line


def parse_ir(text):
    """Parse this fixture's module envelope, retaining all function-body tokens.

    This does not parse arbitrary LLVM IR. Unknown top-level constructs,
    attributes and semantic metadata fail closed. ModuleID is a comment;
    optional llvm.ident metadata is admitted only as a string-only identification
    node inventory. It cannot supply or replace executable observations.
    """
    tokens = TOKEN.findall("\n".join(strip_comment(line, (";",)) for line in text.splitlines()))
    fields = {}
    globals_ = {}
    declarations = {}
    functions = {}
    groups = {}
    metadata = {}
    cursor = 0
    while cursor < len(tokens):
        token = tokens[cursor]
        if token == "source_filename" or token == "target":
            width = 4 if token == "target" else 3
            row = tokens[cursor:cursor + width]
            require(len(row) == width and row[-2] == "=" and row[-1].startswith('"'),
                    "invalid module identity field")
            name = " ".join(row[:-2])
            require(name in ("source_filename", "target triple", "target datalayout")
                    and name not in fields, "unsupported or duplicate module identity")
            fields[name] = row[-1]
            cursor += width
        elif token.startswith("@"):
            row = tokens[cursor:cursor + 8]
            require(len(row) == 8 and row[1:3] == ["=", "global"]
                    and row[3] in ("i64", "ptr") and row[5:7] == [",", "align"]
                    and row[7].isdigit() and token not in globals_, "unsupported global definition")
            globals_[token] = row[1:]
            cursor += 8
        elif token in ("declare", "define"):
            require(cursor + 4 < len(tokens) and tokens[cursor + 2].startswith("@")
                    and tokens[cursor + 3] == "(", "unsupported function signature")
            name = tokens[cursor + 2]
            try:
                end = tokens.index(")", cursor + 4)
            except ValueError as error:
                raise ValueError("unterminated function signature") from error
            signature = tokens[cursor + 1:end + 1]
            require("(" not in signature[3:], "unsupported nested function signature")
            cursor = end + 1
            if token == "declare":
                require(name not in declarations and name not in functions, "duplicate function identity")
                declarations[name] = signature
            else:
                try:
                    start = tokens.index("{", cursor)
                    end = tokens.index("}", start)
                except ValueError as error:
                    raise ValueError("unterminated function definition") from error
                require("{" not in tokens[start + 1:end], "unsupported nested function body")
                require(name not in functions and name not in declarations, "duplicate function identity")
                functions[name] = {"signature": signature, "attributes": tokens[cursor:start],
                                   "body": tokens[start + 1:end]}
                cursor = end + 1
        elif token == "attributes":
            row = tokens[cursor:cursor + 4]
            require(len(row) == 4 and re.fullmatch(r"#\d+", row[1])
                    and row[2:] == ["=", "{"] and row[1] not in groups,
                    "unsupported attribute group")
            try:
                end = tokens.index("}", cursor + 4)
            except ValueError as error:
                raise ValueError("unterminated attribute group") from error
            groups[row[1]] = tokens[cursor + 4:end]
            cursor = end + 1
        elif token.startswith("!"):
            row = tokens[cursor:cursor + 4]
            require(len(row) == 4 and row[1:] == ["=", "!", "{"]
                    and token not in metadata, "unsupported module metadata")
            try:
                end = tokens.index("}", cursor + 4)
            except ValueError as error:
                raise ValueError("unterminated module metadata") from error
            metadata[token] = tokens[cursor + 4:end]
            cursor = end + 1
        else:
            raise ValueError(f"unsupported LLVM IR module token: {token}")

    used_groups = set()
    for function in functions.values():
        attrs = []
        for token in function["attributes"]:
            if token.startswith("#"):
                require(token in groups, "undefined function attribute group")
                used_groups.add(token)
                attrs.extend(groups[token])
            else:
                attrs.append(token)
        require(len(attrs) == len(set(attrs)) and set(attrs) <= ATTRIBUTES,
                "duplicate or unsupported function attributes")
        function["attributes"] = sorted(attrs)
    require(used_groups == set(groups), "unreferenced attribute group")

    if metadata:
        require("!llvm.ident" in metadata, "unsupported semantic module metadata")
        references = metadata.pop("!llvm.ident")
        require(references and all(re.fullmatch(r"!\d+", value) if index % 2 == 0 else value == ","
                                   for index, value in enumerate(references))
                and len(references) % 2 == 1, "unsupported llvm.ident references")
        require(set(references[::2]) == set(metadata), "unreferenced or semantic metadata node")
        for values in metadata.values():
            require(len(values) == 2 and values[0] == "!" and values[1].startswith('"'),
                    "llvm.ident node must contain only one identification string")
    require("source_filename" in fields and functions, "incomplete fixture module")
    return {"fields": fields, "globals": globals_, "declarations": declarations, "functions": functions}


def validate_ir(fixture_text, emitted_text, triple, reported_layout):
    require(triple in LAYOUTS, "unsupported historical target")
    fixture = parse_ir(fixture_text)
    emitted = parse_ir(emitted_text)
    require(set(fixture["fields"]) == {"source_filename"}, "historical fixture is not target-neutral")
    require(set(emitted["fields"]) == {"source_filename", "target triple", "target datalayout"},
            "emitted module target fields are incomplete")
    require(emitted["fields"].pop("target triple") == f'"{triple}"', "emitted module target differs")
    require(reported_layout == LAYOUTS[triple]
            and emitted["fields"].pop("target datalayout") == f'"{LAYOUTS[triple]}"',
            "emitted or reported data layout contradicts the historical LLVM 19.1.7 target")
    require(emitted == fixture, "emitted LLVM IR structure differs from the historical fixture")
    return {"status": "valid", "evidence_kind": "bounded-emitted-IR-structure",
            "target_triple": triple, "target_datalayout": LAYOUTS[triple],
            "layout_scope": "exact HOST0-LLVM19-CAPI-1 observation; not a production layout authority",
            "source_filename": emitted["fields"]["source_filename"],
            "globals": emitted["globals"], "declarations": emitted["declarations"],
            "functions": emitted["functions"], "matches_historical_fixture": True}


# These are ordered historical statement contracts, not substring inventories.
# The code/data section switches and labels delimit the very bodies to which
# the instructions, unwind directives and initializers must belong.
ASSEMBLY = {
    WINDOWS: """
.text
.def @feat.00; .scl 3; .type 0; .endef
.globl @feat.00
.set @feat.00, 0
.file "host0-shared.ll"
.def host0_sum6; .scl 2; .type 32; .endef
.globl host0_sum6
.p2align 4, 0x90
host0_sum6:
.seh_proc host0_sum6
pushq %rsi
.seh_pushreg %rsi
subq $32, %rsp
.seh_stackalloc 32
.seh_endprologue
movq 80(%rsp), %rax
addq %rdx, %rcx
addq %r8, %rcx
addq %r9, %rcx
addq 88(%rsp), %rax
addq %rax, %rcx
movq host0_state(%rip), %rsi
callq host0_external
addq %rsi, %rax
movq %rax, host0_state(%rip)
addq $32, %rsp
popq %rsi
retq
.seh_endproc
.data
.globl host0_state
.p2align 3, 0x0
host0_state:
.quad 7
.globl host0_slot
.p2align 3, 0x0
host0_slot:
.quad host0_state
""",
    DARWIN: """
.section __TEXT,__text,regular,pure_instructions
.build_version macos, 15, 0
.globl _host0_sum6
.p2align 2
_host0_sum6:
.cfi_startproc
stp x20, x19, [sp, #-32]!
.cfi_def_cfa_offset 32
stp x29, x30, [sp, #16]
.cfi_offset w30, -8
.cfi_offset w29, -16
.cfi_offset w19, -24
.cfi_offset w20, -32
add x8, x0, x1
add x9, x2, x3
adrp x19, _host0_state@PAGE
add x10, x4, x5
add x8, x8, x9
ldr x20, [x19, _host0_state@PAGEOFF]
add x0, x8, x10
bl _host0_external
ldp x29, x30, [sp, #16]
add x0, x0, x20
str x0, [x19, _host0_state@PAGEOFF]
ldp x20, x19, [sp], #32
.cfi_def_cfa_offset 0
.cfi_restore w30
.cfi_restore w29
.cfi_restore w19
.cfi_restore w20
ret
.cfi_endproc
.section __DATA,__data
.globl _host0_state
.p2align 3, 0x0
_host0_state:
.quad 7
.globl _host0_slot
.p2align 3, 0x0
_host0_slot:
.quad _host0_state
.subsections_via_symbols
""",
}


def assembly_statements(text, triple):
    require(triple in ASSEMBLY, "unsupported historical assembly dialect")
    statements = []
    for line in text.splitlines():
        uncommented = strip_comment(line, ("#", "//") if triple == WINDOWS else (";", "//"))
        tokens = TOKEN.findall(uncommented)
        current = []
        for token in tokens:
            if token == ";" or token == ":":
                require(current, "empty assembly statement or label")
                if token == ":":
                    require(len(current) == 1, "unsupported assembly label")
                    current.append(token)
                statements.append(tuple(current))
                current = []
            else:
                current.append(token)
        if current:
            statements.append(tuple(current))
    return statements


def validate_assembly(text, triple):
    statements = assembly_statements(text, triple)
    require(statements == assembly_statements(ASSEMBLY[triple], triple),
            "assembly statements differ from the historical fixture relationships")
    instructions = [row for row in statements if not row[0].startswith(".") and row[-1] != ":"]
    windows = triple == WINDOWS
    return {
        "status": "valid", "evidence_kind": "bounded-static-assembly-statements",
        "scope": "exact LLVM 19.1.7 capture; no machine-code or native ABI equivalence claim",
        "function": "host0_sum6" if windows else "_host0_sum6",
        "code_section": ".text" if windows else "__TEXT,__text",
        "data_section": ".data" if windows else "__DATA,__data",
        "argument_registers": ["rcx", "rdx", "r8", "r9"] if windows else [f"x{i}" for i in range(6)],
        "stack_argument_offsets_after_prologue": [80, 88] if windows else [],
        "stack_allocation_bytes": 32,
        "preserved_registers": ["rsi"] if windows else ["x19", "x20", "x29", "x30"],
        "external_call": "host0_external" if windows else "_host0_external",
        "mutable_global_read_and_write": "host0_state" if windows else "_host0_state",
        "global_addressing": "RIP-relative" if windows else "x19 PAGE and PAGEOFF",
        "unwind_directives": [list(row) for row in statements if row[0].startswith((".seh_", ".cfi_"))],
        "instructions": [list(row) for row in instructions],
        "return_register": "rax" if windows else "x0",
        "global_initializer": 7,
        "pointer_initializer": {"slot": "host0_slot" if windows else "_host0_slot",
                                "target": "host0_state" if windows else "_host0_state"},
    }
