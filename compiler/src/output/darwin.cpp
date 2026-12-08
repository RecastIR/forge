#include "output/darwin.h"

#include "compilation_profile.h"
#include "diagnostic.h"
#include "output/build_environment.h"
#include "target/configuration.h"
#include "target/native_abi.h"

#include "llvm/ADT/ScopeExit.h"
#include "llvm/Object/Archive.h"
#include "llvm/Object/MachO.h"
#include "llvm/Support/Endian.h"
#include "llvm/Support/FileSystem.h"

#include <algorithm>
#include <array>
#include <span>

namespace forge::darwin {
    namespace fs = std::filesystem;

    namespace {
        using namespace llvm;

        uint32_t validateMachO(const object::MachOObjectFile *mach, Product product,
                               FailureCode code) {
            const bool executable = product == Product::Executable;
            const auto requiredType = executable ? MachO::MH_EXECUTE : MachO::MH_OBJECT;

            if (!mach || !mach->is64Bit() || !mach->isLittleEndian() ||
                mach->getHeader64().cputype != MachO::CPU_TYPE_ARM64 ||
                mach->getHeader64().cpusubtype != MachO::CPU_SUBTYPE_ARM64_ALL ||
                mach->getHeader64().filetype != requiredType) {
                throw InspectionError(
                    executable ? "linker output must be a thin ARM64 Mach-O executable"
                               : "native input/output must be a thin ARM64 Mach-O object",
                    code);
            }

            std::optional<uint32_t> deployment;

            for (const auto &command : mach->load_commands()) {
                std::optional<uint32_t> observed;

                if (command.C.cmd == MachO::LC_VERSION_MIN_MACOSX) {
                    observed = mach->getVersionMinLoadCommand(command).version;
                } else if (command.C.cmd == MachO::LC_VERSION_MIN_IPHONEOS ||
                           command.C.cmd == MachO::LC_VERSION_MIN_TVOS ||
                           command.C.cmd == MachO::LC_VERSION_MIN_WATCHOS) {
                    throw InspectionError("native Mach-O contains a non-macOS platform requirement",
                                          code);
                } else if (command.C.cmd == MachO::LC_BUILD_VERSION) {
                    const auto build = mach->getBuildVersionLoadCommand(command);

                    if (build.platform != MachO::PLATFORM_MACOS) {
                        throw InspectionError("native Mach-O must target macOS", code);
                    }

                    observed = build.minos;
                }

                if (observed) {
                    if (deployment && *deployment != *observed) {
                        throw InspectionError("contradictory Mach-O deployment requirements", code);
                    }

                    deployment = observed;
                }
            }

            if (!deployment || !*deployment) {
                throw InspectionError("native Mach-O output must declare a macOS deployment target",
                                      code);
            }

            return *deployment;
        }

        void compareContract(const object::MachOObjectFile &object, const object::SymbolRef &symbol,
                             ArrayRef<uint8_t> expected) {
            auto address = symbol.getAddress();
            auto section = symbol.getSection();

            if (!address || !section) {
                std::string reason;

                if (!address) {
                    reason += toString(address.takeError());
                }

                if (!section) {
                    reason += toString(section.takeError());
                }

                throw InspectionError("unreadable native archive contract: " + reason,
                                      FailureCode::NativeArtifact);
            }

            if (*section == object.section_end() || *address < (*section)->getAddress()) {
                throw InspectionError("native archive contract has no stored section bytes",
                                      FailureCode::NativeArtifact);
            }

            const auto offset = *address - (*section)->getAddress();
            auto bytes = (*section)->getContents();

            if (!bytes) {
                throw InspectionError("unreadable native archive contract: " +
                                          toString(bytes.takeError()),
                                      FailureCode::NativeArtifact);
            }

            if (offset > bytes->size() || expected.size() > bytes->size() - offset ||
                bytes->slice(offset, offset + expected.size()) !=
                    StringRef(reinterpret_cast<const char *>(expected.data()), expected.size())) {
                throw InspectionError("native archive ABI/layout/header identity is incompatible",
                                      FailureCode::NativeArtifact);
            }

            for (const auto &relocation : (*section)->relocations()) {
                // Any relocation in the contract's section invalidates its independently
                // observed bytes; the contract producer emits a relocation-free array.
                if (relocation.getOffset() < offset + expected.size() &&
                    relocation.getOffset() >= offset) {
                    throw InspectionError("native archive contract contains relocations",
                                          FailureCode::NativeArtifact);
                }
            }
        }

        std::pair<size_t, size_t> validateContractSymbols(const object::MachOObjectFile &object,
                                                          ArchiveRole role,
                                                          ArrayRef<uint8_t> expected) {
            const StringRef wanted = role == ArchiveRole::Runtime
                                         ? "_forge_runtime_native_contract"
                                         : "_forge_startup_native_contract";
            const StringRef wrong = role == ArchiveRole::Runtime ? "_forge_startup_native_contract"
                                                                 : "_forge_runtime_native_contract";
            const auto wantedSize = (wanted + "_size").str();
            const auto wrongSize = (wrong + "_size").str();
            std::array<uint8_t, sizeof(uint64_t)> sizeBytes{};
            support::endian::write64le(sizeBytes.data(), expected.size());
            size_t count = 0;
            size_t sizeCount = 0;

            for (const auto &symbol : object.symbols()) {
                auto name = symbol.getName();
                auto flags = symbol.getFlags();

                if (!name || !flags) {
                    std::string reason;

                    if (!name) {
                        reason += toString(name.takeError());
                    }

                    if (!flags) {
                        reason += toString(flags.takeError());
                    }

                    throw InspectionError("unreadable native archive symbol: " + reason,
                                          FailureCode::NativeArtifact);
                }

                if (*flags & object::BasicSymbolRef::SF_Undefined) {
                    continue;
                }

                if (*name == wrong || *name == wrongSize) {
                    throw InspectionError("native archive role is incompatible with selection",
                                          FailureCode::NativeArtifact);
                }

                if (*name == wanted) {
                    compareContract(object, symbol, expected);
                    ++count;
                } else if (*name == wantedSize) {
                    compareContract(object, symbol, sizeBytes);
                    ++sizeCount;
                }
            }

            return {count, sizeCount};
        }
    } // namespace

    ProductObservation verifyProduct(const fs::path &path, Product product, bool measureText) {
        const bool executable = product == Product::Executable;
        const auto code = executable ? FailureCode::NativeLink : FailureCode::NativeCodegen;
        auto binary = llvm::object::createBinary(path.native());

        if (!binary) {
            throw InspectionError("cannot read native output: " + toString(binary.takeError()),
                                  code);
        }

        const auto *mach = dyn_cast<llvm::object::MachOObjectFile>(binary->getBinary());
        const auto deployment = validateMachO(mach, product, code);

        if (executable && !sys::fs::can_execute(path.native())) {
            throw InspectionError("linked Mach-O lacks execute permission", code);
        }

        ProductObservation observation{deployment, std::nullopt};

        if (measureText) {
            uint64_t textBytes = 0;

            for (const auto &section : mach->sections()) {
                if (!section.isText()) {
                    continue;
                }

                const auto bytes = section.getSize();

                if (bytes > UINT64_MAX - textBytes) {
                    return observation;
                }

                textBytes += bytes;
            }

            observation.textBytes = textBytes;
        }

        return observation;
    }

    ProductObservation verifyObject(const fs::path &path, const ResolvedTarget &target,
                                    bool measureText) {
        auto observation = verifyProduct(path, Product::Object, measureText);

        if (observation.minimumDeployment != target.minimumDeploymentVersion()) {
            throw InspectionError(
                "native object deployment requirement disagrees with resolved target",
                FailureCode::NativeCodegen);
        }

        return observation;
    }

    uint32_t validateArchive(const fs::path &path, ArchiveRole role) {
        auto binary = object::createBinary(path.native());

        if (!binary) {
            throw InspectionError("cannot read native archive " + path.string() + ": " +
                                      toString(binary.takeError()),
                                  FailureCode::NativeArtifact);
        }

        const auto *archive = dyn_cast<object::Archive>(binary->getBinary());

        if (!archive || archive->isThin()) {
            throw InspectionError("native runtime/startup must be a self-contained static archive",
                                  FailureCode::NativeArtifact);
        }

        const auto expected = expectedNativeABIContract();
        size_t contracts = 0;
        size_t sizes = 0;
        uint32_t minimumDeployment = 0;
        Error error = Error::success();
        scope_exit consumeOnFailure([&] { consumeError(std::move(error)); });

        for (const auto &child : archive->children(error)) {
            auto member = child.getAsBinary();

            if (!member) {
                throw InspectionError("unreadable native archive member: " +
                                          toString(member.takeError()),
                                      FailureCode::NativeArtifact);
            }

            const auto *mach = dyn_cast<object::MachOObjectFile>(member->get());
            minimumDeployment =
                std::max(minimumDeployment,
                         validateMachO(mach, Product::Object, FailureCode::NativeArtifact));
            const auto counts = validateContractSymbols(*mach, role, expected);
            contracts += counts.first;
            sizes += counts.second;
        }

        if (error) {
            throw InspectionError("invalid native archive: " + toString(std::move(error)),
                                  FailureCode::NativeArtifact);
        }

        if (contracts != 1 || sizes != 1 || !minimumDeployment) {
            throw InspectionError("native archive requires exactly one compatible ABI/layout "
                                  "observation for its runtime/startup role",
                                  FailureCode::NativeArtifact);
        }

        return minimumDeployment;
    }

    void validateLinker(const ExecutableToolchain &tools) {
        const auto environment = observeBuildEnvironment();

        if (environment.os != OperatingSystem::MacOS ||
            environment.architecture != NativeArchitecture::ARM64) {
            throw InspectionError("native executable linking requires macOS ARM64",
                                  FailureCode::NativeHost);
        }

        build::requireTool(tools.xcrun, "macOS native linking");

        if (tools.sdk.empty()) {
            throw InspectionError("macOS native linking requires an explicit SDK",
                                  FailureCode::NativeTool);
        }
    }

    fs::path linkExecutable(const fs::path &object, const ExecutableToolchain &tools,
                            uint32_t requiredDeployment, CompilationProfile *profile) {
        CompilationPhase phase(profile, CompilationStage::NativeLinking);
        const auto directory = object.parent_path();
        const auto executable = directory / "program";
        std::vector<std::string> link{"--sdk", tools.sdk, "clang++", "-arch", "arm64"};
        link.insert(link.end(), tools.linkFlags.begin(), tools.linkFlags.end());
        link.insert(link.end(), {object, fs::absolute(tools.startup), fs::absolute(tools.runtime),
                                 "-o", executable});
        build::runTool(tools.xcrun, link, directory / "tool.stderr", FailureCode::NativeLink,
                       "macOS link using SDK " + tools.sdk);
        const auto observation = verifyProduct(executable, Product::Executable, profile != nullptr);

        if (observation.minimumDeployment < requiredDeployment) {
            throw InspectionError(
                "linked executable understates runtime/startup deployment requirements",
                FailureCode::NativeArtifact);
        }

        if (profile) {
            profile->recordArtifact(CompilationArtifact::Executable, executable,
                                    observation.textBytes);
        }

        return executable;
    }
} // namespace forge::darwin
