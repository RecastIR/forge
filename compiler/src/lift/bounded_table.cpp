#include "lift/bounded_table.h"
#include "lift/guarded_call.h"
#include "lift/recovery.h"

#include <set>

namespace forge::x86 {
    namespace {
        // Walk decoded instructions, including padding in the adjacency proof. A gap,
        // an unrecognized definition, or an unexpected transfer ends the proof.
        struct Sequence {
            const Step &call;
            llvm::function_ref<const Step *(uint32_t, bool)> lookup;
            uint32_t position;
            unsigned budget = 256;
            bool forward = false;

            void seekForward(uint32_t rva) {
                forward = true;
                position = rva;
            }

            [[noreturn]] void reject() const {
                auto reason = "unproven bounded table-call loop at ";

                if (call.tableCandidate == Step::TableCandidate::Cursor) {
                    reason = "unproven cursor table-call loop at ";
                } else if (call.isRegisterCall()) {
                    reason = "unsupported register call: unproven forward loop at ";
                }

                call.reject(FailureCode::UnsupportedControlFlow, reason + hex(position));
            }

            // Returns the adjacent non-padding instruction, or nullptr at a gap or when the
            // budget is exhausted. The position stays where the walk stopped.
            const Step *nextStep() {
                while (budget) {
                    --budget;
                    const auto *step = lookup(position, forward);
                    if (!step || (forward ? step->rva : step->next) != position) {
                        return nullptr;
                    }

                    position = forward ? step->next : step->rva;

                    if (!isNoop(*step)) {
                        return step;
                    }
                }

                return nullptr;
            }

            const Step &take() {
                if (const auto *step = nextStep()) {
                    return *step;
                }

                reject();
            }

            const Step &expect(llvm::StringRef name) {
                const auto &step = take();
                if (step.opcode != name) {
                    reject();
                }

                return step;
            }
        };

        // A recovery-time sequence walks the decoded instructions. A backward lookup returns
        // the instruction before the RVA, which must end there to be adjacent.
        const Step *decodedStep(const std::map<uint32_t, Step> &steps, uint32_t rva, bool forward) {
            auto it = steps.lower_bound(rva);
            if (!forward) {
                if (it == steps.begin()) {
                    return nullptr;
                }

                --it;
            }

            return it == steps.end() ? nullptr : &it->second;
        }

        bool branch(const Step &s, unsigned condition) {
            return (s.opcode == "JCC_1" || s.opcode == "JCC_4") &&
                   s.inst.getOperand(1).getImm() == condition;
        }

        unsigned reg(const InstructionOperands &ops, const Step &s, unsigned operand,
                     unsigned width) {
            return ops.reg(s, s.inst.getOperand(operand), width).index;
        }

        bool address(const AddressOperand &mem, unsigned base, std::optional<unsigned> index,
                     unsigned scale, int displacement) {
            return !mem.gsRelative && mem.base && mem.base->index == base &&
                   (mem.index ? std::optional{mem.index->index} : std::nullopt) == index &&
                   (!index || mem.scale == scale) &&
                   mem.displacement == static_cast<uint64_t>(displacement);
        }

        struct Loop {
            const Step &source, &countLoad, &zeroTest, &empty, &sentinelBranch;
            unsigned base, accumulator, count, cursor, limit;
        };

        Loop prefix(Sequence &seq, const InstructionOperands &ops) {
            const auto &limitAddress = seq.expect("LEA64r");
            const auto &difference = seq.expect("SUB64rr");
            const auto &cursorAddress = seq.expect("LEA64r");
            const auto &subtract = seq.expect("SUB32ri8");
            const auto &extend = seq.expect("MOV32rr");
            const auto &empty = seq.take();
            const auto &zero = seq.expect("TEST32rr");
            const auto &sentinel = seq.take();
            const auto &compare = seq.expect("CMP32ri8");
            const auto &copy = seq.expect("MOV32rr");
            const auto &load = seq.expect("MOV64rm");
            const auto &source = seq.take();

            if (source.opcode != "MOV64rm" && source.opcode != "LEA64r") {
                seq.reject();
            }

            const auto base = reg(ops, source, 0, 64);
            const auto acc = reg(ops, load, 0, 64);
            const auto count = reg(ops, copy, 0, 32);
            const auto cursor = reg(ops, cursorAddress, 0, 64);
            const auto limit = reg(ops, limitAddress, 0, 64);
            const std::set<unsigned> roles{base, acc, count, cursor, limit};

            if (roles.size() != 5 || roles.contains(rspIndex) || !nonvolatile(cursor) ||
                !nonvolatile(limit) || !address(ops.decodeAddress(load, 1, true), base, {}, 1, 0) ||
                reg(ops, copy, 1, 32) != acc || reg(ops, compare, 0, 32) != acc ||
                compare.inst.getOperand(1).getImm() != -1 || !branch(sentinel, 4) ||
                reg(ops, zero, 0, 32) != count || reg(ops, zero, 1, 32) != count ||
                !branch(empty, 4)) {
                seq.reject();
            }

            // For a nonzero DWORD n, zero_extend(n) - zero_extend(n-1) is one.
            // The two LEAs therefore produce base+8*n and base, respectively.
            if (reg(ops, extend, 0, 32) != acc || reg(ops, extend, 1, 32) != count ||
                reg(ops, subtract, 0, 32) != count || subtract.inst.getOperand(2).getImm() != 1 ||
                !address(ops.decodeAddress(cursorAddress, 1, false), base, acc, 8, 0) ||
                reg(ops, difference, 0, 64) != acc || reg(ops, difference, 2, 64) != count ||
                !address(ops.decodeAddress(limitAddress, 1, false), base, acc, 8, -8) ||
                !address(ops.decodeAddress(seq.call, 0, true), cursor, {}, 1, 0)) {
                seq.reject();
            }

            return {source, load, zero, empty, sentinel, base, acc, count, cursor, limit};
        }

        struct Scan {
            uint32_t start, increment, read, backedge, finish, end;
        };

        Scan scan(Sequence &seq, const Loop &loop, const InstructionOperands &ops) {
            const auto start = loop.sentinelBranch.relativeTarget();
            if (!std::in_range<uint32_t>(start)) {
                seq.reject();
            }

            seq.seekForward(static_cast<uint32_t>(start));
            const auto &clear = seq.expect("XOR32rr");
            const auto &inc = seq.expect("LEA64_32r");
            const auto index = reg(ops, inc, 0, 32);
            const auto &copy = seq.expect("MOV32rr");
            const auto &test = seq.expect("CMP64mi8");
            const auto &advance = seq.expect("MOV64rr");
            const auto &again = seq.take();
            const auto &finish = seq.take();

            if (index == loop.base || index == loop.accumulator || index == loop.count ||
                index == rspIndex || reg(ops, clear, 0, 32) != loop.accumulator ||
                reg(ops, clear, 1, 32) != reg(ops, clear, 2, 32) ||
                !address(ops.decodeAddress(inc, 1, false), loop.accumulator, {}, 1, 1) ||
                reg(ops, copy, 0, 32) != loop.count || reg(ops, copy, 1, 32) != loop.accumulator ||
                !address(ops.decodeAddress(test, 0, true), loop.base, index, 8, 0) ||
                test.inst.getOperand(5).getImm() != 0 ||
                reg(ops, advance, 0, 64) != loop.accumulator || reg(ops, advance, 1, 64) != index ||
                !branch(again, 5) || again.relativeTarget() != inc.rva ||
                finish.flow != Flow::Jump || finish.relativeTarget() != loop.zeroTest.rva) {
                seq.reject();
            }

            return {static_cast<uint32_t>(start),
                    inc.rva,
                    test.rva,
                    again.rva,
                    finish.rva,
                    finish.next};
        }

        uint32_t endpoint(Sequence &seq, const Step &definition, const InstructionOperands &ops) {
            const auto source = ops.ripRva(definition, 1);
            if (!source || !std::in_range<uint32_t>(*source)) {
                seq.call.reject(FailureCode::UnsupportedControlFlow,
                                "invalid RIP-relative range endpoint at " + hex(definition.rva));
            }

            ops.decodeAddress(definition, 1, false);
            return static_cast<uint32_t>(*source);
        }

        BoundedTableCall reverseLoop(Sequence &seq, const InstructionOperands &ops,
                                     const ParsedImage &image, const ImageInitialization &init) {
            const auto loop = prefix(seq, ops);
            const auto scanner = scan(seq, loop, ops);
            const auto rva = ops.ripRva(loop.source, 1);
            if (!rva || !std::in_range<uint32_t>(*rva)) {
                seq.reject();
            }

            ops.decodeAddress(loop.source, 1, loop.source.opcode == "MOV64rm");
            const auto slot = static_cast<uint32_t>(*rva);
            const auto header = loop.source.opcode == "LEA64r"
                                    ? slot
                                    : readImmutableImagePointer(seq.call, image, init, slot);
            return {0,
                    0,
                    {},
                    ReverseTableProof{header, loop.source.rva, loop.countLoad.rva,
                                      loop.zeroTest.rva, scanner.read, loop.cursor, false}};
        }

        BoundedTableCall forwardLoop(Sequence &seq, const InstructionOperands &ops) {
            // A plain store may change the slot after the load without redefining its
            // address, the target register, or flags. Its guest memory effect is retained.
            const auto &previous = seq.take();
            const bool hasStore = previous.opcode == "MOV64mi32" || previous.opcode == "MOV64mr";
            const auto &skip = hasStore ? seq.take() : previous;
            const auto &test = seq.expect("TEST64rr");
            const auto &load = seq.expect("MOV64rm");
            const auto &empty = seq.take();
            const auto &compare = seq.expect("CMP64rr");
            const auto &last = seq.expect("LEA64r");
            const auto &first = seq.expect("LEA64r");
            const auto cursor = reg(ops, first, 0, 64);
            const auto limit = reg(ops, last, 0, 64);
            const auto target = reg(ops, seq.call, 0, 64);

            const auto comparesBounds = [&](const Step &s) {
                const auto left = reg(ops, s, 0, 64);
                const auto right = reg(ops, s, 1, 64);
                return (left == cursor && right == limit) || (left == limit && right == cursor);
            };

            if (!nonvolatile(cursor) || !nonvolatile(limit) || cursor == rspIndex ||
                limit == rspIndex || cursor == limit || target == cursor || target == limit ||
                target == rspIndex || !comparesBounds(compare) || !branch(empty, 4) ||
                reg(ops, load, 0, 64) != target ||
                !address(ops.decodeAddress(load, 1, true), cursor, {}, 1, 0) ||
                reg(ops, test, 0, 64) != target || reg(ops, test, 1, 64) != target ||
                !branch(skip, 4) || skip.relativeTarget() != seq.call.next) {
                seq.call.reject(FailureCode::UnsupportedControlFlow,
                                "unproven forward bounds or NULL guard for pointer load at " +
                                    hex(load.rva));
            }

            seq.seekForward(seq.call.next);
            const auto &increment = seq.expect("ADD64ri8");
            const auto &latch = seq.expect("CMP64rr");
            const auto &back = seq.take();
            if (reg(ops, increment, 0, 64) != cursor ||
                increment.inst.getOperand(2).getImm() != 8 || !comparesBounds(latch) ||
                !branch(back, 5) || back.relativeTarget() != load.rva ||
                (empty.relativeTarget() >= first.rva && empty.relativeTarget() < back.next)) {
                seq.call.reject(
                    FailureCode::UnsupportedControlFlow,
                    "unproven forward range increment or backedge for pointer load at " +
                        hex(load.rva));
            }

            std::optional<uint32_t> slotStore;
            // Leave unrelated store operands to normal address planning and diagnostics.
            if (hasStore &&
                previous.inst.getOperand(0).getReg() == load.inst.getOperand(1).getReg() &&
                address(ops.decodeAddress(previous, 0, true), cursor, {}, 1, 0)) {
                slotStore = previous.rva;
            }

            return {endpoint(seq, first, ops),
                    endpoint(seq, last, ops),
                    {},
                    ForwardTableProof{first.rva, last.rva, compare.rva, empty.rva, load.rva,
                                      test.rva, skip.rva, increment.rva, latch.rva, back.rva,
                                      cursor, limit, target, slotStore}};
        }

        // A returning CALL continues with a reload of the cell, its advance by one qword, the
        // next slot read through the reloaded cursor, the store of the advanced cursor and a
        // backedge to the CALL while the slot is nonzero. The fallthrough is the NULL exit.
        CursorLoopLatch cursorLatch(Sequence &seq, const InstructionOperands &ops,
                                    const CursorTableProof &proof) {
            seq.seekForward(seq.call.next);
            const auto &reload = seq.expect("MOV64rm");
            const auto &advance = seq.expect("LEA64r");
            const auto &load = seq.expect("MOV64rm");
            const auto &store = seq.expect("MOV64mr");
            const auto &test = seq.expect("TEST64rr");
            const auto &again = seq.take();
            const auto cursor = reg(ops, reload, 0, 64);
            const auto next = reg(ops, advance, 0, 64);

            if (ops.ripRva(reload, 1) != proof.cell || ops.ripRva(store, 0) != proof.cell ||
                cursor == rspIndex || next == rspIndex || cursor == next || next == proof.target ||
                !address(ops.decodeAddress(advance, 1, false), cursor, {}, 1, 8) ||
                !address(ops.decodeAddress(load, 1, true), cursor, {}, 1, 8) ||
                reg(ops, load, 0, 64) != proof.target || reg(ops, store, 5, 64) != next ||
                reg(ops, test, 0, 64) != proof.target || reg(ops, test, 1, 64) != proof.target ||
                !branch(again, 5) || again.relativeTarget() != seq.call.rva ||
                again.next != proof.exit) {
                seq.reject();
            }

            ops.decodeAddress(reload, 1, true);
            ops.decodeAddress(store, 0, true);
            return {reload.rva, advance.rva, load.rva, store.rva, test.rva, again.rva};
        }

        // The cell is ordinary writable guest storage. Its relocated initial value selects
        // the array that recovery inspects. Every traversal reads and writes the live cell.
        uint32_t initialCursor(const Step &call, uint32_t cell, const ParsedImage &image,
                               const ImageInitialization &init, llvm::ArrayRef<RvaRange> functions,
                               llvm::ArrayRef<RvaRange> loaderWrites) {
            const auto *section = image.sectionAtRva(cell);
            const RvaRange field{cell, uint64_t(cell) + 8};

            if (!section || !section->writableData() || section->shared || cell % 8 ||
                field.end > uint64_t(section->rva) + section->virtualSize ||
                field.end > image.module().sizeOfImage || image.overlapsDirectory(field) ||
                !rangesIn(functions, field).empty() || !rangesIn(loaderWrites, field).empty()) {
                call.reject(FailureCode::ImageMemory,
                            "invalid writable cursor cell at " + hex(cell));
            }

            init.validateRelocations(field);

            if (!init.exclusionsIn(field).empty()) {
                call.reject(FailureCode::ImageMemory, "unstable cursor cell at " + hex(cell));
            }

            return relocatedPointerRva(call, image.module(), init, cell, image.initialQword(cell));
        }

        void validateIncomingEdges(const RecoveredFunction &function, const Step &call,
                                   llvm::function_ref<bool(uint32_t)> protectedAddress,
                                   const std::set<std::pair<uint32_t, uint32_t>> &branches,
                                   std::optional<uint32_t> branchOnly = {}) {
            for (const auto &[leader, block] : function.graph) {
                const auto &last = block.steps.back();
                const auto bypass = llvm::find_if(block.successors, [&](uint32_t dest) {
                    const bool sequential =
                        last.next == dest && dest != branchOnly &&
                        (last.flow == Flow::Conditional || last.flow == Flow::Fallthrough);
                    return protectedAddress(dest) && !sequential &&
                           !branches.contains({last.rva, dest});
                });

                if (bypass != block.successors.end()) {
                    call.reject(FailureCode::UnsupportedControlFlow,
                                "edge bypasses bounded table proof from " + hex(last.rva) + " to " +
                                    hex(*bypass));
                }
            }
        }

        void reserveTableEntries(const BoundedTableCall &table, const Step &call, unsigned count,
                                 unsigned &remainingEntries, unsigned used = 0) {
            if (uint64_t(used) + count > win64::maxInitializerEntries) {
                if (table.sentinel()) {
                    call.reject(FailureCode::UnsupportedControlFlow,
                                "missing bounded table terminator at " + hex(table.last));
                }

                call.reject(FailureCode::UnsupportedControlFlow,
                            "bounded table count exceeds budget at " + hex(table.originRva()));
            }

            if (count > remainingEntries) {
                call.reject(FailureCode::UnsupportedControlFlow,
                            "bounded table entry budget exceeded at " + hex(table.originRva()));
            }

            // Discovery can continue at another site after a deferred failure.
            remainingEntries -= count;
        }

        unsigned initialCount(BoundedTableCall &table, const Step &call, const ParsedImage &image,
                              const ImageInitialization &init, uint64_t end,
                              llvm::function_ref<RvaRange(uint32_t)> slotRange) {
            if (auto *reverse = std::get_if<ReverseTableProof>(&table.proof)) {
                const auto origin = reverse->header;
                const auto head = slotRange(origin);
                init.validateRelocations(head);
                if (!init.exclusionsIn(head).empty() || !init.relocationsIn(head).empty()) {
                    call.reject(FailureCode::ImageMemory,
                                "unstable bounded table header at " + hex(origin));
                }

                const auto value = static_cast<uint32_t>(image.initialQword(origin));
                reverse->sentinel = value == UINT32_MAX;
                table.first = table.last = static_cast<uint32_t>(head.end);
                return value;
            }

            if (table.cursor()) {
                return 0;
            }

            if (table.last < table.first || table.last % 8 || table.last > end ||
                table.last > UINT64_MAX - image.module().imageBase) {
                call.reject(FailureCode::ImageMemory, "invalid forward pointer range [" +
                                                          hex(table.first) + ", " +
                                                          hex(table.last) + ")");
            }

            return (table.last - table.first) / 8;
        }

        uint64_t tableLimit(const BoundedTableCall &table, const Step &call,
                            const ParsedImage &image) {
            const auto origin = table.originRva();
            const auto eligible = [](const Section *section) {
                return section && !section->shared &&
                       (section->immutable() || section->writableData());
            };
            const auto *section = image.sectionAtRva(origin);

            if (!eligible(section) && table.forward() && table.first == table.last && origin) {
                // A linker endpoint can coincide with the start of an ineligible section.
                const auto *previous = image.sectionAtRva(origin - 1);

                if (previous && uint64_t(previous->rva) + previous->virtualSize == origin) {
                    section = previous;
                }
            }

            if (!eligible(section) || origin % 8 || image.advertisesDynamicRelocations()) {
                call.reject(FailureCode::ImageMemory,
                            "invalid guest pointer table at " + hex(origin));
            }

            return std::min<uint64_t>(uint64_t(section->rva) + section->virtualSize,
                                      image.module().sizeOfImage);
        }

        void readTable(BoundedTableCall &table, const Step &call, const ParsedImage &image,
                       const ImageInitialization &init, llvm::ArrayRef<RvaRange> functions,
                       unsigned &remainingEntries) try {
            const auto end = tableLimit(table, call, image);
            const auto slotRange = [&](uint32_t slot) {
                RvaRange field{slot, uint64_t(slot) + 8};
                if (field.end > end || !rangesIn(functions, field).empty()) {
                    call.reject(FailureCode::ImageMemory,
                                "invalid bounded table extent at " + hex(slot));
                }

                return field;
            };

            const auto count = initialCount(table, call, image, init, end, slotRange);
            const bool sentinel = table.sentinel();

            if (!sentinel) {
                reserveTableEntries(table, call, count, remainingEntries);
            }

            for (unsigned i = 0; sentinel || i < count; ++i) {
                const uint32_t slot = table.first + 8 * i;
                const auto field = slotRange(slot);
                const auto value = image.initialQword(slot);
                const bool nullSlot = !value && init.relocationsIn(field).empty();
                if (sentinel && !nullSlot) {
                    reserveTableEntries(table, call, 1, remainingEntries, i);
                }

                init.validateRelocations(field);
                if (nullSlot) {
                    if (!init.exclusionsIn(field).empty()) {
                        call.reject(FailureCode::ImageMemory,
                                    "unstable NULL table slot at " + hex(slot));
                    }

                    if (sentinel) {
                        break;
                    }
                } else {
                    table.targets.push_back(
                        relocatedPointerRva(call, image.module(), init, slot, value));
                }

                // Only a forward range has an independently proven end.
                if (!table.forward()) {
                    table.last = static_cast<uint32_t>(field.end);
                }
            }

            if (table.extent().begin < table.extent().end &&
                image.overlapsDirectory(table.extent())) {
                call.reject(FailureCode::ImageMemory,
                            "bounded pointer table overlaps a PE directory at " +
                                hex(table.originRva()));
            }

            llvm::sort(table.targets);
            table.targets.erase(std::unique(table.targets.begin(), table.targets.end()),
                                table.targets.end());
        } catch (InspectionError &error) {
            if (error.context.instructionRva != call.rva) {
                call.reject(error.kind, error.what());
            }

            throw;
        }

        // Walk back from a register CALL through NOP padding to a JE beyond the CALL, a
        // self-TEST of the target register, a qword load through the cursor register and the
        // RIP-relative load of the cursor cell.
        std::optional<CursorTableProof> cursorTablePrefix(const std::map<uint32_t, Step> &steps,
                                                          const Step &call,
                                                          const InstructionOperands &ops) {
            const auto lookup = [&](uint32_t rva, bool forward) {
                return decodedStep(steps, rva, forward);
            };
            Sequence seq{call, lookup, call.rva};
            const auto *guard = seq.nextStep();

            if (!guard || !branch(*guard, 4) || guard->relativeTarget() <= call.next ||
                !std::in_range<uint32_t>(guard->relativeTarget())) {
                return {};
            }

            const auto *test = seq.nextStep();
            const auto *load = test ? seq.nextStep() : nullptr;
            const auto *source = load ? seq.nextStep() : nullptr;

            if (!source || test->opcode != "TEST64rr" || load->opcode != "MOV64rm" ||
                source->opcode != "MOV64rm") {
                return {};
            }

            const auto cell = ops.ripRva(*source, 1);
            const auto target = reg(ops, call, 0, 64);
            const auto cursor = reg(ops, *source, 0, 64);

            if (!cell || !std::in_range<uint32_t>(*cell) || cursor == rspIndex ||
                target == rspIndex ||
                !address(ops.decodeAddress(*load, 1, true), cursor, {}, 1, 0) ||
                reg(ops, *load, 0, 64) != target || reg(ops, *test, 0, 64) != target ||
                reg(ops, *test, 1, 64) != target) {
                return {};
            }

            ops.decodeAddress(*source, 1, true);
            const auto exit = static_cast<uint32_t>(guard->relativeTarget());
            return CursorTableProof{static_cast<uint32_t>(*cell),
                                    source->rva,
                                    load->rva,
                                    test->rva,
                                    guard->rva,
                                    exit,
                                    target};
        }

        // Prefix evidence identifies the cell and the entry load even when the initial cell or
        // a slot fails validation.
        BoundedTableCall cursorTable(Sequence &seq, const std::map<uint32_t, Step> &steps,
                                     const InstructionOperands &ops, const ParsedImage &image,
                                     const ImageInitialization &init,
                                     llvm::ArrayRef<RvaRange> functions,
                                     llvm::ArrayRef<RvaRange> loaderWrites,
                                     unsigned &remainingEntries) {
            const auto &call = seq.call;
            const auto prefix = cursorTablePrefix(steps, call, ops);

            if (!prefix) {
                seq.reject();
            }

            BoundedTableCall table{0, 0, {}, *prefix};

            try {
                table.first =
                    initialCursor(call, prefix->cell, image, init, functions, loaderWrites);
                table.last = table.first;
                readTable(table, call, image, init, functions, remainingEntries);
            } catch (const InspectionError &error) {
                auto attributed =
                    error.context.instructionRva == call.rva
                        ? error
                        : call.errorAtInstruction(error.kind, error.what(), error.context);
                attributed.context.cursorCellRva = prefix->cell;
                attributed.context.pointerLoadRva = prefix->pointerLoad;
                throw attributed;
            }

            return table;
        }

        // Only a returning target makes the loop update reachable. Without one, every address
        // after the cursor load and before the NULL exit remains protected.
        void validateCursorLoop(const RecoveredFunction &function, const Step &call, Sequence &seq,
                                const InstructionOperands &ops, CursorTableProof &cursor) {
            std::set<std::pair<uint32_t, uint32_t>> branches;

            if (call.flow != Flow::TerminalCall) {
                cursor.latch = cursorLatch(seq, ops, cursor);
                branches.emplace(cursor.latch->backedge, call.rva);
            }

            const auto protectedAddress = [&](uint32_t rva) {
                return rva > cursor.cursorLoad && rva < cursor.exit;
            };

            if (protectedAddress(function.entry)) {
                seq.reject();
            }

            validateIncomingEdges(function, call, protectedAddress, branches);
        }
    } // namespace

    bool hasCursorTablePrefix(const std::map<uint32_t, Step> &steps, const Step &call,
                              const InstructionOperands &operands) {
        return cursorTablePrefix(steps, call, operands).has_value();
    }

    BoundedTableCall recoverTableCall(const std::map<uint32_t, Step> &steps, const Step &call,
                                      const InstructionOperands &ops, const ParsedImage &image,
                                      const ImageInitialization &init,
                                      llvm::ArrayRef<RvaRange> functions,
                                      llvm::ArrayRef<RvaRange> loaderWrites,
                                      unsigned &remainingEntries) try {
        const auto lookup = [&](uint32_t rva, bool forward) {
            return decodedStep(steps, rva, forward);
        };
        Sequence seq{call, lookup, call.rva};
        BoundedTableCall table{};

        if (call.tableCandidate == Step::TableCandidate::Cursor) {
            table = cursorTable(seq, steps, ops, image, init, functions, loaderWrites,
                                remainingEntries);
        } else if (call.isRegisterCall()) {
            table = forwardLoop(seq, ops);
        } else {
            table = reverseLoop(seq, ops, image, init);
        }

        try {
            // A cursor table read its slots while it still owned prefix-only diagnostics.
            if (!table.cursor()) {
                readTable(table, call, image, init, functions, remainingEntries);
            }

            const auto extent = table.extent();
            if (extent.begin < extent.end && !rangesIn(loaderWrites, extent).empty()) {
                call.reject(FailureCode::ImageMemory,
                            "loader write overlaps bounded table at " + hex(table.originRva()));
            }
        } catch (InspectionError &error) {
            table.annotate(error.context);
            throw;
        }

        return table;
    } catch (InspectionError &error) {
        if (error.context.instructionRva != call.rva) {
            call.reject(error.kind, error.what());
        }
        throw;
    }

    void validateTableLoop(const RecoveredFunction &function, const Step &call,
                           BoundedTableCall &table, const InstructionOperands &ops) try {
        const auto lookup = [&](uint32_t rva, bool forward) -> const Step * {
            if (!forward && !rva) {
                return nullptr;
            }
            return function.instructionContaining(forward ? rva : rva - 1);
        };
        Sequence seq{call, lookup, call.rva};

        if (auto *cursor = std::get_if<CursorTableProof>(&table.proof)) {
            validateCursorLoop(function, call, seq, ops, *cursor);
            return;
        }

        if (const auto *forward = table.forward()) {
            const auto end = function.instructionContaining(forward->backedge)->next;
            const auto protectedAddress = [&](uint32_t rva) {
                return rva > forward->firstDefinition && rva < end;
            };

            if (protectedAddress(function.entry)) {
                seq.reject();
            }

            validateIncomingEdges(
                function, call, protectedAddress,
                {{forward->backedge, forward->pointerLoad}, {forward->nullBranch, call.next}});
            return;
        }

        const auto &reverse = *table.reverse();
        const auto loop = prefix(seq, ops);
        const auto scanner = scan(seq, loop, ops);
        uint32_t end = call.next;
        std::set<std::pair<uint32_t, uint32_t>> branches{{loop.sentinelBranch.rva, scanner.start},
                                                         {scanner.finish, reverse.zeroGuard},
                                                         {scanner.backedge, scanner.increment}};
        if (call.flow != Flow::TerminalCall) {
            seq.seekForward(call.next);
            const auto &sub = seq.expect("SUB64ri8");
            const auto &compare = seq.expect("CMP64rr");
            const auto &again = seq.take();
            if (reg(ops, sub, 0, 64) != loop.cursor || sub.inst.getOperand(2).getImm() != 8 ||
                reg(ops, compare, 0, 64) != loop.cursor || reg(ops, compare, 1, 64) != loop.limit ||
                !branch(again, 5) || again.relativeTarget() != call.rva ||
                loop.empty.relativeTarget() != again.next) {
                seq.reject();
            }
            branches.emplace(again.rva, call.rva);
            end = again.next;
        }
        const auto protectedAddress = [&](uint32_t rva) {
            return (rva > reverse.baseDefinition && rva < end) ||
                   (rva >= scanner.start && rva < scanner.end);
        };
        if (protectedAddress(function.entry) ||
            protectedAddress(static_cast<uint32_t>(loop.empty.relativeTarget())) ||
            (reverse.baseDefinition < scanner.end && scanner.start < end)) {
            seq.reject();
        }

        validateIncomingEdges(function, call, protectedAddress, branches, scanner.start);
    } catch (InspectionError &error) {
        table.annotate(error.context);
        throw;
    }
} // namespace forge::x86
