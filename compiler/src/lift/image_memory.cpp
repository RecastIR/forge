#include "lift/image_memory.h"
#include "target/native_abi.h"

#include "forge/guest_range.h"
#include "forge/process.h"
#include "lift/address_fact.h"
#include "lift/executable.h"
#include "lift/memory.h"
#include "lift/recovery.h"

#include "llvm/IR/Intrinsics.h"
#include "llvm/IR/Module.h"
#include "llvm/Transforms/Utils/ModuleUtils.h"

namespace forge::x86 {
    using namespace llvm;

    namespace {
        constexpr uint64_t executableLimit = 8ULL * 1024 * 1024;
        constexpr uint64_t moduleLimit = 32ULL * 1024 * 1024;
        constexpr uint64_t writableLimit = 256ULL * 1024 * 1024;
        constexpr auto stackRange =
            GuestRange::fromOffset({GuestMemory::base}, 0, GuestMemory::capacity).value();

        size_t stringTerminator(StringRef bytes, bool &literal) {
            const size_t zero = bytes.find('\0');
            literal = literal && !bytes.take_front(zero).contains('%');
            return zero;
        }

        Constant *immutableBytes(LLVMContext &context, const ImageBytes &bytes, uint64_t length) {
            SmallVector<Constant *> parts;
            uint64_t pos = bytes.prefix.size();

            if (pos) {
                parts.push_back(ConstantDataArray::getString(context, bytes.prefix, false));
            }

            auto zeros = [&](uint64_t count) {
                if (count) {
                    auto *type = ArrayType::get(Type::getInt8Ty(context), count);
                    parts.push_back(ConstantAggregateZero::get(type));
                }
            };

            for (const auto &fragment : bytes.tail) {
                zeros(fragment.offset - pos);
                parts.push_back(ConstantDataArray::getString(context, fragment.bytes, false));
                pos = fragment.offset + fragment.bytes.size();
            }

            zeros(length - pos);
            return parts.size() == 1 ? parts.front() : ConstantStruct::getAnon(parts, true);
        }

        void initializeBytes(IRBuilder<> &init, GlobalVariable *backing, uint64_t offset,
                             StringRef bytes) {
            if (bytes.empty() || llvm::all_of(bytes, [](char byte) { return byte == 0; })) {
                return;
            }

            auto &module = *backing->getParent();

            if (!init.GetInsertBlock()) {
                auto *type = FunctionType::get(init.getVoidTy(), false);
                auto *ctor = Function::Create(type, GlobalValue::InternalLinkage,
                                              "forge_image_initialize", module);
                init.SetInsertPoint(BasicBlock::Create(init.getContext(), "initialize", ctor));
            }

            auto *ptr = init.CreateInBoundsGEP(init.getInt8Ty(), backing, init.getInt64(offset));
            auto *data = ConstantDataArray::getString(init.getContext(), bytes, false);

            // Keep large virtual tails in Mach-O zerofill. Folding a constructor's
            // writes into a mixed initializer would materialize the entire virtual tail.
            backing->setExternallyInitialized(true);

            if (bytes.size() <= sizeof(uint64_t)) {
                init.CreateAlignedStore(data, ptr, Align(1));
            } else {
                auto *source =
                    new GlobalVariable(module, data->getType(), true, GlobalValue::PrivateLinkage,
                                       data, "image.initialized");
                source->setUnnamedAddr(GlobalValue::UnnamedAddr::Global);
                init.CreateMemCpy(ptr, Align(1), source, Align(1), bytes.size());
            }
        }

        GlobalVariable *embed(llvm::Module &module, IRBuilder<> &init, RvaRange range,
                              bool writable, const ImageBytes &bytes) {
            auto &context = module.getContext();
            const auto length = range.end - range.begin;
            const bool hasWritableTail = writable && bytes.prefix.size() < length;
            Constant *data = nullptr;

            if (hasWritableTail) {
                auto *type = ArrayType::get(Type::getInt8Ty(context), length);
                data = ConstantAggregateZero::get(type);
            } else {
                data = immutableBytes(context, bytes, length);
            }

            auto *global =
                new GlobalVariable(module, data->getType(), !writable, GlobalValue::PrivateLinkage,
                                   data, "image_" + utohexstr(range.begin, true));
            global->setAlignment(Align(1));

            if (hasWritableTail) {
                initializeBytes(init, global, 0, bytes.prefix);

                for (const auto &fragment : bytes.tail) {
                    initializeBytes(init, global, fragment.offset, fragment.bytes);
                }
            }

            return global;
        }

        void finishCheckedInitialization(IRBuilder<> &ir, BasicBlock *body) {
            auto *function = body->getParent();
            auto *state = new GlobalVariable(*function->getParent(), ir.getInt8Ty(), false,
                                             GlobalValue::PrivateLinkage, ir.getInt8(0),
                                             "image.initialized.once");
            auto *entry = BasicBlock::Create(ir.getContext(), "entry", function, body);
            auto *claim = BasicBlock::Create(ir.getContext(), "claim", function, body);
            auto *wait = BasicBlock::Create(ir.getContext(), "wait", function);
            auto *done = BasicBlock::Create(ir.getContext(), "done", function);

            // The initializer writes only this module's backing and never calls guest code.
            // Every admitted caller observes the completed prefix and relocation fragments.
            ir.CreateAlignedStore(ir.getInt8(2), state, Align(1))
                ->setAtomic(AtomicOrdering::Release);
            ir.CreateBr(done);
            auto ready = [&] {
                auto *value = ir.CreateAlignedLoad(ir.getInt8Ty(), state, Align(1));
                value->setAtomic(AtomicOrdering::Acquire);
                return ir.CreateICmpEQ(value, ir.getInt8(2));
            };

            ir.SetInsertPoint(entry);
            ir.CreateCondBr(ready(), done, claim);
            ir.SetInsertPoint(claim);
            auto *won =
                ir.CreateAtomicCmpXchg(state, ir.getInt8(0), ir.getInt8(1), Align(1),
                                       AtomicOrdering::Monotonic, AtomicOrdering::Monotonic);
            ir.CreateCondBr(ir.CreateExtractValue(won, 1), body, wait);
            ir.SetInsertPoint(wait);
            ir.CreateCondBr(ready(), done, wait);
            ir.SetInsertPoint(done);
            ir.CreateRetVoid();
        }

        void finishInitialization(IRBuilder<> &init, IRBuilderBase &entryIR, bool checked) {
            auto *body = init.GetInsertBlock();

            if (!body) {
                return;
            }

            auto *function = body->getParent();
            entryIR.CreateCall(function);

            if (checked) {
                finishCheckedInitialization(init, body);
                return;
            }

            // A host constructor may invoke the public wrapper before our native constructor.
            // Both paths call the same guarded routine and preserve any state written by the first.
            appendToGlobalCtors(*function->getParent(), function, 65535);
            auto *ready = new GlobalVariable(*function->getParent(), init.getInt1Ty(), false,
                                             GlobalValue::PrivateLinkage, init.getFalse(),
                                             "image.initialized.once");
            ready->setExternallyInitialized(true);
            auto *entry = BasicBlock::Create(init.getContext(), "entry", function, body);
            auto *done = BasicBlock::Create(init.getContext(), "done", function);
            init.CreateStore(init.getTrue(), ready);
            init.CreateBr(done);
            init.SetInsertPoint(entry);
            auto *initialized = init.CreateLoad(init.getInt1Ty(), ready);
            init.CreateCondBr(initialized, done, body);
            init.SetInsertPoint(done);
            init.CreateRetVoid();
        }

        // Find the last interval start at or below the unsigned guest address. Section
        // validation and span merging guarantee disjoint intervals in ascending order.
        Value *findInterval(IRBuilder<> &ir, GlobalVariable *table, StructType *row,
                            BasicBlock *fault) {
            auto *entry = ir.GetInsertBlock();
            auto *function = entry->getParent();
            auto *loop = BasicBlock::Create(ir.getContext(), "range", function);
            auto *exit = BasicBlock::Create(ir.getContext(), "range.end", function);
            auto *candidate = BasicBlock::Create(ir.getContext(), "candidate", function);
            auto count = cast<ArrayType>(table->getValueType())->getNumElements();
            ir.CreateBr(loop);

            ir.SetInsertPoint(loop);
            auto *low = ir.CreatePHI(ir.getInt64Ty(), 2, "low");
            auto *high = ir.CreatePHI(ir.getInt64Ty(), 2, "high");
            low->addIncoming(ir.getInt64(0), entry);
            high->addIncoming(ir.getInt64(count), entry);
            auto *half = ir.CreateLShr(ir.CreateSub(high, low), 1);
            auto *mid = ir.CreateAdd(low, half, "mid");
            auto *probe = ir.CreateInBoundsGEP(row, table, mid);
            auto *base = ir.CreateLoad(ir.getInt64Ty(), ir.CreateStructGEP(row, probe, 0));
            auto *before = ir.CreateICmpULT(function->getArg(0), base);
            auto *nextLow = ir.CreateSelect(before, low, ir.CreateAdd(mid, ir.getInt64(1)));
            auto *nextHigh = ir.CreateSelect(before, mid, high);
            low->addIncoming(nextLow, loop);
            high->addIncoming(nextHigh, loop);
            ir.CreateCondBr(ir.CreateICmpULT(nextLow, nextHigh), loop, exit);

            ir.SetInsertPoint(exit);
            ir.CreateCondBr(ir.CreateICmpNE(nextLow, ir.getInt64(0)), candidate, fault);

            ir.SetInsertPoint(candidate);
            return ir.CreateSub(nextLow, ir.getInt64(1));
        }

        // Fold known immutable accesses to a module constant. Writable bytes always come
        // from the live region table shared by the process and its native services.
        Value *processRegionBytes(IRBuilder<> &ir, GlobalVariable *backings, Value *backingIndex,
                                  Value *backingOffset, Value *regions, Value *regionIndex) {
            auto *backingType = cast<StructType>(backings->getValueType()->getArrayElementType());
            auto *backing = ir.CreateInBoundsGEP(backingType, backings, backingIndex);
            auto *immutable =
                ir.CreateLoad(ir.getPtrTy(), ir.CreateStructGEP(backingType, backing, 1));
            auto *initialBytes = ir.CreateGEP(ir.getInt8Ty(), immutable, backingOffset);

            auto *materialized = nativeStruct(
                ir.getContext(), "forge_rt_image_region",
                {ir.getInt64Ty(), ir.getInt64Ty(), ir.getPtrTy(), ir.getInt32Ty(), ir.getPtrTy()});
            auto *liveRow = ir.CreateInBoundsGEP(materialized, regions, regionIndex);
            auto *liveBytes =
                ir.CreateLoad(ir.getPtrTy(), ir.CreateStructGEP(materialized, liveRow, 2));
            return ir.CreateSelect(ir.CreateIsNull(immutable), liveBytes, initialBytes);
        }

        Function *resolver(llvm::Module &module, GlobalVariable *table, bool checked,
                           GlobalVariable *processBackings = nullptr) {
            IRBuilder<> ir(module.getContext());
            SmallVector<Type *, 4> parameters{ir.getInt64Ty(), ir.getInt64Ty(), ir.getInt1Ty()};
            if (processBackings) {
                parameters.push_back(ir.getPtrTy());
            }

            auto *type = FunctionType::get(ir.getPtrTy(), parameters, false);
            auto *function =
                Function::Create(type, GlobalValue::InternalLinkage, "forge_image_address", module);
            auto *entry = BasicBlock::Create(module.getContext(), "entry", function);
            auto *found = BasicBlock::Create(module.getContext(), "mapped", function);
            auto *fault = BasicBlock::Create(module.getContext(), "fault", function);
            auto *row = cast<StructType>(table->getValueType()->getArrayElementType());

            ir.SetInsertPoint(entry);
            auto *index = findInterval(ir, table, row, fault);
            auto *record = ir.CreateInBoundsGEP(row, table, index);
            auto loadField = [&](unsigned field) {
                return ir.CreateLoad(row->getElementType(field),
                                     ir.CreateStructGEP(row, record, field));
            };
            auto *base = loadField(0);
            auto *size = loadField(1);
            auto *width = function->getArg(1);
            auto *offset = ir.CreateSub(function->getArg(0), base);
            auto *fits = ir.CreateICmpULE(offset, ir.CreateSub(size, width));
            Value *writable = loadField(processBackings ? 4 : 3);

            if (checked) {
                writable = ir.CreateIsNotNull(ir.CreateAnd(writable, ir.getInt32(FORGE_RT_WRITE)));
            }

            auto *permitted = ir.CreateOr(ir.CreateNot(function->getArg(2)), writable);
            auto *inRange = ir.CreateAnd(ir.CreateICmpUGE(size, width), fits);
            ir.CreateCondBr(ir.CreateAnd(inRange, permitted), found, fault);

            ir.SetInsertPoint(found);
            auto *bytes = processBackings
                              ? processRegionBytes(ir, processBackings, loadField(2), loadField(3),
                                                   function->getArg(3), index)
                              : loadField(2);
            ir.CreateRet(ir.CreateInBoundsGEP(ir.getInt8Ty(), bytes, offset));

            ir.SetInsertPoint(fault);
            if (processBackings) {
                ir.CreateRet(ConstantPointerNull::get(ir.getPtrTy()));
            } else {
                ir.CreateIntrinsic(Intrinsic::trap, {});
                ir.CreateUnreachable();
            }

            return function;
        }

        GlobalVariable *artifactConstant(llvm::Module &module, Constant *data, StringRef name) {
            auto *global = new GlobalVariable(module, data->getType(), true,
                                              GlobalValue::PrivateLinkage, data, name);
            global->setUnnamedAddr(GlobalValue::UnnamedAddr::Global);
            return global;
        }

        Constant *artifactTable(llvm::Module &module, ArrayRef<Constant *> records,
                                StringRef name) {
            if (records.empty()) {
                return ConstantPointerNull::get(PointerType::getUnqual(module.getContext()));
            }

            auto *type = ArrayType::get(records.front()->getType(), records.size());
            return artifactConstant(module, ConstantArray::get(type, records), name);
        }

        Constant *processBacking(llvm::Module &module, IRBuilder<> &ir, uint64_t size,
                                 const ImageBytes &bytes, bool writable) {
            auto *null = ConstantPointerNull::get(ir.getPtrTy());

            if (!writable) {
                auto *immutable = artifactConstant(
                    module, immutableBytes(module.getContext(), bytes, size), "image.immutable");
                return nativeConstant(ir.getContext(), "forge_rt_backing",
                                      {ir.getInt64(size), immutable, null, ir.getInt64(0)});
            }

            // The runtime zero-fills the virtual extent. Store only the initialized PE
            // prefix and relocated fragments, including when a large BSS tail is present.
            SmallVector<Constant *> fragments;
            auto add = [&](uint64_t offset, StringRef source) {
                if (llvm::all_of(source, [](char byte) { return byte == 0; })) {
                    return;
                }

                auto *data = ConstantDataArray::getString(module.getContext(), source, false);
                fragments.push_back(
                    nativeConstant(ir.getContext(), "forge_rt_fragment",
                                   {ir.getInt64(offset), ir.getInt64(source.size()),
                                    artifactConstant(module, data, "image.fragment.bytes")}));
            };
            add(0, bytes.prefix);

            for (const auto &fragment : bytes.tail) {
                add(fragment.offset, fragment.bytes);
            }

            return nativeConstant(ir.getContext(), "forge_rt_backing",
                                  {ir.getInt64(size), null,
                                   artifactTable(module, fragments, "image.fragments"),
                                   ir.getInt64(fragments.size())});
        }

        struct ProtectionMetadata {
            SmallVector<Constant *> sections, loaderPages;
            bool refinesSection = false;
        };

        void appendLoaderPages(ProtectionMetadata &metadata, RvaRange section,
                               ArrayRef<RvaRange> writes, IRBuilder<> &ir) {
            constexpr uint64_t mask = FORGE_RT_GUEST_PAGE_SIZE - 1;
            std::vector<RvaRange> pages;
            for (const auto write : writes) {
                const auto first = std::max(section.begin, write.begin) & ~mask;
                const auto last = (std::min(section.end, write.end) - 1) | mask;
                pages.push_back({first, last + 1});
            }

            const auto runs = mergeRanges(std::move(pages));
            metadata.refinesSection |= runs.size() > 1 || runs.front().begin > section.begin ||
                                       runs.back().end < section.end;
            for (const auto run : runs) {
                metadata.loaderPages.push_back(
                    nativeConstant(ir.getContext(), "forge_rt_loader_pages",
                                   {ir.getInt32(static_cast<uint32_t>(run.begin)),
                                    ir.getInt32(static_cast<uint32_t>((run.end - 1) & ~mask))}));
            }
        }

        ProtectionMetadata protectionSections(const ParsedImage &image, IRBuilder<> &ir,
                                              bool query) {
            SmallVector<const Section *> ordered;
            for (const auto &section : image.module().sections) {
                if (section.virtualSize) {
                    ordered.push_back(&section);
                }
            }
            std::ranges::sort(ordered, {}, &Section::rva);

            const RelocationIndex relocations(image.module().relocations);
            auto writes = query ? image.loaderWrittenRanges() : std::vector<RvaRange>{};
            const auto fixups = relocations.footprints();
            writes.insert(writes.end(), fixups.begin(), fixups.end());
            writes = mergeRanges(std::move(writes));
            ProtectionMetadata metadata;
            for (const auto *section : ordered) {
                const RvaRange extent{section->rva, uint64_t{section->rva} + section->virtualSize};
                const auto affected = rangesIn(writes, extent);
                const uint32_t flags =
                    (affected.empty() ? 0U : FORGE_RT_LOADER_MAY_WRITE) |
                    (section->permissions[0] == 'r' ? FORGE_RT_READ : 0U) |
                    (section->permissions[1] == 'w' ? FORGE_RT_WRITE : 0U) |
                    (section->permissions[2] == 'x' ? FORGE_RT_EXECUTE : 0U) |
                    (section->shared || section->discardable || section->noncached
                         ? FORGE_RT_FIXED_PROTECTION
                         : 0U);
                if (query &&
                    flags == (FORGE_RT_READ | FORGE_RT_WRITE | FORGE_RT_LOADER_MAY_WRITE) &&
                    section->rva % FORGE_RT_GUEST_PAGE_SIZE == 0) {
                    appendLoaderPages(metadata, extent, affected, ir);
                }
                metadata.sections.push_back(
                    nativeConstant(ir.getContext(), "forge_rt_section_protection",
                                   {ir.getInt32(section->rva), ir.getInt32(section->virtualSize),
                                    ir.getInt32(flags)}));
            }
            return metadata;
        }

        SmallVector<Constant *>
        processImports(llvm::Module &module,
                       const std::set<std::pair<std::string_view, std::string_view>> &required) {
            IRBuilder<> ir(module.getContext());
            SmallVector<Constant *> imports;

            for (const auto &[dll, name] : required) {
                imports.push_back(
                    nativeConstant(ir.getContext(), "forge_rt_import",
                                   {ir.CreateGlobalString(dll, "service.dll", 0, &module),
                                    ir.CreateGlobalString(name, "service.name", 0, &module)}));
            }

            return imports;
        }

        struct EmittedImportSlots {
            SmallVector<Constant *> data;
            SmallVector<Constant *> functions;
        };

        EmittedImportSlots
        emitImportSlots(llvm::Module &module, uint64_t loadBase,
                        const std::map<uint32_t, uint32_t> &dataImports,
                        const std::map<uint32_t, const win64::ServiceBinding *> &functionImports,
                        SmallVectorImpl<Constant *> &storage,
                        SmallVectorImpl<forge_rt_region_template> &rows) {
            EmittedImportSlots slots;
            const auto count = dataImports.size() + functionImports.size();
            if (!count) {
                return slots;
            }

            IRBuilder<> ir(module.getContext());
            const auto index = storage.size();
            storage.push_back(processBacking(module, ir, count * importSlotWidth, {}, true));
            for (const auto &[rva, kind] : dataImports) {
                rows.push_back({loadBase + rva, importSlotWidth, index,
                                slots.data.size() * importSlotWidth, FORGE_RT_READ});
                slots.data.push_back(nativeConstant(ir.getContext(), "forge_rt_data_import",
                                                    {ir.getInt32(rva), ir.getInt32(kind)}));
            }

            for (const auto &[rva, service] : functionImports) {
                const auto offset = (slots.data.size() + slots.functions.size()) * importSlotWidth;
                rows.push_back({loadBase + rva, importSlotWidth, index, offset, FORGE_RT_READ});
                auto *target = nativeConstant(
                    ir.getContext(), "forge_rt_import",
                    {ir.CreateGlobalString(service->dll, "service.dll", 0, &module),
                     ir.CreateGlobalString(service->name, "service.name", 0, &module)});
                slots.functions.push_back(nativeConstant(
                    ir.getContext(), "forge_rt_function_import", {ir.getInt32(rva), target}));
            }

            std::ranges::sort(rows, {}, &forge_rt_region_template::start);
            return slots;
        }

        bool validImportPointerSlot(const ParsedImage &image, uint32_t rva,
                                    const RelocationIndex &relocations) {
            const auto *section = image.sectionAtRva(rva);
            const uint64_t end = uint64_t(rva) + importSlotWidth;
            return section && !section->discardable && section->permissions[0] == 'r' &&
                   section->permissions[2] != 'x' &&
                   end <= uint64_t(section->rva) + section->virtualSize &&
                   !relocations.firstOverlap({rva, end});
        }

        std::map<uint32_t, uint32_t> dataImportSlots(const ParsedImage &image,
                                                     const RelocationIndex &relocations) {
            std::map<uint32_t, uint32_t> slots;

            for (const auto &descriptor : image.importBindings().entries()) {
                for (size_t i = 0; i < descriptor.symbols.size(); ++i) {
                    const auto &symbol = descriptor.symbols[i];
                    const auto kind = crtDataExport(descriptor, symbol);
                    if (!kind) {
                        continue;
                    }

                    const auto rva =
                        descriptor.addressTableRva + static_cast<uint32_t>(i * importSlotWidth);
                    if (!validImportPointerSlot(image, rva, relocations)) {
                        InspectionError failure("invalid data import slot for " + descriptor.name +
                                                    "!" + symbol.name + " at RVA " + hex(rva),
                                                FailureCode::ExecutableStartup);
                        failure.context.importDll = descriptor.name;
                        failure.context.importSymbol = symbol.name;
                        failure.context.importSlot = rva;
                        throw failure;
                    }

                    slots.emplace(rva, *kind);
                }
            }
            return slots;
        }
    } // namespace

    ImageMemory::ImageMemory(const ParsedImage &image, uint64_t guestLoadBase, bool checkedMemory,
                             EntryMode mode)
        : source(image), loadBase(guestLoadBase),
          executableHeaders(mode == EntryMode::PeEntry ? image.headerBytes() : StringRef{}) {
        if (mode == EntryMode::PeEntry) {
            dataImports =
                dataImportSlots(image, importRelocations.emplace(image.module().relocations));
        }
        if (checkedMemory) {
            // The process reserves the entire image, even when no resolver rows are emitted.
            const auto size = image.module().sizeOfImage;
            const auto reservation = GuestRange::fromOffset({loadBase}, 0, size);

            if (!reservation) {
                throw InspectionError("checked image reservation at VA " + hex(loadBase) +
                                          " with SizeOfImage " + hex(size) +
                                          " overflows the guest address space",
                                      FailureCode::ImageMemory);
            }

            overlapsStack = reservation->overlaps(stackRange);
            return;
        }

        overlapsStack = llvm::any_of(image.module().sections, [&](const Section &section) {
            if (section.virtualSize == 0) {
                return false;
            }

            // validateGuestBase checked the extent of every nonempty section.
            const auto range =
                GuestRange::fromOffset({guestLoadBase}, section.rva, section.virtualSize).value();
            return range.overlaps(stackRange);
        });
    }

    const ImageInitialization &ImageMemory::contents() {
        if (!initialization) {
            initialization = source.imageInitialization(executableDataSlots);
        }

        return *initialization;
    }

    void ImageMemory::addressTaken(const Step &step, uint64_t va) {
        const auto *section = source.sectionAtRva(va - loadBase);

        if (section && section->immutable() && section->permissions[2] == 'x') {
            const RvaRange extent{section->rva, uint64_t(section->rva) + section->virtualSize};
            executable.try_emplace(section->rva, Span{section, extent, &step});
        }
    }

    void ImageMemory::checkStackMapping(const Step &step) const {
        if (overlapsStack) {
            step.reject(FailureCode::ImageMemory,
                        "PE image overlaps the guest stack [" + hex(GuestMemory::base) + ", " +
                            hex(GuestMemory::base + GuestMemory::capacity) +
                            ") at selected image base " + hex(loadBase) + " with SizeOfImage " +
                            hex(source.module().sizeOfImage));
        }
    }

    void ImageMemory::boundedTable(const Step &step, const BoundedTableCall &table) {
        const auto extent = table.extent();
        if (extent.end > UINT64_MAX - loadBase) {
            step.reject(FailureCode::ImageMemory,
                        "bounded table overflows the selected guest address space");
        }

        if (!table.reverse() && ((loadBase + extent.begin) % 8 || (loadBase + extent.end) % 8)) {
            const std::string form =
                table.cursor() ? "unaligned cursor table" : "unaligned forward pointer range";
            step.reject(FailureCode::ImageMemory,
                        form + " at selected image base " + hex(loadBase));
        }

        if (extent.begin == extent.end) {
            return;
        }

        const auto &section = *source.sectionAtRva(extent.begin);
        if (section.permissions[2] == 'x') {
            for (uint32_t slot = table.first; slot < table.last; slot += 8) {
                executableDataSlots.insert(slot);
            }
        }
        select(step, section, table.extent());
    }

    void ImageMemory::initializerTable(const Step &step, uint32_t first, uint32_t last) {
        if (last > UINT64_MAX - loadBase) {
            step.reject(FailureCode::ImageMemory,
                        "initializer table endpoint overflows the selected guest address space");
        }
        if (first != last) {
            serviceArgument(step, loadBase + first, {win64::Value::Address, win64::Access::Input},
                            last - first);
        }
    }

    std::optional<uint64_t> ImageMemory::firstImmutableNul(RvaRange range, bool &literal) {
        const auto &view = contents();
        auto holes = view.exclusionsIn(range);
        for (auto pos = range.begin; pos < range.end;) {
            if (!holes.empty() && holes.front().begin <= pos) {
                literal = false;
                pos = holes.front().end;
                holes = holes.drop_front();
                continue;
            }

            // Examine a bounded window of loader-visible bytes, including any
            // relocated fragments in the otherwise zero-filled virtual tail.
            const auto end =
                std::min({range.end, pos + 4096, holes.empty() ? range.end : holes.front().begin});
            auto bytes = source.imageBytes({pos, end}, view, loadBase);
            bytes.prefix.resize(end - pos, '\0');
            for (const auto &fragment : bytes.tail) {
                bytes.prefix.replace(fragment.offset, fragment.bytes.size(), fragment.bytes);
            }

            if (const auto zero = stringTerminator(bytes.prefix, literal);
                zero != StringRef::npos) {
                return pos + zero;
            }
            pos = end;
        }
        return std::nullopt;
    }

    ImageMemory::InputExtent ImageMemory::contiguousInputExtent(uint64_t rva, uint64_t limit,
                                                                InputScan scan) {
        const bool string = scan != InputScan::Bytes;
        bool literal = scan == InputScan::LiteralFormat;
        uint64_t end = std::max<uint64_t>(rva, executableHeaders.size());
        if (string && rva < end) {
            const auto zero = stringTerminator(executableHeaders.substr(rva, limit), literal);
            if (zero != StringRef::npos) {
                return {zero + 1, literal};
            }
        }

        while (end - rva < limit) {
            const auto *section = source.sectionAtRva(end);
            if (!section || (!section->writableData() &&
                             (!section->immutable() || section->permissions[2] == 'x'))) {
                break;
            }

            const auto sectionEnd = uint64_t(section->rva) + section->virtualSize;
            const auto next = end + std::min(sectionEnd - end, limit - (end - rva));
            if (string && section->immutable()) {
                if (const auto zero = firstImmutableNul({end, next}, literal)) {
                    return {*zero - rva + 1, literal};
                }
            } else {
                literal = false;
            }
            end = next;
        }
        return {std::min(end - rva, limit), false};
    }

    void ImageMemory::formattedInputs(const Step &step, ArrayRef<uint64_t> formats) {
        if (serviceRead) {
            return;
        }

        // An unknown format can consume a slot containing a pointer to any eligible PE data.
        if (formats.empty()) {
            serviceRead = &step;
            return;
        }

        constexpr auto format = win64::crtVfprintf.arguments[1];
        for (const auto va : formats) {
            const auto extent =
                contiguousInputExtent(va - loadBase, format.size, InputScan::LiteralFormat);
            if (!extent.literal) {
                serviceRead = &step;
                return;
            }

            serviceArgument(step, va, format, extent.size);
        }
    }

    bool ImageMemory::selectDynamicServiceArgument(const Step &step,
                                                   const win64::Argument &argument) {
        switch (argument.extent) {
        case win64::Extent::Fixed:
        case win64::Extent::CountArgument:
        case win64::Extent::ElementProduct:
        case win64::Extent::CString:
        case win64::Extent::Utf16String:
        case win64::Extent::Utf16Capacity:
            break;
        default:
            return false;
        }

        // Service reads cover eligible PE data. Scalar indirect reads can also select
        // address-taken executable spans, which these buffer contracts do not require.
        if (argument.access != win64::Access::Output && !serviceRead) {
            serviceRead = &step;
        }

        if (argument.writes() && !indirectWrite) {
            indirectWrite = &step;
        }

        return true;
    }

    void ImageMemory::serviceArgument(const Step &step, uint64_t va,
                                      const win64::Argument &argument,
                                      std::optional<uint64_t> size) {
        if (va == 0 || va - GuestMemory::base < GuestMemory::capacity) {
            return;
        }

        const auto rva = va - loadBase;
        const bool write = argument.writes();

        if (!size && argument.extent == win64::Extent::ElementProduct) {
            size = contiguousInputExtent(rva, UINT64_MAX, InputScan::Bytes).size;
        } else if (!size && argument.extent == win64::Extent::CString && argument.size) {
            size = contiguousInputExtent(rva, argument.size, InputScan::CString).size;
        } else if (argument.extent == win64::Extent::Utf16String) {
            // A zero high byte is not a terminator. Leave the unit scan to checked reads.
            size =
                contiguousInputExtent(rva, win64::utf16Bytes(argument.size), InputScan::Bytes).size;
        } else if (argument.extent == win64::Extent::Utf16Capacity) {
            // Even a dynamic capacity cannot commit a write across a gap in writable data.
            const auto limit = size.value_or(win64::utf16Bytes(UINT32_MAX));
            auto next = rva;
            while (next - rva < limit) {
                const auto *part = source.sectionAtRva(next);
                if (!part || !part->writableData()) {
                    break;
                }
                next = uint64_t{part->rva} + part->virtualSize;
            }
            size = std::min(limit, next - rva);
        }

        if (rva < executableHeaders.size()) {
            if (write) {
                step.reject(FailureCode::ImageMemory,
                            "output argument at guest VA " + hex(va) +
                                " requires writable PE data or the guest stack");
            }

            if (size && *size > executableHeaders.size() - rva) {
                selectServiceSections(step, rva, *size, false);
            }

            return;
        }

        const auto *section = source.sectionAtRva(rva);

        if (!section || section->permissions[2] == 'x' ||
            (!section->immutable() && !section->writableData())) {
            step.reject(
                FailureCode::ImageMemory,
                "service argument at guest VA " + hex(va) +
                    " requires a readable non-executable PE data section or the guest stack");
        }

        if (write && !section->writableData()) {
            step.reject(FailureCode::ImageMemory,
                        "output argument at guest VA " + hex(va) +
                            " requires writable PE data or the guest stack");
        }

        if (!contents().exclusionsIn({rva, rva + 1}).empty()) {
            step.reject(FailureCode::ImageMemory,
                        "service argument at guest VA " + hex(va) +
                            " overlaps a protected loader-written field or relocation");
        }

        const uint64_t end = uint64_t(section->rva) + section->virtualSize;

        if (!size) {
            // Unbounded counts and mutable terminators can reach anywhere in this section.
            select(step, *section, {section->rva, end});
            return;
        }

        if (*size <= end - rva) {
            select(step, *section, {rva, rva + *size});
            return;
        }

        selectServiceSections(step, rva, *size, write);
    }

    void ImageMemory::protectionTarget(const Step &step, uint64_t va,
                                       std::optional<uint64_t> size) {
        const uint64_t imageSize = source.module().sizeOfImage;
        constexpr uint64_t mask = FORGE_RT_GUEST_PAGE_SIZE - 1;
        const uint64_t first = (va & ~mask) - loadBase;
        const uint64_t rva = va - loadBase;
        if (first >= imageSize || rva >= imageSize) {
            return;
        }

        if (size) {
            if (!*size || *size > imageSize - rva || *size - 1 > UINT64_MAX - va) {
                return;
            }

            const auto last = ((va + (*size - 1)) | mask) - loadBase;
            if (last < imageSize) {
                selectServiceSections(step, first, last - first + 1, true);
            }
            return;
        }

        // Starting in known image storage bounds even a dynamic count: protection cannot
        // succeed past the first gap or ineligible section.
        auto next = first;
        while (const auto *section = source.sectionAtRva(next)) {
            if (!section->writableData()) {
                break;
            }

            const auto end = uint64_t{section->rva} + section->virtualSize;
            select(step, *section, {next, end});
            next = end;
        }
    }

    void ImageMemory::protectionOutput(const Step &step, uint64_t va, unsigned size) {
        if (!size || size - 1 > UINT64_MAX - va || va + (size - 1) < loadBase) {
            return;
        }

        const auto first = std::max(va, loadBase);
        selectServiceSections(step, first - loadBase, size - (first - va), true);
    }

    // A bounded transfer may touch several sections, including a valid subrange after a gap.
    // finish() preserves protected holes in each selected backing.
    void ImageMemory::selectServiceSections(const Step &step, uint64_t rva, uint64_t size,
                                            bool write) {
        for (const auto &part : source.module().sections) {
            if (!part.writableData() &&
                (write || !part.immutable() || part.permissions[2] == 'x')) {
                continue;
            }

            const uint64_t first = std::max<uint64_t>(rva, part.rva);
            const uint64_t limit = uint64_t(part.rva) + part.virtualSize;
            const uint64_t skip = first - rva;

            if (first < limit && skip < size) {
                select(step, part, {first, first + std::min(limit - first, size - skip)});
            }
        }
    }

    void ImageMemory::fixedAccess(const Step &step, uint64_t va, unsigned width, bool write) {
        const unsigned bytes = width / 8;

        if (va - GuestMemory::base < GuestMemory::capacity) {
            if (va - GuestMemory::base > GuestMemory::capacity - bytes ||
                (va < GuestMemory::entryRsp + 8 && va + bytes > GuestMemory::entryRsp)) {
                step.reject(FailureCode::ImageMemory,
                            "fixed access crosses guest stack boundary or return slot");
            }

            return;
        }

        const auto rva = va - loadBase;
        if (selectFunctionImport(rva, width, write)) {
            return;
        }

        fixedImageAccess(step, {rva, rva + bytes}, write);
    }

    bool ImageMemory::selectFunctionImport(uint64_t rva, unsigned width, bool write) {
        if (!importRelocations || rva > UINT32_MAX || width != 64 || write) {
            return false;
        }

        const auto slot = static_cast<uint32_t>(rva);
        if (functionImports.contains(slot)) {
            return true;
        }

        const auto imported = source.importBindings().at(slot);
        if (!imported || imported->descriptor.delayed || imported->descriptor.bound) {
            return false;
        }

        const auto *service = findService(win64::services, imported->descriptor, imported->symbol);
        if (!service) {
            return false;
        }

        if (!importWrites) {
            importWrites = source.loaderWrittenRanges();
        }

        if (!validImportPointerSlot(source, slot, *importRelocations) ||
            imported->unstableIdentityRva(*importRelocations, *importWrites)) {
            return false;
        }

        functionImports.emplace(slot, service);
        return true;
    }

    void ImageMemory::tableRead(const Step &step, const RelativeTable &table) {
        fixedImageAccess(step, {table.tableRva, uint64_t(table.tableRva) + 4ULL * table.count},
                         false);
    }

    bool ImageMemory::isDataImportPointer(uint64_t va) const {
        const auto rva = va - loadBase;
        return rva <= UINT32_MAX && dataImports.contains(static_cast<uint32_t>(rva));
    }

    void ImageMemory::fixedImageAccess(const Step &step, RvaRange access, bool write) {
        // The loader publishes these validated pointer cells separately from the raw IAT.
        if (!write && access.end - access.begin == importSlotWidth && access.begin <= UINT32_MAX &&
            dataImports.contains(static_cast<uint32_t>(access.begin))) {
            return;
        }

        if (access.begin < executableHeaders.size() && access.end <= executableHeaders.size()) {
            if (write) {
                step.reject(FailureCode::ImageMemory,
                            "write to immutable PE headers at VA " + hex(loadBase + access.begin));
            }

            return;
        }

        const auto *section = source.sectionAtRva(access.begin);

        if (!section || (!section->immutable() && !section->writableData()) ||
            access.end > uint64_t(section->rva) + section->virtualSize) {
            step.reject(FailureCode::ImageMemory, "unmapped or unsupported image access at VA " +
                                                      hex(loadBase + access.begin));
        }

        if (write && !section->writableData()) {
            step.reject(FailureCode::ImageMemory,
                        "write to immutable image at VA " + hex(loadBase + access.begin));
        }

        const auto &init = contents();
        init.validateRelocations(access);
        auto holes = init.exclusionsIn(access);

        if (!holes.empty()) {
            for (const auto *rel : init.relocationsIn(access)) {
                if (rel->type != COFF::IMAGE_REL_BASED_DIR64) {
                    step.reject(FailureCode::ImageMemory,
                                "unsupported relocation type " + std::to_string(rel->type) +
                                    " for image data at RVA " + hex(rel->rva));
                }

                if (section->permissions[2] == 'x') {
                    step.reject(FailureCode::ImageMemory,
                                "unsupported executable relocation at RVA " + hex(rel->rva));
                }
            }

            step.reject(
                FailureCode::ImageMemory,
                "image access overlaps loader-written field or relocation in PE metadata at RVA " +
                    hex(holes.front().begin));
        }

        select(step, *section, access);
    }

    void ImageMemory::computedAccess(const Step &step, std::optional<uint64_t> va, unsigned width,
                                     bool write) {
        if (!va) {
            auto &origin = write ? indirectWrite : indirectRead;

            if (!origin) {
                origin = &step;
            }

            return;
        }

        selectComputed(step, *va, width, write, ExecutableSelection::AddressTakenSection);
    }

    void ImageMemory::continuationAccess(const Step &step, const Continuation &origin,
                                         const RecoveredFunctionGroup &group, unsigned width,
                                         bool write) {
        // Only CALL creates a return address. Tail predecessors share this slot.
        // The cache also deduplicates common predecessors across readers and diamonds.
        SmallVector<uint32_t> pending{origin.callee};
        while (!pending.empty()) {
            const auto reader = pending.pop_back_val();
            if (!continuationAccesses.emplace(reader, origin.offset, width, write).second) {
                continue;
            }

            for (const auto *site : group.function(reader).incoming) {
                if (site->isTailJump()) {
                    pending.push_back(site->caller);
                } else {
                    selectComputed(step, loadBase + *site->continuation + origin.offset, width,
                                   write, ExecutableSelection::ContinuationBytes);
                }
            }
        }
    }

    void ImageMemory::selectComputed(const Step &step, uint64_t va, unsigned width, bool write,
                                     ExecutableSelection executableSelection) {
        // A proven register value narrows the image selection. An invalid access still
        // goes through the runtime resolver if the guest executes the instruction.
        const auto rva = va - loadBase;
        if (selectFunctionImport(rva, width, write)) {
            return;
        }

        const auto *section = source.sectionAtRva(rva);

        if (!section || (!section->writableData() && (write || !section->immutable()))) {
            return;
        }

        const RvaRange access{rva, rva + width / 8};
        if (access.end > uint64_t(section->rva) + section->virtualSize ||
            !contents().exclusionsIn(access).empty()) {
            return;
        }

        if (section->permissions[2] == 'x' &&
            executableSelection == ExecutableSelection::AddressTakenSection) {
            if (auto literal = executable.find(section->rva); literal != executable.end()) {
                addExecutableSpan(direct, literal->second);
            }

            return;
        }

        select(step, *section, access);
    }

    void ImageMemory::select(const Step &step, const Section &section, RvaRange access) {
        // All aliases of a writable section share one backing. Known immutable reads
        // only need storage for the selected bytes.
        const RvaRange selected =
            section.writableData()
                ? RvaRange{section.rva, uint64_t(section.rva) + section.virtualSize}
                : access;
        direct.push_back({&section, selected, &step});
    }

    void ImageMemory::addExecutableSpan(std::vector<Span> &spans, const Span &span) {
        if (span.section->virtualSize > executableLimit) {
            span.origin->reject(FailureCode::ImageMemory,
                                "executable section " + span.section->name + " extent " +
                                    hex(span.section->virtualSize) +
                                    " exceeds image mapping limit " + hex(executableLimit));
        }

        spans.push_back(span);
    }

    void ImageMemory::addIndirectSpans(std::vector<Span> &spans) const {
        if (indirectRead) {
            for (const auto &[rva, span] : executable) {
                addExecutableSpan(spans, span);
            }
        }

        const auto *read = indirectRead ? indirectRead : serviceRead;
        for (const auto &section : source.module().sections) {
            const auto *origin = section.writableData() && indirectWrite ? indirectWrite : read;

            if (origin && (section.immutable() || section.writableData()) &&
                section.permissions[2] != 'x' && section.virtualSize) {
                spans.push_back(
                    {&section, {section.rva, uint64_t(section.rva) + section.virtualSize}, origin});
            }
        }
    }

    std::vector<ImageMemory::Span> ImageMemory::selectedSpans() {
        auto spans = std::move(direct);

        if (indirectRead || indirectWrite || serviceRead) {
            addIndirectSpans(spans);
        }

        llvm::stable_sort(
            spans, [](const Span &a, const Span &b) { return a.range.begin < b.range.begin; });
        std::vector<Span> merged;

        for (const auto &span : spans) {
            if (!merged.empty() && merged.back().section == span.section &&
                span.range.begin <= merged.back().range.end) {
                merged.back().range.end = std::max(merged.back().range.end, span.range.end);
            } else {
                merged.push_back(span);
            }
        }

        return merged;
    }

    ImagePlan ImageMemory::finish() && {
        ImagePlan plan;
        plan.loadBase = loadBase;
        plan.sizeOfImage = source.module().sizeOfImage;
        if (!executableHeaders.empty()) {
            // Whole-executable admission verified the first section starts at
            // alignTo(SizeOfHeaders, SectionAlignment). v6 suffices for one page.
            const auto &sections = source.module().sections;
            const auto first = std::ranges::find_if(sections, &Section::virtualSize);
            if (first != sections.end() && first->rva > FORGE_RT_GUEST_PAGE_SIZE) {
                plan.queryHeaderSize = static_cast<uint32_t>(executableHeaders.size());
            }
        }
        plan.dataImports = std::move(dataImports);
        plan.functionImports = std::move(functionImports);
        uint64_t embedded = executableHeaders.size();
        uint64_t immutableExtent = executableHeaders.size();
        // The loader needs a private cell for every supported data export, even
        // when the guest never reads its IAT slot.
        uint64_t writableExtent =
            (plan.dataImports.size() + plan.functionImports.size()) * importSlotWidth;
        if (writableExtent > writableLimit) {
            throw InspectionError("import pointer slots exceed the writable image limit",
                                  FailureCode::ImageMemory);
        }

        const auto spans = selectedSpans();
        plan.backings.reserve(spans.size() + !executableHeaders.empty());

        if (!executableHeaders.empty()) {
            if (immutableExtent > moduleLimit) {
                throw InspectionError("PE header extent " + hex(immutableExtent) +
                                          " exceeds module limit " + hex(moduleLimit),
                                      FailureCode::ImageMemory);
            }

            const RvaRange headers{0, immutableExtent};
            plan.backings.push_back(
                {headers, false, false, {executableHeaders.str(), {}}, {headers}});
        }

        for (const auto &span : spans) {
            const bool writable = span.section->writableData();
            const uint64_t length = span.range.end - span.range.begin;
            auto reserve = [&](uint64_t &used, uint64_t amount, uint64_t limit, StringRef label) {
                used += amount;

                if (used > limit) {
                    span.origin->reject(FailureCode::ImageMemory,
                                        "image extent " + hex(used) + " including section " +
                                            span.section->name + " exceeds " + label.str() + " " +
                                            hex(limit));
                }
            };

            if (writable) {
                reserve(writableExtent, length, writableLimit, "writable virtual limit");
            } else {
                reserve(immutableExtent, length, moduleLimit, "module limit for immutable extent");
            }

            reserve(embedded, source.initializedBytes(span.range).size(), moduleLimit,
                    "module limit for embedded bytes");
            const auto &view = contents();
            auto bytes = source.imageBytes(span.range, view, loadBase);

            for (const auto &fragment : bytes.tail) {
                reserve(embedded, fragment.bytes.size(), moduleLimit,
                        "module limit for embedded bytes");
            }

            ImagePlan::Backing backing{
                span.range, writable, span.section->permissions[2] == 'x', std::move(bytes), {}};
            uint64_t pos = span.range.begin;

            for (auto hole : view.exclusionsIn(span.range)) {
                if (pos < hole.begin) {
                    backing.intervals.push_back({pos, hole.begin});
                }

                pos = std::max(pos, hole.end);
            }

            if (pos < span.range.end) {
                backing.intervals.push_back({pos, span.range.end});
            }

            plan.backings.push_back(std::move(backing));
        }

        return plan;
    }

    EmittedImage ImagePlan::emit(llvm::Module &module, IRBuilderBase &entryIR, bool checked) const {
        IRBuilder<> ir(module.getContext());
        IRBuilder<> init(module.getContext());
        std::vector<Constant *> rows;
        auto *null = ConstantPointerNull::get(ir.getPtrTy());

        for (const auto &backing : backings) {
            auto *global = embed(module, init, backing.range, backing.writable, backing.bytes);
            Constant *claim = null;

            if (checked && backing.writable && !backing.intervals.empty()) {
                claim =
                    new GlobalVariable(module, ir.getInt64Ty(), false, GlobalValue::PrivateLinkage,
                                       ir.getInt64(0), "image.backing.claim");
            }

            SmallVector<Constant *, 2> attributes;

            if (checked) {
                const auto permissions = FORGE_RT_READ | (backing.writable ? FORGE_RT_WRITE : 0U) |
                                         (backing.executable ? FORGE_RT_EXECUTE : 0U);
                attributes.append({ir.getInt32(permissions), claim});
            } else {
                attributes.push_back(ir.getInt1(backing.writable));
            }

            for (auto interval : backing.intervals) {
                auto *offset = ir.getInt64(interval.begin - backing.range.begin);
                auto *ptr = ConstantExpr::getInBoundsGetElementPtr(ir.getInt8Ty(), global, offset);
                SmallVector<Constant *> fields{ir.getInt64(loadBase + interval.begin),
                                               ir.getInt64(interval.end - interval.begin), ptr};

                fields.append(attributes);
                rows.push_back(
                    checked ? nativeConstant(ir.getContext(), "forge_rt_image_region", fields)
                            : ConstantStruct::getAnon(fields));
            }
        }

        GlobalVariable *table = nullptr;

        if (!rows.empty()) {
            auto *type = ArrayType::get(rows.front()->getType(), rows.size());
            table = new GlobalVariable(module, type, true, GlobalValue::PrivateLinkage,
                                       ConstantArray::get(type, rows), "image.ranges");
        }

        EmittedImage result{table ? resolver(module, table, checked) : nullptr, nullptr};

        if (checked) {
            auto *descriptor = nativeConstant(ir.getContext(), "forge_rt_image",
                                              {ir.getInt64(loadBase), ir.getInt64(sizeOfImage),
                                               table ? static_cast<Constant *>(table) : null,
                                               ir.getInt64(rows.size())});
            auto *storage =
                new GlobalVariable(module, descriptor->getType(), true, GlobalValue::PrivateLinkage,
                                   descriptor, "forge_checked_image");
            auto *type = FunctionType::get(ir.getPtrTy(), false);
            result.descriptorAccessor =
                Function::Create(type, GlobalValue::ExternalLinkage, "forge_lifted_image", module);
            result.descriptorAccessor->setDSOLocal(true);
            ir.SetInsertPoint(
                BasicBlock::Create(ir.getContext(), "entry", result.descriptorAccessor));
            finishInitialization(init, ir, true);
            ir.CreateRet(storage);
        } else {
            finishInitialization(init, entryIR, false);
        }

        return result;
    }

    Function *ImagePlan::emitProcess(Function &entryThunk,
                                     const RecoveredFunctionGroup &group) const {
        auto &module = *entryThunk.getParent();
        IRBuilder<> ir(module.getContext());
        SmallVector<Constant *> storage;
        SmallVector<forge_rt_region_template> rows;

        for (const auto &backing : backings) {
            if (backing.intervals.empty()) {
                continue;
            }

            const auto index = storage.size();
            const auto size = backing.range.end - backing.range.begin;
            storage.push_back(processBacking(module, ir, size, backing.bytes, backing.writable));
            const auto permissions = FORGE_RT_READ | (backing.writable ? FORGE_RT_WRITE : 0U) |
                                     (backing.executable ? FORGE_RT_EXECUTE : 0U);

            for (auto interval : backing.intervals) {
                rows.push_back({loadBase + interval.begin, interval.end - interval.begin, index,
                                interval.begin - backing.range.begin, permissions});
            }
        }

        const auto slots =
            emitImportSlots(module, loadBase, dataImports, functionImports, storage, rows);

        SmallVector<Constant *> intervals;
        for (const auto &row : rows) {
            intervals.push_back(nativeConstant(ir.getContext(), "forge_rt_region_template",
                                               {ir.getInt64(row.start), ir.getInt64(row.size),
                                                ir.getInt64(row.backing), ir.getInt64(row.offset),
                                                ir.getInt32(row.permissions)}));
        }

        auto *storageTable = artifactTable(module, storage, "image.backings");
        auto *regionTable = artifactTable(module, intervals, "image.ranges");
        const auto required = group.requiredImports();
        auto imports = processImports(module, required);
        const bool query = required.contains({win64::virtualQuery.dll, win64::virtualQuery.name});
        const bool dynamicProtection =
            query || required.contains({win64::virtualProtect.dll, win64::virtualProtect.name});
        auto version =
            dynamicProtection ? FORGE_RT_PROTECTION_ARTIFACT_VERSION : FORGE_RT_PE_ARTIFACT_VERSION;
        if (query && queryHeaderSize) {
            version = FORGE_RT_QUERY_HEADER_ARTIFACT_VERSION;
        }
        const auto protection =
            dynamicProtection ? protectionSections(group.image(), ir, query) : ProtectionMetadata{};
        if (protection.refinesSection) {
            version = FORGE_RT_LOADER_PAGES_ARTIFACT_VERSION;
        }

        auto *descriptor = nativeConstant(
            ir.getContext(), "forge_rt_artifact",
            {ir.getInt32(version), ir.getInt64(loadBase), ir.getInt64(sizeOfImage),
             ir.getInt64(group.root()), ir.getInt64(group.image().module().entryPoint),
             storageTable, ir.getInt64(storage.size()), regionTable, ir.getInt64(intervals.size()),
             artifactTable(module, imports, "image.imports"), ir.getInt64(imports.size()),
             &entryThunk});

        auto *name = ir.CreateGlobalString(group.image().module().path.filename().string(),
                                           "image.executable.name", 0, &module);
        auto *named =
            nativeConstant(ir.getContext(), "forge_rt_named_artifact", {descriptor, name});
        auto *crt = nativeConstant(ir.getContext(), "forge_rt_crt_artifact",
                                   {named, artifactTable(module, slots.data, "image.data.imports"),
                                    ir.getInt64(slots.data.size())});
        auto *functions =
            nativeConstant(ir.getContext(), "forge_rt_function_import_artifact",
                           {crt, artifactTable(module, slots.functions, "image.function.imports"),
                            ir.getInt64(slots.functions.size())});
        auto *pe = nativeConstant(ir.getContext(), "forge_rt_pe_artifact",
                                  {functions, ir.getInt16(group.image().subsystem())});

        if (dynamicProtection) {
            pe = nativeConstant(
                ir.getContext(), "forge_rt_protection_artifact",
                {pe, artifactTable(module, protection.sections, "image.section.protections"),
                 ir.getInt64(protection.sections.size())});
        }
        if (version >= FORGE_RT_QUERY_HEADER_ARTIFACT_VERSION) {
            pe = nativeConstant(ir.getContext(), "forge_rt_query_header_artifact",
                                {pe, ir.getInt32(queryHeaderSize)});
        }
        if (version == FORGE_RT_LOADER_PAGES_ARTIFACT_VERSION) {
            pe = nativeConstant(
                ir.getContext(), "forge_rt_loader_pages_artifact",
                {pe, artifactTable(module, protection.loaderPages, "image.loader.pages"),
                 ir.getInt64(protection.loaderPages.size())});
        }

        // Descriptor identity distinguishes artifacts during duplicate registration.
        auto *artifact = new GlobalVariable(module, pe->getType(), true,
                                            GlobalValue::PrivateLinkage, pe, "image.artifact");
        auto *type = FunctionType::get(ir.getPtrTy(), false);
        auto *accessor =
            Function::Create(type, GlobalValue::ExternalLinkage, "forge_lifted_artifact", module);
        accessor->setDSOLocal(true);
        ir.SetInsertPoint(BasicBlock::Create(module.getContext(), "entry", accessor));
        ir.CreateRet(artifact);

        if (dynamicProtection || intervals.empty()) {
            return nullptr;
        }

        return resolver(module, cast<GlobalVariable>(regionTable), true,
                        cast<GlobalVariable>(storageTable));
    }
} // namespace forge::x86
