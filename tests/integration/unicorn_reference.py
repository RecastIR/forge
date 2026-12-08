"""Isolated execution for the existing function-level Unicorn reference.

This private test helper owns one emulator for one input.  Its observations are
copies made after the checked return boundary, never a writable guest context.
Only the current section-local, integer-function test profile is supported.
"""

from dataclasses import dataclass
import struct

from pe_layout import Layout


PAGE = 4096
STACK = 0x800000
STOP = 0x900000
INITIAL_RSP = STACK + 2040  # 8 mod 16; room for the Windows shadow store.
INITIAL_GPR = 0xdeadbeefdeadbeef
ARITHMETIC_FLAGS = 0x8d5
ALLOWED_FLAGS = ARITHMETIC_FLAGS | 0x400 | 2
GPRS = ("RAX", "RBX", "RCX", "RDX", "RDI", "RSI", "RBP",
        "R8", "R9", "R10", "R11", "R12", "R13", "R14", "R15")


@dataclass(frozen=True)
class ReferenceCode:
    address: int
    contents: bytes
    memory_size: int
    entry: int

    @classmethod
    def from_image(cls, image, rva):
        pe = image.read_bytes()
        layout = Layout(pe)
        base, = struct.unpack_from("<Q", pe, layout.opt + 24)
        size, start, raw_size, offset = next(
            section for section in layout.sections if section[1] <= rva < section[1] + section[0])
        return cls(base + start, pe[offset:offset + min(size, raw_size)], size, base + rva)


@dataclass(frozen=True)
class ReferenceObservation:
    result: int
    rbx: int
    r10: int
    rflags: int
    rip: int
    rsp: int
    stack_local: bytes  # Fixed [initial RSP-16, initial RSP) reset-control window.


class ReferenceFailure(AssertionError):
    def __init__(self, outcome, detail, rip, rsp):
        self.outcome = outcome
        self.rip = rip
        self.rsp = rsp
        super().__init__(f"Unicorn {outcome}: {detail}; RIP={rip:#x}, RSP={rsp:#x}")


def execute(code, a, b, *, incoming_flags=2, instruction_limit=100):
    """Execute one validated test input with a fresh engine and explicit state.

    Arithmetic flags and DF may be initialized by isolation controls. Ordinary
    comparisons enter with EFLAGS=2. This does not make incoming flags or other
    registers available to Forge's production function-entry proof model.
    """
    import unicorn as uc
    from unicorn import x86_const as x86

    if uc.__version__ != "2.1.4":
        raise ValueError("Unicorn reference requires the pinned version 2.1.4")
    if any(type(value) is not int or not 0 <= value < 1 << 64 for value in (a, b)):
        raise ValueError("reference inputs must be unsigned 64-bit integers")
    if (type(incoming_flags) is not int or incoming_flags & ~ALLOWED_FLAGS
            or incoming_flags & 2 == 0):
        raise ValueError("incoming flags may contain only arithmetic flags, DF and reserved bit 1")
    if type(instruction_limit) is not int or not 1 <= instruction_limit <= 100000:
        raise ValueError("instruction limit must be between 1 and 100000")
    if (code.address % PAGE or not 0 < len(code.contents) <= code.memory_size
            or not code.address <= code.entry < code.address + len(code.contents)):
        raise ValueError("reference code must describe a nonempty aligned section and initialized entry")
    mapped_size = (code.memory_size + PAGE - 1) & -PAGE
    if any(code.address < start + PAGE and start < code.address + mapped_size
           for start in (STACK, STOP)):
        raise ValueError("reference section overlaps the stack or completion page")

    # No emulator context, memory, hooks, translation cache or completion state
    # survives this call. The Python binding owns and releases the native engine.
    vm = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_64)
    vm.mem_map(code.address, mapped_size, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
    vm.mem_write(code.address, code.contents)
    vm.mem_map(STACK, PAGE, uc.UC_PROT_READ | uc.UC_PROT_WRITE)
    vm.mem_write(STACK, bytes(PAGE))
    vm.mem_write(INITIAL_RSP, struct.pack("<Q", STOP))
    vm.mem_map(STOP, PAGE, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
    for name in GPRS:
        vm.reg_write(getattr(x86, "UC_X86_REG_" + name), INITIAL_GPR)
    vm.reg_write(x86.UC_X86_REG_RCX, a)
    vm.reg_write(x86.UC_X86_REG_RDX, b)
    vm.reg_write(x86.UC_X86_REG_RSP, INITIAL_RSP)
    vm.reg_write(x86.UC_X86_REG_RIP, code.entry)
    vm.reg_write(x86.UC_X86_REG_EFLAGS, incoming_flags)

    # A wrong address within the completion page must not be mistaken for a
    # normal return or allowed to execute its zero fill. The ordinary sentinel
    # is emu_start's stop address and is never executed by this hook.
    wrong_completion = []

    def stop_at_completion(engine, address, _size, _data):
        wrong_completion.append(address)
        engine.emu_stop()

    hook = vm.hook_add(uc.UC_HOOK_CODE, stop_at_completion, begin=STOP, end=STOP + PAGE - 1)
    failure = None
    try:
        vm.emu_start(code.entry, STOP, timeout=1000000, count=instruction_limit)
    except uc.UcError as error:
        failure = error
    finally:
        vm.hook_del(hook)

    rip = vm.reg_read(x86.UC_X86_REG_RIP)
    rsp = vm.reg_read(x86.UC_X86_REG_RSP)
    if failure is not None:
        raise ReferenceFailure("execution-failure", str(failure), rip, rsp)
    if vm.query(uc.UC_QUERY_TIMEOUT):
        raise ReferenceFailure("timeout", "one-second execution deadline exceeded", rip, rsp)
    if wrong_completion:
        raise ReferenceFailure("completion-failure", "incorrect completion address", rip, rsp)
    if rip != STOP:
        raise ReferenceFailure("instruction-budget-exhausted", f"limit {instruction_limit}", rip, rsp)
    if rsp != INITIAL_RSP + 8:
        raise ReferenceFailure("completion-failure", "incorrect final stack position", rip, rsp)
    return ReferenceObservation(
        vm.reg_read(x86.UC_X86_REG_RAX), vm.reg_read(x86.UC_X86_REG_RBX),
        vm.reg_read(x86.UC_X86_REG_R10), vm.reg_read(x86.UC_X86_REG_EFLAGS), rip, rsp,
        bytes(vm.mem_read(INITIAL_RSP - 16, 16)))


def original_results(image, rva, vectors):
    code = ReferenceCode.from_image(image, rva)
    return [execute(code, a, b).result for a, b in vectors]
