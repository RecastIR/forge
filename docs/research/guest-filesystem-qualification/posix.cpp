// Standalone FS.1 host-capability probe. It neither links nor qualifies Forge.
#include <algorithm>
#include <array>
#include <cerrno>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <fcntl.h>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <memory>
#include <poll.h>
#include <signal.h>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <sys/file.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <unistd.h>
#include <utility>
#include <vector>

#if defined(__APPLE__)
#include <sys/mount.h>
#else
#include <sys/vfs.h>
#endif

namespace {

    void require(bool condition, const char *operation) {
        if (!condition) {
            throw std::runtime_error(std::string(operation) + " (errno=" + std::to_string(errno) +
                                     ")");
        }
    }

    std::string quote(std::string_view value) {
        std::ostringstream output;
        output << '"';

        for (const char character : value) {
            const auto byte = static_cast<unsigned char>(character);
            if (byte == '"' || byte == '\\') {
                output << '\\' << static_cast<char>(byte);
            } else if (byte < 32) {
                output << "\\u00" << std::hex << std::setfill('0') << std::setw(2)
                       << static_cast<unsigned>(byte);
            } else {
                output << static_cast<char>(byte);
            }
        }

        output << '"';
        return output.str();
    }

    std::string hex(std::string_view value) {
        std::ostringstream output;

        for (const char character : value) {
            const auto byte = static_cast<unsigned char>(character);
            output << std::hex << std::setfill('0') << std::setw(2) << static_cast<unsigned>(byte);
        }

        return output.str();
    }

    struct Call {
        long long value;
        int error;
    };

    Call captured(long long value) {
        const int error = errno;
        return {value, value < 0 ? error : 0};
    }

    class Object {
      public:
        void raw(std::string_view name, std::string value) {
            fields_.push_back(quote(name) + ":" + std::move(value));
        }

        void text(std::string_view name, std::string_view value) { raw(name, quote(value)); }

        void number(std::string_view name, long long value) { raw(name, std::to_string(value)); }

        void boolean(std::string_view name, bool value) { raw(name, value ? "true" : "false"); }

        void call(std::string_view name, Call value) {
            raw(name, "{\"return\":" + std::to_string(value.value) + ",\"error\":" +
                          (value.value < 0 ? std::to_string(value.error) : "null") + "}");
        }

        std::string json() const {
            std::string result = "{";

            for (const auto &field : fields_) {
                if (result.size() > 1) {
                    result += ',';
                }

                result += field;
            }

            return result + "}";
        }

      private:
        std::vector<std::string> fields_;
    };

    class Descriptor {
      public:
        explicit Descriptor(int value) : value_(value) {
            require(value >= 0, "acquire descriptor");
        }

        Descriptor(const Descriptor &) = delete;
        Descriptor &operator=(const Descriptor &) = delete;

        Descriptor(Descriptor &&other) noexcept : value_(std::exchange(other.value_, -1)) {}

        Descriptor &operator=(Descriptor &&) = delete;

        ~Descriptor() {
            if (value_ >= 0) {
                // Never blindly retry close: ownership after EINTR is platform-specific.
                const auto result = finish();

                if (result.value < 0) {
                    std::cerr << "cleanup close failed: " << result.error << '\n';
                }
            }
        }

        int get() const { return value_; }

        Call finish() { return captured(close(std::exchange(value_, -1))); }

      private:
        int value_;
    };

    class TemporaryDirectory {
      public:
        explicit TemporaryDirectory(const std::string &parent) {
            std::string pattern = (std::filesystem::path(parent) / "forge-fs1-XXXXXX").string();
            std::vector<char> buffer(pattern.begin(), pattern.end());
            buffer.push_back('\0');
            const char *created = mkdtemp(buffer.data());
            require(created != nullptr, "create isolated temporary directory");
            path_ = created;
        }

        TemporaryDirectory(const TemporaryDirectory &) = delete;
        TemporaryDirectory &operator=(const TemporaryDirectory &) = delete;

        ~TemporaryDirectory() {
            std::error_code error;
            std::filesystem::remove_all(path_, error);

            if (error) {
                std::cerr << "temporary cleanup failed: " << error.message() << '\n';
            }
        }

        const std::string &path() const { return path_; }

      private:
        std::string path_;
    };

    struct stat status(int descriptor) {
        struct stat result{};
        require(fstat(descriptor, &result) == 0, "fstat retained capability");
        return result;
    }

    std::string identity(int descriptor) {
        const auto value = status(descriptor);
        Object result;
        result.text("device", std::to_string(static_cast<std::uint64_t>(value.st_dev)));
        result.text("inode", std::to_string(static_cast<std::uint64_t>(value.st_ino)));
        result.number("links", static_cast<long long>(value.st_nlink));
        return result.json();
    }

    Descriptor create(int root, const char *name, std::string_view bytes) {
        Descriptor result(
            openat(root, name, O_CREAT | O_EXCL | O_RDWR | O_CLOEXEC | O_NOFOLLOW, 0600));

        if (!bytes.empty()) {
            const auto written = captured(write(result.get(), bytes.data(), bytes.size()));
            require(written.value == static_cast<long long>(bytes.size()), "seed regular file");
        }

        require(lseek(result.get(), 0, SEEK_SET) == 0, "rewind seeded file");
        return result;
    }

    std::string contents(int descriptor) {
        std::array<char, 32> bytes{};
        const auto readResult = captured(pread(descriptor, bytes.data(), bytes.size(), 0));
        require(readResult.value >= 0, "read bounded file contents");
        return hex(std::string_view(bytes.data(), static_cast<std::size_t>(readResult.value)));
    }

    Object dispositions(int root) {
        Object result;
        auto seeded = create(root, "q1-existing", "abcdef");
        auto exclusive = captured(openat(root, "q1-existing", O_CREAT | O_EXCL | O_RDWR, 0600));
        result.call("exclusive_existing", exclusive);

        if (exclusive.value >= 0) {
            Descriptor unexpected(static_cast<int>(exclusive.value));
        }

        auto missing = captured(openat(root, "q1-missing", O_RDONLY | O_NOFOLLOW));
        result.call("missing_existing", missing);

        if (missing.value >= 0) {
            Descriptor unexpected(static_cast<int>(missing.value));
        }

        result.number("size_before", status(seeded.get()).st_size);
        const auto acquired =
            captured(openat(root, "q1-existing", O_RDWR | O_CLOEXEC | O_NOFOLLOW));
        result.call("nondestructive_open", acquired);
        Descriptor admitted(static_cast<int>(acquired.value));
        result.number("size_after_open", status(admitted.get()).st_size);
        const auto truncated = captured(ftruncate(admitted.get(), 0));
        result.call("truncate", truncated);
        result.number("size_after_truncate", status(admitted.get()).st_size);

        const auto creation =
            captured(openat(root, "q1-unpublished", O_CREAT | O_EXCL | O_RDWR, 0600));
        result.call("created", creation);
        Descriptor unpublished(static_cast<int>(creation.value));
        result.call("unpublished_close", unpublished.finish());
        struct stat named{};
        result.boolean("created_name_survives", fstatat(root, "q1-unpublished", &named, 0) == 0);
        return result;
    }

    Object openInstances(int root) {
        Object result;
        auto original = create(root, "q2-file", "abcd");
        Descriptor duplicate(dup(original.get()));
        Descriptor independent(openat(root, "q2-file", O_RDONLY | O_CLOEXEC | O_NOFOLLOW));
        char first = 0;
        char second = 0;
        char separate = 0;
        const auto firstRead = captured(read(original.get(), &first, 1));
        const auto duplicateRead = captured(read(duplicate.get(), &second, 1));
        const auto independentRead = captured(read(independent.get(), &separate, 1));
        result.call("original_read", firstRead);
        result.call("duplicate_read", duplicateRead);
        result.call("independent_read", independentRead);
        result.text("original_hex", firstRead.value == 1 ? hex(std::string_view(&first, 1)) : "");
        result.text("duplicate_hex",
                    duplicateRead.value == 1 ? hex(std::string_view(&second, 1)) : "");
        result.text("independent_hex",
                    independentRead.value == 1 ? hex(std::string_view(&separate, 1)) : "");
        result.number("original_position", lseek(original.get(), 0, SEEK_CUR));
        result.number("duplicate_position", lseek(duplicate.get(), 0, SEEK_CUR));
        result.number("independent_position", lseek(independent.get(), 0, SEEK_CUR));
        const int flags = fcntl(duplicate.get(), F_GETFL);
        require(flags >= 0 && fcntl(duplicate.get(), F_SETFL, flags | O_APPEND) == 0,
                "set append on duplicate");
        const int originalFlags = fcntl(original.get(), F_GETFL);
        const int duplicateFlags = fcntl(duplicate.get(), F_GETFL);
        const int independentFlags = fcntl(independent.get(), F_GETFL);
        require(originalFlags >= 0 && duplicateFlags >= 0 && independentFlags >= 0,
                "read status flags");
        result.boolean("original_append", (originalFlags & O_APPEND) != 0);
        result.boolean("duplicate_append", (duplicateFlags & O_APPEND) != 0);
        result.boolean("independent_append", (independentFlags & O_APPEND) != 0);
        result.call("original_close", original.finish());
        char remaining = 0;
        const auto afterClose = captured(read(duplicate.get(), &remaining, 1));
        result.call("duplicate_after_close", afterClose);
        result.text("duplicate_after_close_hex",
                    afterClose.value == 1 ? hex(std::string_view(&remaining, 1)) : "");
        return result;
    }

    Object objectNames(int root) {
        Object result;
        auto original = create(root, "q4-original", "old");
        result.raw("original_identity", identity(original.get()));
        require(linkat(root, "q4-original", root, "q4-link", 0) == 0, "make hard link");
        Descriptor hardlink(openat(root, "q4-link", O_RDONLY | O_NOFOLLOW));
        result.raw("hardlink_identity", identity(hardlink.get()));
        require(renameat(root, "q4-original", root, "q4-renamed") == 0, "rename open object");
        Descriptor renamed(openat(root, "q4-renamed", O_RDONLY | O_NOFOLLOW));
        result.raw("renamed_identity", identity(renamed.get()));

        auto replacement = create(root, "q4-replacement", "new");
        require(renameat(root, "q4-replacement", root, "q4-renamed") == 0, "replace existing name");
        Descriptor byName(openat(root, "q4-renamed", O_RDONLY | O_NOFOLLOW));
        result.raw("replacement_identity", identity(byName.get()));
        result.text("old_after_replace_hex", contents(original.get()));
        result.text("replacement_hex", contents(byName.get()));
        require(unlinkat(root, "q4-link", 0) == 0, "unlink last old name");
        result.raw("unlinked_identity", identity(original.get()));
        result.text("old_after_unlink_hex", contents(original.get()));

        auto recreated = create(root, "q4-link", "reborn");
        result.raw("recreated_identity", identity(recreated.get()));
        result.text("recreated_hex", contents(recreated.get()));
        return result;
    }

    void alternateName(Object &result, int root, const char *prefix, const char *original,
                       const char *alternative) {
        auto created = create(root, original, "name");
        result.raw(std::string(prefix) + "_original_identity", identity(created.get()));
        const auto lookup = captured(openat(root, alternative, O_RDONLY | O_NOFOLLOW));
        result.call(std::string(prefix) + "_lookup", lookup);

        if (lookup.value >= 0) {
            Descriptor found(static_cast<int>(lookup.value));
            result.raw(std::string(prefix) + "_lookup_identity", identity(found.get()));
        } else {
            result.raw(std::string(prefix) + "_lookup_identity", "null");
        }

        const auto collision = captured(openat(root, alternative, O_CREAT | O_EXCL | O_RDWR, 0600));
        result.call(std::string(prefix) + "_create", collision);

        if (collision.value >= 0) {
            Descriptor second(static_cast<int>(collision.value));
            result.raw(std::string(prefix) + "_second_identity", identity(second.get()));
        } else {
            result.raw(std::string(prefix) + "_second_identity", "null");
        }
    }

    std::string directoryNames(int root) {
        const int enumerator = openat(root, ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
        require(enumerator >= 0, "open private enumeration description");
        std::unique_ptr<DIR, int (*)(DIR *)> directory(fdopendir(enumerator), closedir);

        if (directory == nullptr) {
            const int savedError = errno;
            close(enumerator);
            errno = savedError;
            require(false, "fdopendir");
        }

        std::vector<std::string> names;

        for (;;) {
            errno = 0;
            const auto *entry = readdir(directory.get());

            if (entry == nullptr) {
                const int error = errno;
                const int closed = closedir(directory.release());
                require(error == 0 && closed == 0, "enumerate and close directory");
                break;
            }

            if (std::strcmp(entry->d_name, ".") != 0 && std::strcmp(entry->d_name, "..") != 0) {
                names.push_back(hex(entry->d_name));
            }
        }

        std::sort(names.begin(), names.end());
        std::string result = "[";

        for (const auto &name : names) {
            if (result.size() > 1) {
                result += ',';
            }

            result += quote(name);
        }

        return result + "]";
    }

    Object paths(int root) {
        Object result;
        alternateName(result, root, "case", "CaseProbe", "caseprobe");
        alternateName(result, root, "unicode", "unicode-\xc3\xa9", "unicode-e\xcc\x81");
        const auto invalid =
            captured(openat(root, "invalid-\xff", O_CREAT | O_EXCL | O_RDWR, 0600));
        result.call("invalid_utf8_create", invalid);

        if (invalid.value >= 0) {
            Descriptor accepted(static_cast<int>(invalid.value));
        }

        auto target = create(root, "q5-target", "target");
        require(symlinkat("q5-target", root, "q5-link") == 0, "make private symlink");
        const auto nofollow = captured(openat(root, "q5-link", O_RDONLY | O_CLOEXEC | O_NOFOLLOW));
        result.call("symlink_nofollow", nofollow);

        if (nofollow.value >= 0) {
            Descriptor unexpected(static_cast<int>(nofollow.value));
        }

        require(mkdirat(root, "q5-directory", 0700) == 0, "create subdirectory");
        Descriptor held(
            openat(root, "q5-directory", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW));
        auto child = create(held.get(), "child", "held");
        result.boolean("directory_is_regular", S_ISREG(status(held.get()).st_mode));
        require(renameat(root, "q5-directory", root, "q5-moved") == 0, "rename held directory");
        require(mkdirat(root, "q5-directory", 0700) == 0, "replace directory path");
        Descriptor retainedChild(openat(held.get(), "child", O_RDONLY | O_NOFOLLOW));
        result.text("held_directory_after_rename_hex", contents(retainedChild.get()));
        result.raw("names_hex", directoryNames(root));
        return result;
    }

    void partialEffects(Object &result, int root);

    Object transfers(int root) {
        static_assert(sizeof(off_t) >= 8, "FS.1 requires signed 64-bit native file offsets");
        Object result;
        auto file = create(root, "q6-file", "abc");
        std::array<char, 8> bytes{};
        result.call("zero_read", captured(read(file.get(), bytes.data(), 0)));
        const auto shortRead = captured(read(file.get(), bytes.data(), bytes.size()));
        result.call("short_read", shortRead);
        result.text("short_hex", shortRead.value >= 0
                                     ? hex(std::string_view(
                                           bytes.data(), static_cast<std::size_t>(shortRead.value)))
                                     : "");
        result.call("eof_read", captured(read(file.get(), bytes.data(), bytes.size())));
        result.call("zero_write", captured(write(file.get(), bytes.data(), 0)));
        constexpr off_t largeOffset = (static_cast<off_t>(1) << 32) + 17;
        result.call("large_seek", captured(lseek(file.get(), largeOffset, SEEK_SET)));
        result.call("large_write", captured(write(file.get(), "Z", 1)));
        result.number("large_size", status(file.get()).st_size);
        char largeByte = 0;
        const auto largeRead = captured(pread(file.get(), &largeByte, 1, largeOffset));
        result.call("large_pread", largeRead);
        result.text("large_hex", largeRead.value == 1 ? hex(std::string_view(&largeByte, 1)) : "");
        result.call("truncate", captured(ftruncate(file.get(), 2)));
        result.number("position_after_truncate", lseek(file.get(), 0, SEEK_CUR));
        result.number("size_after_truncate", status(file.get()).st_size);
        result.text("after_truncate_hex", contents(file.get()));

        auto appendSeed = create(root, "q6-append", "x");
        Descriptor first(openat(root, "q6-append", O_WRONLY | O_APPEND | O_NOFOLLOW));
        Descriptor second(openat(root, "q6-append", O_WRONLY | O_APPEND | O_NOFOLLOW));
        require(lseek(first.get(), 0, SEEK_SET) == 0 && lseek(second.get(), 0, SEEK_SET) == 0,
                "seek append descriptions");
        result.call("append_first", captured(write(first.get(), "A", 1)));
        result.call("append_second", captured(write(second.get(), "B", 1)));
        result.text("append_hex", contents(appendSeed.get()));
        result.call("fsync", captured(fsync(appendSeed.get())));

#if defined(__APPLE__)
        result.call("fullfsync", captured(fcntl(appendSeed.get(), F_FULLFSYNC)));
#else
        result.raw("fullfsync", "null");
#endif

        partialEffects(result, root);
        return result;
    }

    class Child {
      public:
        explicit Child(pid_t process) : process_(process) {
            require(process > 0, "parent child owner");
        }

        Child(const Child &) = delete;
        Child &operator=(const Child &) = delete;

        ~Child() {
            if (process_ > 0) {
                kill(process_, SIGKILL);
                int statusValue = 0;

                while (waitpid(process_, &statusValue, 0) < 0 && errno == EINTR) {
                }
            }
        }

        int finish() {
            int statusValue = 0;
            pid_t waited = 0;

            do {
                waited = waitpid(process_, &statusValue, 0);
            } while (waited < 0 && errno == EINTR);

            require(waited == process_, "reap child after completion handshake");
            process_ = -1;
            return WIFEXITED(statusValue) ? WEXITSTATUS(statusValue) : -1;
        }

      private:
        pid_t process_;
    };

    void transferBytes(int descriptor, void *data, std::size_t size, bool send) {
        auto *bytes = static_cast<char *>(data);
        std::size_t offset = 0;

        while (offset < size) {
            pollfd readiness{descriptor, static_cast<short>(send ? POLLOUT : POLLIN), 0};
            const auto ready = captured(poll(&readiness, 1, 5000));
            require(ready.value == 1, "bounded child handshake readiness");
            const auto count = send ? captured(write(descriptor, bytes + offset, size - offset))
                                    : captured(read(descriptor, bytes + offset, size - offset));

            if (count.value < 0 && count.error == EINTR) {
                continue;
            }

            require(count.value > 0, "complete child handshake");
            offset += static_cast<std::size_t>(count.value);
        }
    }

    struct PartialObservation {
        Call first;
        Call second;
    };

    [[noreturn]] void limitedWriter(int root, int startRead, int finishWrite) {
        try {
            char token = 0;
            transferBytes(startRead, &token, 1, false);
            struct rlimit limit{};
            require(getrlimit(RLIMIT_FSIZE, &limit) == 0 && limit.rlim_max >= 4,
                    "read child file-size limit");
            limit.rlim_cur = 4;
            require(setrlimit(RLIMIT_FSIZE, &limit) == 0, "set child-only file-size limit");
            struct sigaction ignored{};
            ignored.sa_handler = SIG_IGN;
            require(sigemptyset(&ignored.sa_mask) == 0 &&
                        sigaction(SIGXFSZ, &ignored, nullptr) == 0,
                    "ignore size-limit signal in child");
            Descriptor file(openat(root, "q6-partial", O_WRONLY | O_NOFOLLOW));
            PartialObservation observed{};
            observed.first = captured(write(file.get(), "ABCDEF", 6));
            observed.second = captured(write(file.get(), "G", 1));
            require(file.finish().value == 0, "close limited writer");
            transferBytes(finishWrite, &observed, sizeof(observed), true);
            close(startRead);
            close(finishWrite);
            close(root);
            _exit(0);
        } catch (...) {
            _exit(2);
        }
    }

    void partialEffects(Object &result, int root) {
        auto file = create(root, "q6-partial", "");
        std::array<int, 2> start{};
        std::array<int, 2> finish{};
        require(pipe(start.data()) == 0, "partial start barrier pipe");
        Descriptor startRead(start[0]);
        Descriptor startWrite(start[1]);
        require(pipe(finish.data()) == 0, "partial finish barrier pipe");
        Descriptor finishRead(finish[0]);
        Descriptor finishWrite(finish[1]);
        const auto process = fork();
        require(process >= 0, "fork bounded partial writer");

        if (process == 0) {
            file.finish();
            startWrite.finish();
            finishRead.finish();
            limitedWriter(root, startRead.get(), finishWrite.get());
        }

        Child child(process);
        startRead.finish();
        finishWrite.finish();
        char token = 'S';
        transferBytes(startWrite.get(), &token, 1, true);
        PartialObservation observed{};
        transferBytes(finishRead.get(), &observed, sizeof(observed), false);
        result.call("partial_first", observed.first);
        result.call("partial_second", observed.second);
        result.number("partial_child_exit", child.finish());
        result.number("partial_size", status(file.get()).st_size);
        result.text("partial_hex", contents(file.get()));
    }

    struct ChildObservation {
        Call opened;
        Call written;
        Call locked;
    };

    [[noreturn]] void nativeActor(int root, int parentFile, int startRead, int finishWrite) {
        // Close the inherited reference without unlocking its shared open description.
        close(parentFile);

        try {
            char token = 0;
            transferBytes(startRead, &token, 1, false);
            ChildObservation observed{};
            observed.opened = captured(openat(root, "q8-file", O_RDWR | O_NOFOLLOW));
            Descriptor file(static_cast<int>(observed.opened.value));
            observed.written = captured(pwrite(file.get(), "N", 1, 0));
            observed.locked = captured(flock(file.get(), LOCK_EX | LOCK_NB));
            require(file.finish().value == 0, "close uncooperative native actor");
            transferBytes(finishWrite, &observed, sizeof(observed), true);
            close(startRead);
            close(finishWrite);
            close(root);
            _exit(0);
        } catch (...) {
            _exit(2);
        }
    }

    Object coordination(int root) {
        Object result;
        auto file = create(root, "q8-file", "hold");
        const auto locked = captured(flock(file.get(), LOCK_EX | LOCK_NB));
        result.call("parent_lock", locked);
        require(locked.value == 0, "establish exclusive advisory lock");
        std::array<int, 2> start{};
        std::array<int, 2> finish{};
        require(pipe(start.data()) == 0, "start barrier pipe");
        Descriptor startRead(start[0]);
        Descriptor startWrite(start[1]);
        require(pipe(finish.data()) == 0, "finish barrier pipe");
        Descriptor finishRead(finish[0]);
        Descriptor finishWrite(finish[1]);
        const auto process = fork();
        require(process >= 0, "fork uncooperative native actor");

        if (process == 0) {
            startWrite.finish();
            finishRead.finish();
            nativeActor(root, file.get(), startRead.get(), finishWrite.get());
        }

        Child child(process);
        startRead.finish();
        finishWrite.finish();
        char token = 'S';
        transferBytes(startWrite.get(), &token, 1, true);
        ChildObservation observed{};
        transferBytes(finishRead.get(), &observed, sizeof(observed), false);
        result.call("child_open", observed.opened);
        result.call("child_write", observed.written);
        result.call("child_lock", observed.locked);
        result.number("child_exit", child.finish());
        result.text("content_hex", contents(file.get()));
        return result;
    }

    Object environment(int root) {
        Object result;
        utsname system{};
        require(uname(&system) == 0, "uname");
        struct statfs filesystem{};
        require(fstatfs(root, &filesystem) == 0, "filesystem identity");
        result.text("os", system.sysname);
        result.text("release", system.release);
        result.text("version", system.version);
        result.text("architecture", system.machine);
        result.text("compiler", __VERSION__);
        result.number("sizeof_off_t", sizeof(off_t));

#if defined(__APPLE__)
        result.text("filesystem", filesystem.f_fstypename);
        result.number("filesystem_flags", filesystem.f_flags);
        result.text("mount_point", filesystem.f_mntonname);
#else
        const auto type = static_cast<std::uint64_t>(filesystem.f_type);
        const char *name = "unknown-linux-filesystem";

        if (type == 0x794c7630) {
            name = "overlayfs";
        } else if (type == 0xef53) {
            name = "ext-family";
        } else if (type == 0x01021994) {
            name = "tmpfs";
        }

        result.text("filesystem", name);
        std::ostringstream magic;
        magic << "0x" << std::hex << type;
        result.text("filesystem_type_hex", magic.str());
        result.number("filesystem_flags", filesystem.f_flags);
#endif

        Object errors;
        errors.number("EEXIST", EEXIST);
        errors.number("ENOENT", ENOENT);
        errors.number("ELOOP", ELOOP);
        errors.number("EWOULDBLOCK", EWOULDBLOCK);
        errors.number("EFBIG", EFBIG);
        result.raw("errno_constants", errors.json());
        return result;
    }

    std::string parentDirectory(int argc, char **argv) {
        require(argc <= 2, "usage: posix [temporary-parent-directory]");

        if (argc == 2) {
            return argv[1];
        }

        const char *configured = std::getenv("FORGE_FS_PROBE_PARENT");

        if (configured != nullptr && configured[0] != '\0') {
            return configured;
        }

        const char *temporary = std::getenv("TMPDIR");
        return temporary != nullptr && temporary[0] != '\0' ? temporary : "/tmp";
    }

} // namespace

int main(int argc, char **argv) {
    try {
        TemporaryDirectory temporary(parentDirectory(argc, argv));
        Descriptor root(
            open(temporary.path().c_str(), O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW));
        Object result;
        result.text("schema", "forge-fs-native-v1");
#if defined(__APPLE__)
        result.text("platform", "darwin");
#else
        result.text("platform", "linux");
#endif
        result.raw("environment", environment(root.get()).json());
        std::vector<std::pair<std::string, Object>> scenarios;
        scenarios.emplace_back("FS-Q01", dispositions(root.get()));
        scenarios.emplace_back("FS-Q02", openInstances(root.get()));
        scenarios.emplace_back("FS-Q04", objectNames(root.get()));
        scenarios.emplace_back("FS-Q05", paths(root.get()));
        scenarios.emplace_back("FS-Q06", transfers(root.get()));
        scenarios.emplace_back("FS-Q08", coordination(root.get()));
        std::string rows = "[";

        for (const auto &[id, observations] : scenarios) {
            if (rows.size() > 1) {
                rows += ',';
            }

            rows += "{\"id\":" + quote(id) + ",\"observations\":" + observations.json() + "}";
        }

        result.raw("scenarios", rows + "]");
        std::cout << result.json() << '\n';
        return 0;
    } catch (const std::exception &error) {
        std::cerr << "FS.1 native probe failed: " << error.what() << '\n';
        return 2;
    }
}
