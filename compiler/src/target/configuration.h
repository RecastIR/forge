#pragma once

#include "llvm/BinaryFormat/COFF.h"

#include <cstdint>
#include <memory>
#include <optional>
#include <string>

namespace llvm {
    class Module;
    class TargetMachine;
} // namespace llvm

namespace forge {
    class ParsedImage;

    enum class OperatingSystem : uint8_t { Windows, MacOS, Linux, Unknown };
    enum class NativeArchitecture : uint8_t { ARM64, X64, Unknown };
    enum class NativeABI : uint8_t { DarwinARM64, WindowsX64 };
    enum class NativeFormat : uint8_t { MachO, COFF, ELF };
    enum class GuestMode : uint8_t { Long64, Protected32 };
    enum class GuestDataModel : uint8_t { LLP64, ILP32 };
    enum class GuestABI : uint8_t { WindowsX64, WindowsX86 };
    enum class GuestAdmission : uint8_t { BoundedWindowsX64 };

    // Requested interpretation never replaces facts observed by the PE loader.
    // Entry/lifecycle and individual instruction admission stay with their owners.
    struct GuestInterpretation {
        OperatingSystem platform = OperatingSystem::Windows;
        llvm::COFF::MachineTypes machine = llvm::COFF::IMAGE_FILE_MACHINE_AMD64;
        GuestMode mode = GuestMode::Long64;
        unsigned addressBits = 64;
        GuestDataModel dataModel = GuestDataModel::LLP64;
        GuestABI abi = GuestABI::WindowsX64;
        GuestAdmission admission = GuestAdmission::BoundedWindowsX64;
    };

    // Only the default profile is implemented. Explicit unavailable requests fail;
    // optional strings are constraints, not permission to retarget completed IR.
    struct NativeTargetRequest {
        OperatingSystem os = OperatingSystem::MacOS;
        NativeArchitecture architecture = NativeArchitecture::ARM64;
        NativeABI abi = NativeABI::DarwinARM64;
        NativeFormat objectFormat = NativeFormat::MachO;
        NativeFormat executableFormat = NativeFormat::MachO;
        std::optional<std::string> triple, cpu, features, minimumDeployment;
    };

    struct TargetRequest {
        GuestInterpretation guest;
        NativeTargetRequest native;
    };

    struct BuildEnvironment {
        OperatingSystem os;
        NativeArchitecture architecture;
        std::string compilerTarget;
    };

    BuildEnvironment observeBuildEnvironment();

    // Owns the selected LLVM target machine. Its layout and immutable identity are
    // the authority for all native types; guest values retain their own widths.
    class ResolvedTarget {
      public:
        ResolvedTarget(ResolvedTarget &&) noexcept;
        ResolvedTarget &operator=(ResolvedTarget &&) noexcept;
        ~ResolvedTarget();
        ResolvedTarget(const ResolvedTarget &) = delete;
        ResolvedTarget &operator=(const ResolvedTarget &) = delete;

        const GuestInterpretation &guest() const { return interpretation; }

        const llvm::TargetMachine &machine() const { return *targetMachine; }

        const std::string &identity() const { return nativeIdentity; }

        std::string triple() const;
        std::string cpu() const;
        std::string features() const;
        std::string minimumDeployment() const;
        uint32_t minimumDeploymentVersion() const;

        void configureModule(llvm::Module &module) const;
        void validateModule(const llvm::Module &module) const;

      private:
        friend ResolvedTarget resolveTarget(const ParsedImage &, const TargetRequest &);
        friend ResolvedTarget resolveNativeTarget(const NativeTargetRequest &);
        explicit ResolvedTarget(const NativeTargetRequest &request);

        GuestInterpretation interpretation;
        std::unique_ptr<llvm::TargetMachine> targetMachine;
        std::string nativeIdentity;
    };

    // Native-only resolution is used to validate an already emitted module at the
    // publication boundary. Guest admission is always performed before recovery.
    ResolvedTarget resolveNativeTarget(const NativeTargetRequest &request = {});
    ResolvedTarget resolveTarget(const ParsedImage &image, const TargetRequest &request = {});
} // namespace forge
