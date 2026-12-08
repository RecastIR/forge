#include "diagnostic.h"
#include "output/publication.h"
#include "pe/image.h"
#include "target/configuration.h"

#include "llvm/ADT/ScopeExit.h"
#include "llvm/ADT/SmallString.h"
#include "llvm/IR/LLVMContext.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/raw_ostream.h"

#include <cerrno>
#include <csignal>
#include <cstddef>
#include <fcntl.h>
#include <fstream>
#include <sys/resource.h>
#include <type_traits>
#include <unistd.h>

namespace {
    using namespace forge;

    static_assert(!std::is_copy_constructible_v<InputFile> &&
                  !std::is_move_constructible_v<InputFile> &&
                  !std::is_copy_assignable_v<InputFile> && !std::is_move_assignable_v<InputFile>);

    static_assert(!std::is_copy_constructible_v<ParsedImage> &&
                  !std::is_move_constructible_v<ParsedImage> &&
                  !std::is_copy_assignable_v<ParsedImage> &&
                  !std::is_move_assignable_v<ParsedImage>);

    static_assert(std::is_copy_constructible_v<PublicationIdentity> &&
                  std::is_move_constructible_v<PublicationIdentity>);

    void check(bool condition, const char *message) {
        if (!condition) {
            throw std::runtime_error(message);
        }
    }

    void writeBytes(const fs::path &path, llvm::StringRef bytes, std::ios::openmode mode) {
        std::ofstream stream;
        stream.exceptions(std::ios::failbit | std::ios::badbit);
        stream.open(path, std::ios::binary | mode);
        stream.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
        stream.close();
    }

    void checkRetainedInput(const fs::path &path, llvm::StringRef original, bool truncate) {
        writeBytes(path, original, std::ios::trunc);
        auto buffer = InputFile(path).read();
        ParsedImage image(InputFile(path), ParsePolicy::Inspection);

        if (truncate) {
            // Fail safely on a mapping regression before truncation could invalidate its pages.
            check(buffer->getBufferKind() == llvm::MemoryBuffer::MemoryBuffer_Malloc,
                  "input still maps the source file");
            fs::resize_file(path, 0);
        } else {
            writeBytes(path, "XX", std::ios::in);
        }

        check(buffer->getBufferIdentifier() == path.native(), "lost input buffer identifier");
        check(buffer->getBuffer() == original, "retained bytes changed with the file");
        const auto &module = image.module();
        const auto entry = image.mapRva(module.entryPoint, 1);
        check(module.entryPoint == 0x1000 && entry && entry->section.name == ".text" &&
                  entry->bytes == "\xc3",
              "original PE entry instruction unavailable");
    }

    int nextDescriptor() {
        const int fd = ::dup(STDERR_FILENO);
        check(fd >= 0, "cannot probe the next file descriptor");
        check(::close(fd) == 0, "cannot release probe descriptor");
        return fd;
    }

    void checkReadFailures(const fs::path &path) {
        // In this single-threaded test the next open gets the probed descriptor.
        const int fd = nextDescriptor();

        try {
            InputFile input(path.parent_path());
            throw std::runtime_error("accepted a directory as input");
        } catch (const InspectionError &error) {
            check(error.kind == FailureCode::InputOpen && error.context.input == path.parent_path(),
                  "wrong error for directory");
        }

        check(::fcntl(fd, F_GETFD) == -1 && errno == EBADF, "failed constructor leaked its fd");
        writeBytes(path, "original length", std::ios::trunc);

        try {
            InputFile input(path);
            check(::fcntl(fd, F_GETFD) >= 0, "input did not acquire expected fd");
            fs::resize_file(path, 3);
            input.read();
            throw std::runtime_error("accepted a premature EOF");
        } catch (const InspectionError &error) {
            check(error.kind == FailureCode::InputRead && error.context.input == path,
                  "wrong error for premature EOF");
            check(llvm::StringRef(error.what()).contains("unexpected end"), "missing EOF reason");
        }

        check(::fcntl(fd, F_GETFD) == -1 && errno == EBADF, "read failure leaked its fd");
    }

    void checkRepeatedRead(const fs::path &path) {
        fs::resize_file(path, 0);
        check(InputFile(path).read()->getBuffer().empty(), "empty input acquired extra bytes");
        writeBytes(path, "old", std::ios::trunc);
        InputFile input(path);
        auto first = input.read();
        writeBytes(path, "new", std::ios::in);
        fs::rename(path, path.parent_path() / "original");
        writeBytes(path, "replacement", std::ios::trunc);
        auto second = input.read();
        check(first->getBuffer() == "old" && second->getBuffer() == "new",
              "repeated read lost its original descriptor, offset, or buffer ownership");
    }

    void checkPublicationFailure(const llvm::Module &module, const PublicationIdentity &identity,
                                 const fs::path &output, FailureCode expected) {
        try {
            publishIR(module, identity, output);
            throw std::runtime_error("publication unexpectedly succeeded");
        } catch (const InspectionError &error) {
            check(error.kind == expected && error.context.input == identity.originalPath() &&
                      error.context.output == output,
                  "detached publication lost its diagnostic classification or paths");
        }
    }

    void checkFileBytes(const fs::path &path, llvm::StringRef expected) {
        auto contents = llvm::MemoryBuffer::getFile(path.native());
        check(static_cast<bool>(contents) && (*contents)->getBuffer() == expected,
              "publication changed protected file contents");
    }

    void checkNoPublicationTemporary(const fs::path &directory) {
        for (const auto &entry : fs::directory_iterator(directory)) {
            const auto name = entry.path().filename().string();
            check(!name.starts_with(".forge.tmp-") && !name.starts_with("forge.tmp-"),
                  "publication left a sibling temporary");
        }
    }

    void checkDetachedAliases(const fs::path &directory, llvm::StringRef bytes,
                              const llvm::Module &module) {
        const auto source = directory / "opened";
        const auto other = directory / "other";
        fs::create_directories(source / "child");
        fs::create_directory(other);
        writeBytes(source / "app.exe", bytes, std::ios::trunc);
        fs::create_directory_symlink(source / "child", other / "link");
        const auto previous = fs::current_path();
        llvm::scope_exit restore([&] { fs::current_path(previous); });
        fs::current_path(directory);
        const fs::path spelling("other/link/../app.exe");
        // The temporary root may itself be a symlink, as with /var on Darwin.
        // Preserve the input components while using the actual working directory.
        const auto openedPath = fs::current_path() / spelling;
        const int descriptor = nextDescriptor();
        const auto identity = [&] {
            InputFile file(spelling);
            fs::current_path(other);
            ParsedImage image(file, ParsePolicy::Inspection);
            return PublicationIdentity(image);
        }();

        // Both the reader and the image/snapshot above have left their lexical scope.
        check(::fcntl(descriptor, F_GETFD) == -1 && errno == EBADF,
              "detached identity retained the input descriptor");
        check(identity.originalPath() == spelling && identity.absolutePath() == openedPath,
              "detached identity lost the captured input spelling");
        const auto replacement = source / "app.exe";
        fs::create_hard_link(replacement, "hard");
        fs::create_symlink(replacement, "sym");
        checkPublicationFailure(module, identity, replacement, FailureCode::OutputAlias);
        checkPublicationFailure(module, identity, "link/../app.exe", FailureCode::OutputAlias);
        checkPublicationFailure(module, identity, "hard", FailureCode::OutputAlias);
        checkPublicationFailure(module, identity, "sym", FailureCode::OutputAlias);

        writeBytes("swapped.ll", "previous", std::ios::trunc);
        (void)checkedOutputDestination(identity, "swapped.ll");
        fs::remove("swapped.ll");
        fs::create_hard_link(replacement, "swapped.ll");
        checkPublicationFailure(module, identity, "swapped.ll", FailureCode::OutputAlias);
        checkFileBytes("swapped.ll", bytes);

        fs::rename(replacement, source / "original.exe");
        writeBytes(replacement, "sentinel", std::ios::trunc);
        checkPublicationFailure(module, identity, replacement, FailureCode::OutputAlias);
        checkPublicationFailure(module, identity, "link/../app.exe", FailureCode::OutputAlias);
        checkPublicationFailure(module, identity, "hard", FailureCode::OutputAlias);
        checkPublicationFailure(module, identity, "sym", FailureCode::OutputAlias);
        checkFileBytes(replacement, "sentinel");
        checkFileBytes(source / "original.exe", bytes);

        fs::remove(replacement);
        checkPublicationFailure(module, identity, "link/../app.exe", FailureCode::OutputAlias);
        check(!fs::exists(replacement), "publication recreated the original input entry");
        // Equal bytes in a distinct physical file do not make that output an input alias.
        fs::copy_file(source / "original.exe", "app.exe");
        publishIR(module, identity, "app.exe");
        std::string expected;
        llvm::raw_string_ostream stream(expected);
        module.print(stream, nullptr);
        checkFileBytes("app.exe", expected);
        checkNoPublicationTemporary(source);
        checkNoPublicationTemporary(other);
    }

    void checkDetachedWriteFailure(const llvm::Module &module, const PublicationIdentity &identity,
                                   const fs::path &output) {
        writeBytes(output, "previous", std::ios::trunc);
        rlimit previousLimit{};
        check(getrlimit(RLIMIT_FSIZE, &previousLimit) == 0, "cannot read file size limit");
        struct sigaction previousAction{}, ignore{};
        ignore.sa_handler = SIG_IGN;
        check(sigemptyset(&ignore.sa_mask) == 0 &&
                  sigaction(SIGXFSZ, &ignore, &previousAction) == 0,
              "cannot ignore expected file size signal");
        llvm::scope_exit restore([&] {
            (void)setrlimit(RLIMIT_FSIZE, &previousLimit);
            (void)sigaction(SIGXFSZ, &previousAction, nullptr);
        });
        rlimit limited = previousLimit;
        limited.rlim_cur = 16;
        check(setrlimit(RLIMIT_FSIZE, &limited) == 0, "cannot set file size limit");

        checkPublicationFailure(module, identity, output, FailureCode::OutputWrite);
        checkFileBytes(output, "previous");
        checkNoPublicationTemporary(output.parent_path());
    }

    void checkDetachedPublicationFailures(const fs::path &directory, llvm::StringRef bytes,
                                          const llvm::Module &module) {
        fs::create_directory(directory);
        const auto path = directory / "input.exe";
        writeBytes(path, bytes, std::ios::trunc);
        const auto identity = [&] {
            ParsedImage image(InputFile(path), ParsePolicy::Inspection);
            return PublicationIdentity(image);
        }();

        checkPublicationFailure(module, identity, directory / "missing" / "guest.ll",
                                FailureCode::OutputCreate);
        const auto blocked = directory / "blocked";
        fs::create_directory(blocked);
        writeBytes(blocked / "sentinel", "previous", std::ios::trunc);
        checkPublicationFailure(module, identity, blocked, FailureCode::OutputReplace);
        checkFileBytes(blocked / "sentinel", "previous");
        checkNoPublicationTemporary(directory);
        checkDetachedWriteFailure(module, identity, directory / "guest.ll");
        checkFileBytes(path, bytes);
    }
} // namespace

int main(int argc, char **argv) try {
    check(argc == 2, "expected the minimal PE fixture");
    auto fixture = llvm::MemoryBuffer::getFile(argv[1]);
    check(static_cast<bool>(fixture), "could not load fixture");
    auto bytes = (*fixture)->getBuffer().str();
    constexpr std::size_t mebibyte = std::size_t{1024} * 1024;
    bytes.append(mebibyte, 'A');
    bytes.append(mebibyte, 'B');
    bytes.append(17, 'C');

    llvm::SmallString<128> temporary;

    if (auto ec = llvm::sys::fs::createUniqueDirectory("forge-input", temporary)) {
        throw std::system_error(ec);
    }

    llvm::scope_exit cleanup([&] { (void)llvm::sys::fs::remove_directories(temporary); });
    const forge::fs::path directory(temporary.c_str());
    const auto path = directory / "input.exe";
    checkRetainedInput(path, bytes, false);
    checkRetainedInput(path, bytes, true);
    checkReadFailures(path);
    checkRepeatedRead(path);

    llvm::LLVMContext context;
    llvm::Module module("detached_publication", context);
    resolveNativeTarget().configureModule(module);
    checkDetachedAliases(directory / "detached", bytes, module);
    checkDetachedPublicationFailures(directory / "failures", bytes, module);
} catch (const std::exception &error) {
    llvm::errs() << "input lifetime: " << error.what() << '\n';
    return 1;
}
