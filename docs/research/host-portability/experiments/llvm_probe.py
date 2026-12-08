#!/usr/bin/env python3
"""A narrow ctypes binding for installed LLVM's C API, run as a bounded child.

Python is necessary here to call the available shared LLVM library without LLVM
headers/CLI tools or a new downloaded dependency. This is not Forge orchestration
or an alternative compiler backend. Only the versioned synthetic fixture is used.
"""

import argparse
import ctypes as c
import hashlib
import json
from pathlib import Path

from validate import decoded_object


class LLVM:
    def __init__(self, path):
        self.lib = c.CDLL(str(path))
        self.bind("LLVMGetVersion", None, c.POINTER(c.c_uint), c.POINTER(c.c_uint), c.POINTER(c.c_uint))
        self.bind("LLVMContextCreate", c.c_void_p)
        self.bind("LLVMContextDispose", None, c.c_void_p)
        self.bind("LLVMCreateMemoryBufferWithMemoryRangeCopy", c.c_void_p, c.c_char_p, c.c_size_t, c.c_char_p)
        self.bind("LLVMDisposeMemoryBuffer", None, c.c_void_p)
        self.bind("LLVMParseIRInContext", c.c_int, c.c_void_p, c.c_void_p, c.POINTER(c.c_void_p), c.POINTER(c.c_void_p))
        self.bind("LLVMVerifyModule", c.c_int, c.c_void_p, c.c_int, c.POINTER(c.c_void_p))
        self.bind("LLVMDisposeMessage", None, c.c_void_p)
        self.bind("LLVMDisposeModule", None, c.c_void_p)
        self.bind("LLVMCloneModule", c.c_void_p, c.c_void_p)
        self.bind("LLVMSetTarget", None, c.c_void_p, c.c_char_p)
        self.bind("LLVMSetDataLayout", None, c.c_void_p, c.c_char_p)
        self.bind("LLVMPrintModuleToString", c.c_void_p, c.c_void_p)
        self.bind("LLVMGetTargetFromTriple", c.c_int, c.c_char_p, c.POINTER(c.c_void_p), c.POINTER(c.c_void_p))
        self.bind("LLVMCreateTargetMachine", c.c_void_p, c.c_void_p, c.c_char_p, c.c_char_p, c.c_char_p,
                  c.c_int, c.c_int, c.c_int)
        self.bind("LLVMDisposeTargetMachine", None, c.c_void_p)
        self.bind("LLVMCreateTargetDataLayout", c.c_void_p, c.c_void_p)
        self.bind("LLVMCopyStringRepOfTargetData", c.c_void_p, c.c_void_p)
        self.bind("LLVMDisposeTargetData", None, c.c_void_p)
        self.bind("LLVMTargetMachineEmitToFile", c.c_int, c.c_void_p, c.c_void_p, c.c_char_p,
                  c.c_int, c.POINTER(c.c_void_p))
        self.bind("LLVMCreateBinary", c.c_void_p, c.c_void_p, c.c_void_p, c.POINTER(c.c_void_p))
        self.bind("LLVMDisposeBinary", None, c.c_void_p)
        self.bind("LLVMBinaryGetType", c.c_int, c.c_void_p)
        for name in ("Section",):
            self.bind(f"LLVMObjectFileCopy{name}Iterator", c.c_void_p, c.c_void_p)
            self.bind(f"LLVMObjectFileIs{name}IteratorAtEnd", c.c_int, c.c_void_p, c.c_void_p)
            self.bind(f"LLVMDispose{name}Iterator", None, c.c_void_p)
            self.bind(f"LLVMMoveToNext{name}", None, c.c_void_p)
        self.bind("LLVMGetSectionName", c.c_void_p, c.c_void_p)
        self.bind("LLVMGetSectionSize", c.c_uint64, c.c_void_p)
        self.bind("LLVMGetRelocations", c.c_void_p, c.c_void_p)
        self.bind("LLVMIsRelocationIteratorAtEnd", c.c_int, c.c_void_p, c.c_void_p)
        self.bind("LLVMDisposeRelocationIterator", None, c.c_void_p)
        self.bind("LLVMMoveToNextRelocation", None, c.c_void_p)
        self.bind("LLVMGetRelocationOffset", c.c_uint64, c.c_void_p)
        self.bind("LLVMGetRelocationType", c.c_uint64, c.c_void_p)

    def bind(self, name, result, *args):
        function = getattr(self.lib, name)
        function.restype = result
        function.argtypes = list(args)
        setattr(self, name, function)

    def owned_message(self, pointer):
        if not pointer:
            return ""
        try:
            return c.string_at(pointer).decode("utf-8", errors="replace")
        finally:
            self.LLVMDisposeMessage(pointer)

    def checked(self, status, message):
        detail = self.owned_message(message)
        if status:
            raise RuntimeError(detail or f"LLVM operation failed: {status}")

    def version(self):
        numbers = [c.c_uint() for _ in range(3)]
        self.LLVMGetVersion(*(c.byref(n) for n in numbers))
        return ".".join(str(n.value) for n in numbers)

    def object_description(self, raw, object_format):
        # LLVMGetSymbolName also returns StringRef::data(); an eight-byte COFF
        # name can be followed immediately by a nonzero Value field. Decode
        # names from bounded object fields instead of reading past that field.
        decoded = decoded_object(raw, {"format": object_format})
        memory = self.LLVMCreateMemoryBufferWithMemoryRangeCopy(raw, len(raw), b"host0.object")
        error = c.c_void_p()
        binary = self.LLVMCreateBinary(memory, None, c.byref(error))
        if not binary:
            self.LLVMDisposeMemoryBuffer(memory)
            raise RuntimeError(self.owned_message(error))
        self.owned_message(error)
        result = {"llvm_binary_type": self.LLVMBinaryGetType(binary), "sections": [],
                  "symbols": decoded["symbols"]}
        try:
            for kind, dest in (("Section", "sections"),):
                iterator = getattr(self, f"LLVMObjectFileCopy{kind}Iterator")(binary)
                if not iterator:
                    continue
                try:
                    while not getattr(self, f"LLVMObjectFileIs{kind}IteratorAtEnd")(binary, iterator):
                        if len(result[dest]) >= 128:
                            raise ValueError("synthetic object unexpectedly large")
                        # The C wrapper returns StringRef::data(). Mach-O's
                        # 16-byte field need not end in NUL. This fixture's
                        # COFF section names all fit in its 8-byte field.
                        width = 8 if object_format == "COFF" else 16
                        name = c.string_at(self.LLVMGetSectionName(iterator), width).split(b"\0", 1)[0]
                        item = {"name": name.decode("ascii"), "size": self.LLVMGetSectionSize(iterator)}
                        item["relocations"] = self.relocations(iterator)
                        result[dest].append(item)
                        getattr(self, f"LLVMMoveToNext{kind}")(iterator)
                finally:
                    getattr(self, f"LLVMDispose{kind}Iterator")(iterator)
            return result
        finally:
            self.LLVMDisposeBinary(binary)
            self.LLVMDisposeMemoryBuffer(memory)

    def relocations(self, section):
        iterator = self.LLVMGetRelocations(section)
        if not iterator:
            return []
        result = []
        try:
            while not self.LLVMIsRelocationIteratorAtEnd(section, iterator):
                if len(result) >= 128:
                    raise ValueError("synthetic section unexpectedly large")
                result.append({"offset": self.LLVMGetRelocationOffset(iterator),
                               "type": self.LLVMGetRelocationType(iterator)})
                self.LLVMMoveToNextRelocation(iterator)
            return result
        finally:
            self.LLVMDisposeRelocationIterator(iterator)

    def emit(self, raw, experiment, codegen, output):
        architecture = "X86" if experiment["format"] == "COFF" else "AArch64"
        for component in ("TargetInfo", "Target", "TargetMC", "AsmPrinter"):
            self.bind(f"LLVMInitialize{architecture}{component}", None)
            getattr(self, f"LLVMInitialize{architecture}{component}")()
        triple = experiment["triple"].encode()
        error = c.c_void_p()
        target = c.c_void_p()
        self.checked(self.LLVMGetTargetFromTriple(triple, c.byref(target), c.byref(error)), error)
        machine = self.LLVMCreateTargetMachine(target, triple, codegen["cpu"].encode(),
                                             codegen["features"].encode(), codegen["optimization_level"],
                                             codegen["relocation_mode"], codegen["code_model"])
        if not machine:
            raise RuntimeError("LLVMCreateTargetMachine returned null")
        context = self.LLVMContextCreate()
        module = c.c_void_p()
        layout = None
        try:
            memory = self.LLVMCreateMemoryBufferWithMemoryRangeCopy(raw, len(raw), b"host0-shared.ll")
            error = c.c_void_p()
            # ParseIRInContext consumes the memory buffer on both outcomes.
            self.checked(self.LLVMParseIRInContext(context, memory, c.byref(module), c.byref(error)), error)
            layout = self.LLVMCreateTargetDataLayout(machine)
            layout_text = self.owned_message(self.LLVMCopyStringRepOfTargetData(layout))
            self.LLVMSetDataLayout(module, layout_text.encode())
            self.LLVMSetTarget(module, triple)
            error = c.c_void_p()
            self.checked(self.LLVMVerifyModule(module, 2, c.byref(error)), error)
            (output / "module.ll").write_text(self.owned_message(self.LLVMPrintModuleToString(module)))
            for kind, name in ((0, "module.s"), (1, "module.object")):
                # Code generation may mutate IR; each emission gets a fresh clone.
                clone = self.LLVMCloneModule(module)
                try:
                    error = c.c_void_p()
                    self.checked(self.LLVMTargetMachineEmitToFile(machine, clone, str(output / name).encode(),
                                                                 kind, c.byref(error)), error)
                finally:
                    self.LLVMDisposeModule(clone)
            object_bytes = (output / "module.object").read_bytes()
            return {"triple": experiment["triple"], "data_layout": layout_text,
                    "input_sha256": hashlib.sha256(raw).hexdigest(), "codegen": codegen,
                    "llvm_version": self.version(), "object": self.object_description(object_bytes, experiment["format"])}
        finally:
            if module:
                self.LLVMDisposeModule(module)
            if layout:
                self.LLVMDisposeTargetData(layout)
            self.LLVMContextDispose(context)
            self.LLVMDisposeTargetMachine(machine)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    experiment = next(item for item in config["experiments"] if item["id"] == args.experiment)
    if experiment["mode"] != "cross-compile":
        raise ValueError("this binding only emits synthetic objects")
    llvm = LLVM(args.library)
    if llvm.version() != config["llvm_version"]:
        raise ValueError(f"LLVM version mismatch: {llvm.version()}")
    args.output.mkdir()
    print(json.dumps(llvm.emit(args.input.read_bytes(), experiment, config["codegen"], args.output),
                     indent=2), flush=True)


if __name__ == "__main__":
    main()
