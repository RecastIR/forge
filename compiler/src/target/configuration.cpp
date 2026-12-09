#include "target/configuration.h"

#include "diagnostic.h"
#include "forge/native_target.h"
#include "pe/image.h"

#include "llvm/IR/Constants.h"
#include "llvm/IR/Module.h"
#include "llvm/MC/TargetRegistry.h"
#include "llvm/Object/COFF.h"
#include "llvm/Support/TargetSelect.h"
#include "llvm/Target/TargetMachine.h"
#include "llvm/TargetParser/Host.h"

#include <mutex>

namespace forge {
    namespace {
        void validateRequest(const NativeTargetRequest &request) {
            if (request.os != OperatingSystem::MacOS ||
                request.architecture != NativeArchitecture::ARM64) {
                throw InspectionError("native execution target is unavailable; admitted profile is "
                                      "macOS ARM64",
                                      FailureCode::UnsupportedTarget);
            }

            if (request.abi != NativeABI::DarwinARM64) {
                throw InspectionError("native ABI is incompatible with macOS ARM64",
                                      FailureCode::NativeABI);
            }

            if (request.objectFormat != NativeFormat::MachO ||
                request.executableFormat != NativeFormat::MachO) {
                throw InspectionError("macOS ARM64 requires Mach-O native products",
                                      FailureCode::TargetConfiguration);
            }

            if ((request.triple && *request.triple != FORGE_NATIVE_TARGET_TRIPLE) ||
                (request.cpu && *request.cpu != FORGE_NATIVE_TARGET_CPU) ||
                (request.features && *request.features != FORGE_NATIVE_TARGET_FEATURES) ||
                (request.minimumDeployment &&
                 *request.minimumDeployment != FORGE_NATIVE_TARGET_DEPLOYMENT)) {
                throw InspectionError("requested native configuration does not match the "
                                      "admitted " FORGE_NATIVE_TARGET_PROFILE " profile",
                                      FailureCode::TargetConfiguration);
            }
        }

        void validateGuest(const ParsedImage &image, const GuestInterpretation &guest) {
            const auto &observed = image.module();
            const auto *coff = llvm::dyn_cast<llvm::object::COFFObjectFile>(&image.object());

            if (!coff || !coff->getPE32PlusHeader() ||
                observed.machine != llvm::COFF::IMAGE_FILE_MACHINE_AMD64) {
                throw InspectionError("guest input must be a loader-validated AMD64 PE32+ image",
                                      FailureCode::UnsupportedArchitecture);
            }

            if (guest.machine != observed.machine) {
                throw InspectionError("requested guest architecture contradicts the PE machine",
                                      FailureCode::GuestConfiguration);
            }

            if (guest.platform != OperatingSystem::Windows || guest.mode != GuestMode::Long64 ||
                guest.addressBits != 64 || guest.dataModel != GuestDataModel::LLP64 ||
                guest.abi != GuestABI::WindowsX64 ||
                guest.admission != GuestAdmission::BoundedWindowsX64) {
                throw InspectionError("guest interpretation is outside the bounded Windows x64 "
                                      "long-mode contract",
                                      FailureCode::GuestConfiguration);
            }
        }
    } // namespace

    BuildEnvironment observeBuildEnvironment() {
        const llvm::Triple build(llvm::sys::getProcessTriple());
        auto os = OperatingSystem::Unknown;
        auto architecture = NativeArchitecture::Unknown;

        if (build.isMacOSX()) {
            os = OperatingSystem::MacOS;
        } else if (build.isOSWindows()) {
            os = OperatingSystem::Windows;
        } else if (build.isOSLinux()) {
            os = OperatingSystem::Linux;
        }

        if (build.getArch() == llvm::Triple::aarch64) {
            architecture = NativeArchitecture::ARM64;
        } else if (build.getArch() == llvm::Triple::x86_64) {
            architecture = NativeArchitecture::X64;
        }

        return {os, architecture, build.str()};
    }

    ResolvedTarget::ResolvedTarget(const NativeTargetRequest &request) {
        validateRequest(request);
        static std::once_flag initialized;
        std::call_once(initialized, [] {
            LLVMInitializeAArch64TargetInfo();
            LLVMInitializeAArch64Target();
            LLVMInitializeAArch64TargetMC();
        });

        const llvm::Triple targetTriple(FORGE_NATIVE_TARGET_TRIPLE);
        std::string reason;
        const auto *target = llvm::TargetRegistry::lookupTarget(targetTriple, reason);

        if (!target) {
            throw InspectionError("native target machine unavailable: " + reason,
                                  FailureCode::BackendSetup);
        }

        const llvm::TargetOptions options;
        targetMachine.reset(target->createTargetMachine(
            targetTriple, FORGE_NATIVE_TARGET_CPU, FORGE_NATIVE_TARGET_FEATURES, options,
            llvm::Reloc::PIC_, llvm::CodeModel::Small, llvm::CodeGenOptLevel::Default));

        if (!targetMachine) {
            throw InspectionError("cannot construct the admitted native target machine",
                                  FailureCode::BackendSetup);
        }

        nativeIdentity = std::string(FORGE_NATIVE_TARGET_PROFILE) + "\n" + triple() + "\n" + cpu() +
                         "\n" + features() + "\n" + minimumDeployment() + "\n" +
                         FORGE_NATIVE_TARGET_ABI "\n" FORGE_NATIVE_TARGET_OBJECT_FORMAT
                                                 "\n" FORGE_NATIVE_TARGET_RELOCATION
                                                 "\n" FORGE_NATIVE_TARGET_CODE_MODEL "\n" +
                         targetMachine->createDataLayout().getStringRepresentation() + "\n" +
                         FORGE_NATIVE_ABI_DIGEST;
    }

    ResolvedTarget::ResolvedTarget(ResolvedTarget &&) noexcept = default;
    ResolvedTarget &ResolvedTarget::operator=(ResolvedTarget &&) noexcept = default;
    ResolvedTarget::~ResolvedTarget() = default;

    std::string ResolvedTarget::triple() const { return targetMachine->getTargetTriple().str(); }

    std::string ResolvedTarget::cpu() const { return targetMachine->getTargetCPU().str(); }

    std::string ResolvedTarget::features() const {
        return targetMachine->getTargetFeatureString().str();
    }

    std::string ResolvedTarget::minimumDeployment() const { return FORGE_NATIVE_TARGET_DEPLOYMENT; }

    uint32_t ResolvedTarget::minimumDeploymentVersion() const {
        const auto version = targetMachine->getTargetTriple().getOSVersion();
        const auto minor = version.getMinor().value_or(0);
        const auto patch = version.getSubminor().value_or(0);

        if (version.getMajor() > 0xffff || minor > 0xff || patch > 0xff) {
            throw InspectionError("native deployment version cannot be represented in Mach-O",
                                  FailureCode::TargetConfiguration);
        }

        return (version.getMajor() << 16) | (minor << 8) | patch;
    }

    void ResolvedTarget::configureModule(llvm::Module &module) const {
        if (!module.empty() || !module.global_empty() || !module.getTargetTriple().empty() ||
            !module.getDataLayoutStr().empty()) {
            throw InspectionError("native target must be resolved before constructing module IR",
                                  FailureCode::TargetConfiguration);
        }

        module.setTargetTriple(targetMachine->getTargetTriple());
        module.setDataLayout(targetMachine->createDataLayout());
        module.addModuleFlag(llvm::Module::Error, "forge.native.target",
                             llvm::MDString::get(module.getContext(), nativeIdentity));
    }

    void ResolvedTarget::validateModule(const llvm::Module &module) const {
        const auto *identity =
            llvm::dyn_cast_or_null<llvm::MDString>(module.getModuleFlag("forge.native.target"));

        if (module.getTargetTriple() != targetMachine->getTargetTriple() ||
            module.getDataLayout() != targetMachine->createDataLayout() || !identity ||
            identity->getString() != nativeIdentity) {
            throw InspectionError("native module target, layout or runtime compatibility identity "
                                  "disagrees with the resolved profile",
                                  FailureCode::TargetConfiguration);
        }

        for (const auto &function : module) {
            const auto selectedCPU = function.getFnAttribute("target-cpu");
            const auto selectedTuning = function.getFnAttribute("tune-cpu");
            const auto selectedFeatures = function.getFnAttribute("target-features");

            if ((selectedCPU.isValid() && selectedCPU.getValueAsString() != cpu()) ||
                (selectedTuning.isValid() && selectedTuning.getValueAsString() != cpu()) ||
                (selectedFeatures.isValid() && selectedFeatures.getValueAsString() != features())) {
                throw InspectionError("native function feature requirements disagree with the "
                                      "resolved profile",
                                      FailureCode::TargetConfiguration);
            }
        }
    }

    ResolvedTarget resolveNativeTarget(const NativeTargetRequest &request) {
        return ResolvedTarget(request);
    }

    ResolvedTarget resolveTarget(const ParsedImage &image, const TargetRequest &request) try {
        validateGuest(image, request.guest);
        auto result = ResolvedTarget(request.native);
        result.interpretation = request.guest;
        return result;
    } catch (InspectionError &failure) {
        failure.context.input = image.module().path;
        failure.context.architecture = image.module().architecture();
        throw;
    }
} // namespace forge
