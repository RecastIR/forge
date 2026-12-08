#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00

#include <windows.h>

#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <initializer_list>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

// Original standalone native fixture. It does not link or execute Forge.
namespace {

    constexpr DWORD shareAll = FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE;
    constexpr DWORD waitMilliseconds = 5000;

    std::string boolean(bool value) { return value ? "true" : "false"; }

    std::string quote(const std::string &value) {
        std::string result = "\"";

        for (const unsigned char byte : value) {
            if (byte == '\\' || byte == '"') {
                result += '\\';
                result += static_cast<char>(byte);
            } else if (byte < 0x20) {
                char escape[7] = {};
                std::snprintf(escape, sizeof(escape), "\\u%04x", static_cast<unsigned>(byte));
                result += escape;
            } else {
                result += static_cast<char>(byte);
            }
        }

        return result + '"';
    }

    using Fields = std::initializer_list<std::pair<const char *, std::string>>;

    std::string object(Fields fields) {
        std::string result = "{";
        const char *separator = "";

        for (const auto &field : fields) {
            result += separator;
            result += quote(field.first) + ':' + field.second;
            separator = ",";
        }

        return result + '}';
    }

    std::string array(const std::vector<std::string> &values) {
        std::string result = "[";
        const char *separator = "";

        for (const auto &value : values) {
            result += separator;
            result += value;
            separator = ",";
        }

        return result + ']';
    }

    void require(bool condition, const char *operation) {
        if (!condition) {
            const auto error = GetLastError();
            throw std::runtime_error(std::string(operation) + ": Win32 error " +
                                     std::to_string(error));
        }
    }

    std::string utf8(const std::wstring &text) {
        if (text.empty()) {
            return {};
        }

        const auto length = static_cast<int>(text.size());
        const int count = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, text.data(), length,
                                              nullptr, 0, nullptr, nullptr);
        require(count > 0, "UTF-16 metadata conversion");
        std::string result(static_cast<std::size_t>(count), '\0');
        require(WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, text.data(), length,
                                    result.data(), count, nullptr, nullptr) == count,
                "UTF-16 metadata copy");
        return result;
    }

    class Handle {
      public:
        explicit Handle(HANDLE value = INVALID_HANDLE_VALUE) : value_(value) {}

        ~Handle() {
            if (valid()) {
                CloseHandle(value_);
            }
        }

        Handle(const Handle &) = delete;
        Handle &operator=(const Handle &) = delete;

        Handle(Handle &&other) noexcept : value_(other.release()) {}

        Handle &operator=(Handle &&) = delete;

        HANDLE get() const { return value_; }

        bool valid() const { return value_ != INVALID_HANDLE_VALUE && value_ != nullptr; }

        HANDLE release() {
            const auto value = value_;
            value_ = INVALID_HANDLE_VALUE;
            return value;
        }

        bool close() {
            if (!valid()) {
                return true;
            }

            return CloseHandle(release()) != FALSE;
        }

      private:
        HANDLE value_;
    };

    struct Open {
        Handle handle;
        DWORD error;
        bool errorDefined;
    };

    Open openFile(const std::wstring &path, DWORD access, DWORD share, DWORD disposition,
                  DWORD flags = FILE_ATTRIBUTE_NORMAL) {
        HANDLE handle =
            CreateFileW(path.c_str(), access, share, nullptr, disposition, flags, nullptr);
        const auto error = GetLastError();
        const bool errorDefined = handle == INVALID_HANDLE_VALUE || disposition == CREATE_ALWAYS ||
                                  disposition == OPEN_ALWAYS;
        return {Handle(handle), error, errorDefined};
    }

    std::string openFields(const Open &attempt) {
        return object({{"opened", boolean(attempt.handle.valid())},
                       {"error", attempt.errorDefined ? std::to_string(attempt.error) : "null"}});
    }

    Handle requiredOpen(const std::wstring &path, DWORD access = GENERIC_READ | GENERIC_WRITE,
                        DWORD share = shareAll, DWORD disposition = OPEN_EXISTING,
                        DWORD flags = FILE_ATTRIBUTE_NORMAL) {
        auto result = openFile(path, access, share, disposition, flags);
        require(result.handle.valid(), "fixture CreateFileW precondition");
        return std::move(result.handle);
    }

    Handle duplicate(HANDLE handle, DWORD access = 0, DWORD options = DUPLICATE_SAME_ACCESS) {
        HANDLE target = nullptr;
        require(DuplicateHandle(GetCurrentProcess(), handle, GetCurrentProcess(), &target, access,
                                FALSE, options) != FALSE,
                "fixture DuplicateHandle precondition");
        return Handle(target);
    }

    std::int64_t position(HANDLE handle, std::int64_t distance = 0, DWORD method = FILE_CURRENT) {
        LARGE_INTEGER amount = {};
        LARGE_INTEGER result = {};
        amount.QuadPart = distance;
        require(SetFilePointerEx(handle, amount, &result, method) != FALSE,
                "SetFilePointerEx query");
        return result.QuadPart;
    }

    std::int64_t size(HANDLE handle) {
        LARGE_INTEGER result = {};
        require(GetFileSizeEx(handle, &result) != FALSE, "GetFileSizeEx");
        return result.QuadPart;
    }

    std::string identity(HANDLE handle) {
        BY_HANDLE_FILE_INFORMATION result = {};
        require(GetFileInformationByHandle(handle, &result) != FALSE, "GetFileInformationByHandle");
        return object({{"volume_serial", std::to_string(result.dwVolumeSerialNumber)},
                       {"file_index_high", std::to_string(result.nFileIndexHigh)},
                       {"file_index_low", std::to_string(result.nFileIndexLow)}});
    }

    void writeSeed(HANDLE handle, const std::string &bytes) {
        DWORD count = 0;
        require(WriteFile(handle, bytes.data(), static_cast<DWORD>(bytes.size()), &count,
                          nullptr) != FALSE,
                "fixture WriteFile seed");
        require(count == bytes.size(), "complete fixture seed");
    }

    void seed(const std::wstring &path, const std::string &bytes = "abcd") {
        auto handle = requiredOpen(path, GENERIC_READ | GENERIC_WRITE, shareAll, CREATE_NEW);
        writeSeed(handle.get(), bytes);
        require(handle.close(), "close fixture seed");
    }

    unsigned readByte(HANDLE handle) {
        unsigned char byte = 0;
        DWORD count = 0;
        require(ReadFile(handle, &byte, 1, &count, nullptr) != FALSE, "read fixture byte");
        require(count == 1, "one fixture byte");
        return byte;
    }

    std::string hex(const std::string &bytes) {
        constexpr char digits[] = "0123456789abcdef";
        std::string result;

        for (const unsigned char byte : bytes) {
            result += digits[byte >> 4];
            result += digits[byte & 15];
        }

        return result;
    }

    std::string contents(const std::wstring &path) {
        auto handle = requiredOpen(path, GENERIC_READ);
        std::array<char, 32> bytes = {};
        DWORD count = 0;
        require(ReadFile(handle.get(), bytes.data(), static_cast<DWORD>(bytes.size()), &count,
                         nullptr) != FALSE,
                "read bounded fixture contents");
        require(size(handle.get()) <= static_cast<std::int64_t>(bytes.size()),
                "bounded contents precondition");
        return hex(std::string(bytes.data(), count));
    }

    std::string pathState(const std::wstring &path) {
        WIN32_FILE_ATTRIBUTE_DATA data = {};
        const BOOL result = GetFileAttributesExW(path.c_str(), GetFileExInfoStandard, &data);
        const auto error = GetLastError();
        const auto length =
            (static_cast<std::uint64_t>(data.nFileSizeHigh) << 32) | data.nFileSizeLow;
        return object({{"exists", boolean(result != FALSE)},
                       {"error", result ? "null" : std::to_string(error)},
                       {"size", result ? std::to_string(length) : "null"}});
    }

    class Directory {
      public:
        Directory() {
            std::array<wchar_t, MAX_PATH> temporary = {};
            const DWORD length =
                GetTempPathW(static_cast<DWORD>(temporary.size()), temporary.data());
            require(length > 0 && length < temporary.size(), "GetTempPathW");

            for (unsigned index = 0; index < 128; ++index) {
                root_ = std::wstring(temporary.data()) + L"forge-fs-" +
                        std::to_wstring(GetCurrentProcessId()) + L"-" +
                        std::to_wstring(GetTickCount64()) + L"-" + std::to_wstring(index);

                if (CreateDirectoryW(root_.c_str(), nullptr)) {
                    return;
                }

                require(GetLastError() == ERROR_ALREADY_EXISTS,
                        "create isolated temporary directory");
            }

            throw std::runtime_error("could not acquire isolated temporary directory");
        }

        ~Directory() {
            for (const auto &path : paths_) {
                DeleteFileW(path.c_str());
            }

            RemoveDirectoryW(root_.c_str());
        }

        Directory(const Directory &) = delete;
        Directory &operator=(const Directory &) = delete;

        const std::wstring &root() const { return root_; }

        std::wstring file(const std::wstring &name) {
            auto result = root_ + L"\\" + name;
            paths_.push_back(result);
            return result;
        }

        bool clean() {
            bool clean = true;

            for (const auto &path : paths_) {
                if (!DeleteFileW(path.c_str())) {
                    const auto error = GetLastError();
                    clean =
                        clean && (error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND);
                }
            }

            return RemoveDirectoryW(root_.c_str()) != FALSE && clean;
        }

      private:
        std::wstring root_;
        std::vector<std::wstring> paths_;
    };

    std::string scenario(const char *id, const std::string &observations) {
        return object({{"id", quote(id)}, {"observations", observations}});
    }

    std::string dispositions(Directory &directory) {
        std::vector<std::string> cases;
        const std::array<DWORD, 5> dispositions = {CREATE_NEW, CREATE_ALWAYS, OPEN_EXISTING,
                                                   OPEN_ALWAYS, TRUNCATE_EXISTING};

        for (const DWORD disposition : dispositions) {
            for (const bool exists : {false, true}) {
                const auto path = directory.file(L"disposition-" + std::to_wstring(disposition) +
                                                 (exists ? L"-exists.bin" : L"-missing.bin"));

                if (exists) {
                    seed(path);
                }

                auto attempt = openFile(path, GENERIC_READ | GENERIC_WRITE, shareAll, disposition);
                const auto observedSize =
                    attempt.handle.valid() ? std::to_string(size(attempt.handle.get())) : "null";
                const auto result = openFields(attempt);
                require(attempt.handle.close(), "close disposition result");
                const auto attributes = GetFileAttributesW(path.c_str());
                const bool existsAfter = attributes != INVALID_FILE_ATTRIBUTES;
                cases.push_back(
                    object({{"disposition", std::to_string(disposition)},
                            {"existed_before", boolean(exists)},
                            {"access", std::to_string(GENERIC_READ | GENERIC_WRITE)},
                            {"share", std::to_string(shareAll)},
                            {"result", result},
                            {"opened_size", observedSize},
                            {"state_after", pathState(path)},
                            {"contents_after_hex", existsAfter ? quote(contents(path)) : "null"}}));
            }
        }

        const auto conflictPath = directory.file(L"destructive-conflict.bin");
        seed(conflictPath);
        auto original = requiredOpen(conflictPath, GENERIC_READ, FILE_SHARE_READ);
        auto rejected = openFile(conflictPath, GENERIC_WRITE, shareAll, CREATE_ALWAYS);
        const auto conflict = openFields(rejected);
        require(rejected.handle.close(), "close unexpected destructive open");
        const auto sizeAfter = size(original.get());
        const auto contentAfter = contents(conflictPath);
        return scenario("FS-Q01", object({{"cases", array(cases)},
                                          {"sharing_conflict", conflict},
                                          {"conflict_size_after", std::to_string(sizeAfter)},
                                          {"conflict_contents_after_hex", quote(contentAfter)}}));
    }

    std::string duplication(Directory &directory) {
        const auto path = directory.file(L"duplicates.bin");
        seed(path);
        auto first = requiredOpen(path);
        auto copy = duplicate(first.get());
        auto independent = requiredOpen(path);
        const auto firstIdentity = identity(first.get());
        const auto independentIdentity = identity(independent.get());
        const auto firstByte = readByte(first.get());
        const auto copyByte = readByte(copy.get());
        const auto independentByte = readByte(independent.get());
        const auto sharedPosition = position(first.get());
        const auto independentPosition = position(independent.get());
        const bool firstClosed = first.close();
        const auto survivingByte = readByte(copy.get());
        const bool copyClosed = copy.close();
        const bool independentClosed = independent.close();
        return scenario("FS-Q02",
                        object({{"first_byte", std::to_string(firstByte)},
                                {"duplicate_byte", std::to_string(copyByte)},
                                {"independent_byte", std::to_string(independentByte)},
                                {"shared_position", std::to_string(sharedPosition)},
                                {"independent_position", std::to_string(independentPosition)},
                                {"original_identity", firstIdentity},
                                {"independent_identity", independentIdentity},
                                {"close_original_success", boolean(firstClosed)},
                                {"read_after_original_close", std::to_string(survivingByte)},
                                {"close_duplicate_success", boolean(copyClosed)},
                                {"close_independent_success", boolean(independentClosed)}}));
    }

    std::string attemptThenClose(const std::wstring &path, DWORD access, DWORD share,
                                 DWORD disposition = OPEN_EXISTING) {
        auto attempt = openFile(path, access, share, disposition);
        const auto result = openFields(attempt);
        require(attempt.handle.close(), "close observed open");
        return result;
    }

    std::string sharing(Directory &directory) {
        const auto path = directory.file(L"sharing.bin");
        seed(path);
        auto restrictive = requiredOpen(path, GENERIC_READ, FILE_SHARE_READ);
        auto copy = duplicate(restrictive.get());
        const auto accessConflict = attemptThenClose(path, GENERIC_WRITE, shareAll);
        require(restrictive.close(), "close restrictive source");
        const auto duplicateConflict = attemptThenClose(path, GENERIC_WRITE, shareAll);
        require(copy.close(), "close restrictive duplicate");
        const auto released = attemptThenClose(path, GENERIC_WRITE, shareAll);

        auto reader = requiredOpen(path, GENERIC_READ, shareAll);
        const auto shareConflict = attemptThenClose(path, GENERIC_READ, FILE_SHARE_WRITE);
        const auto metadata = attemptThenClose(path, 0, shareAll);
        require(reader.close(), "close reader");
        auto exclusive = requiredOpen(path, GENERIC_READ | GENERIC_WRITE, 0);
        const auto metadataZeroShare = attemptThenClose(path, 0, 0);
        require(exclusive.close(), "close exclusive data open");
        auto metadataFirst = requiredOpen(path, 0, 0);
        const auto dataAfterMetadata =
            attemptThenClose(path, GENERIC_READ | GENERIC_WRITE, shareAll);
        require(metadataFirst.close(), "close metadata-only zero-share open");
        return scenario("FS-Q03",
                        object({{"new_access_conflict", accessConflict},
                                {"after_original_close_conflict", duplicateConflict},
                                {"after_last_duplicate_close", released},
                                {"new_share_conflict", shareConflict},
                                {"metadata_only_open", metadata},
                                {"metadata_zero_share_during_exclusive_data", metadataZeroShare},
                                {"data_after_metadata_zero_share", dataAfterMetadata}}));
    }

    std::string names(Directory &directory) {
        const auto originalPath = directory.file(L"identity.bin");
        const auto linkPath = directory.file(L"identity-link.bin");
        const auto renamedPath = directory.file(L"identity-renamed.bin");
        const auto replacementPath = directory.file(L"replacement.bin");
        seed(originalPath, "A");
        auto original = requiredOpen(originalPath);
        const auto originalIdentity = identity(original.get());
        const BOOL linked = CreateHardLinkW(linkPath.c_str(), originalPath.c_str(), nullptr);
        const auto linkError = GetLastError();
        require(linked != FALSE, "NTFS hard-link precondition");
        auto alias = requiredOpen(linkPath);
        const auto linkIdentity = identity(alias.get());
        const BOOL renamed = MoveFileExW(originalPath.c_str(), renamedPath.c_str(), 0);
        const auto renameError = GetLastError();
        require(renamed != FALSE, "same-directory rename precondition");
        auto renamedOpen = requiredOpen(renamedPath);
        const auto renamedIdentity = identity(renamedOpen.get());
        const auto retainedByteAfterRename = readByte(original.get());
        position(original.get(), 0, FILE_BEGIN);
        seed(replacementPath, "B");
        auto replacement = requiredOpen(replacementPath);
        const auto replacementIdentity = identity(replacement.get());
        const BOOL openTargetReplaced =
            MoveFileExW(replacementPath.c_str(), renamedPath.c_str(), MOVEFILE_REPLACE_EXISTING);
        const auto openTargetError = GetLastError();
        auto targetAfterAttempt = requiredOpen(renamedPath);
        const auto targetIdentityAfterAttempt = identity(targetAfterAttempt.get());
        const auto targetByteAfterAttempt = readByte(targetAfterAttempt.get());
        const auto retainedByte = readByte(original.get());
        const auto aliasByte = readByte(alias.get());
        const auto sourceByte = readByte(replacement.get());
        const auto sourceStateAfterAttempt = pathState(replacementPath);
        const auto targetStateAfterAttempt = pathState(renamedPath);

        // Classic replacement is a separate case from rename with a live source.
        // Close every handle to both objects before the second replacement attempt.
        require(original.close(), "close original before classic replacement");
        require(alias.close(), "close alias before classic replacement");
        require(renamedOpen.close(), "close renamed open before classic replacement");
        require(replacement.close(), "close replacement source");
        require(targetAfterAttempt.close(), "close observed replacement target");
        const BOOL closedTargetReplaced =
            MoveFileExW(replacementPath.c_str(), renamedPath.c_str(), MOVEFILE_REPLACE_EXISTING);
        const auto closedTargetError = GetLastError();
        auto rebound = requiredOpen(renamedPath);
        auto reopenedAlias = requiredOpen(linkPath);
        const auto reboundIdentity = identity(rebound.get());
        const auto reopenedAliasIdentity = identity(reopenedAlias.get());
        const auto reboundByte = readByte(rebound.get());
        const auto reopenedAliasByte = readByte(reopenedAlias.get());
        return object(
            {{"hard_link_success", boolean(linked != FALSE)},
             {"hard_link_error", linked ? "null" : std::to_string(linkError)},
             {"rename_success", boolean(renamed != FALSE)},
             {"rename_error", renamed ? "null" : std::to_string(renameError)},
             {"original_identity", originalIdentity},
             {"hard_link_identity", linkIdentity},
             {"renamed_identity", renamedIdentity},
             {"replacement_identity", replacementIdentity},
             {"retained_byte_after_rename", std::to_string(retainedByteAfterRename)},
             {"open_target_replacement",
              object({{"success", boolean(openTargetReplaced != FALSE)},
                      {"error", openTargetReplaced ? "null" : std::to_string(openTargetError)}})},
             {"target_identity_after_open_attempt", targetIdentityAfterAttempt},
             {"target_byte_after_open_attempt", std::to_string(targetByteAfterAttempt)},
             {"retained_original_byte_before_close", std::to_string(retainedByte)},
             {"retained_alias_byte_before_close", std::to_string(aliasByte)},
             {"retained_source_byte_before_close", std::to_string(sourceByte)},
             {"source_state_after_open_attempt", sourceStateAfterAttempt},
             {"target_state_after_open_attempt", targetStateAfterAttempt},
             {"closed_target_replacement",
              object(
                  {{"success", boolean(closedTargetReplaced != FALSE)},
                   {"error", closedTargetReplaced ? "null" : std::to_string(closedTargetError)}})},
             {"rebound_target_identity", reboundIdentity},
             {"reopened_hardlink_identity", reopenedAliasIdentity},
             {"rebound_target_byte", std::to_string(reboundByte)},
             {"reopened_hardlink_byte", std::to_string(reopenedAliasByte)},
             {"source_state_after_closed_attempt", pathState(replacementPath)}});
    }

    std::string deletion(Directory &directory, bool explicitClassic) {
        const auto path =
            directory.file(explicitClassic ? L"classic-disposition.bin" : L"delete-file-api.bin");
        seed(path, "D");
        auto original = requiredOpen(path);
        auto copy = duplicate(original.get());
        const auto oldIdentity = identity(original.get());
        BOOL deleted = FALSE;
        DWORD error = 0;

        if (explicitClassic) {
            // Select the classic information class explicitly. The setter's only
            // remaining operation is close; independent data handles remain usable.
            auto setter = requiredOpen(path, DELETE, shareAll);
            FILE_DISPOSITION_INFO disposition = {};
            disposition.DeleteFile = TRUE;
            deleted = SetFileInformationByHandle(setter.get(), FileDispositionInfo, &disposition,
                                                 static_cast<DWORD>(sizeof(disposition)));
            error = GetLastError();
            require(setter.close(), "close explicit classic disposition setter");
        } else {
            deleted = DeleteFileW(path.c_str());
            error = GetLastError();
        }

        const auto stateAfterDelete = pathState(path);
        const auto reopenWhileOpen = attemptThenClose(path, GENERIC_READ, shareAll);
        require(original.close(), "close deletion original");
        const auto reopenWhileDuplicate = attemptThenClose(path, GENERIC_READ, shareAll);
        auto earlyRecreation = openFile(path, GENERIC_READ | GENERIC_WRITE, shareAll, CREATE_NEW);
        const auto earlyResult = openFields(earlyRecreation);
        const auto earlyIdentity =
            earlyRecreation.handle.valid() ? identity(earlyRecreation.handle.get()) : "null";
        // Any successful new binding must not redirect the retained old duplicate.
        const auto byte = readByte(copy.get());
        require(copy.close(), "close final old deletion duplicate");
        const auto afterClose = pathState(path);
        auto lateRecreation = openFile(path, GENERIC_READ | GENERIC_WRITE, shareAll, CREATE_NEW);
        const auto lateResult = openFields(lateRecreation);
        const auto lateIdentity =
            lateRecreation.handle.valid() ? identity(lateRecreation.handle.get()) : "null";
        auto finalName = requiredOpen(path, GENERIC_READ, shareAll);
        const auto finalIdentity = identity(finalName.get());
        return object({{"method", quote(explicitClassic ? "FileDispositionInfo" : "DeleteFileW")},
                       {"delete_success", boolean(deleted != FALSE)},
                       {"delete_error", deleted ? "null" : std::to_string(error)},
                       {"state_after_delete", stateAfterDelete},
                       {"reopen_while_open", reopenWhileOpen},
                       {"reopen_while_duplicate", reopenWhileDuplicate},
                       {"recreate_while_duplicate", earlyResult},
                       {"new_identity_while_duplicate", earlyIdentity},
                       {"retained_duplicate_byte", std::to_string(byte)},
                       {"state_after_final_old_close", afterClose},
                       {"recreation_after_final_old_close", lateResult},
                       {"new_identity_after_final_old_close", lateIdentity},
                       {"old_identity", oldIdentity},
                       {"final_name_identity", finalIdentity}});
    }

    std::string deleteOnClose(Directory &directory) {
        const auto path = directory.file(L"delete-on-close.bin");
        seed(path, "C");
        auto owner = requiredOpen(path, GENERIC_READ | DELETE, shareAll, OPEN_EXISTING,
                                  FILE_ATTRIBUTE_NORMAL | FILE_FLAG_DELETE_ON_CLOSE);
        auto copy = duplicate(owner.get());
        auto independent = requiredOpen(path, GENERIC_READ, shareAll);
        require(owner.close(), "close delete-on-close source");
        const auto afterSource = attemptThenClose(path, GENERIC_READ, shareAll);
        require(copy.close(), "close delete-on-close duplicate");
        const auto afterDuplicate = attemptThenClose(path, GENERIC_READ, shareAll);
        const auto byte = readByte(independent.get());
        require(independent.close(), "close independent deletion open");
        return object({{"reopen_after_source_close", afterSource},
                       {"reopen_after_duplicate_close", afterDuplicate},
                       {"independent_byte", std::to_string(byte)},
                       {"state_after_final_close", pathState(path)}});
    }

    std::string identityAndDeletion(Directory &directory) {
        const auto nameResults = names(directory);
        const auto deleteResults = deletion(directory, false);
        const auto classicResults = deletion(directory, true);
        const auto closeResults = deleteOnClose(directory);
        return scenario("FS-Q04", object({{"names", nameResults},
                                          {"delete_file_api", deleteResults},
                                          {"classic_disposition", classicResults},
                                          {"delete_on_close", closeResults}}));
    }

    std::string sameObjectAttempt(const std::wstring &path, const std::string &expectedIdentity) {
        auto attempt = openFile(path, GENERIC_READ, shareAll, OPEN_EXISTING);
        const auto observedIdentity =
            attempt.handle.valid() ? identity(attempt.handle.get()) : "null";
        return object(
            {{"result", openFields(attempt)},
             {"identity", observedIdentity},
             {"same_object",
              attempt.handle.valid() ? boolean(observedIdentity == expectedIdentity) : "null"}});
    }

    std::string pathProfile(Directory &directory) {
        const auto path = directory.file(L"case.txt");
        seed(path);
        auto original = requiredOpen(path);
        const auto referenceIdentity = identity(original.get());
        const auto caseVariant =
            sameObjectAttempt(directory.root() + L"\\CASE.TXT", referenceIdentity);
        const auto trailingDot = sameObjectAttempt(path + L".", referenceIdentity);
        const auto trailingSpace = sameObjectAttempt(path + L" ", referenceIdentity);
        const auto dotComponent =
            sameObjectAttempt(directory.root() + L"\\.\\case.txt", referenceIdentity);
        const auto extendedDot = sameObjectAttempt(L"\\\\?\\" + path + L".", referenceIdentity);

        const auto nfcPath = directory.file(L"unicode-\u00e9.txt");
        const auto nfdPath = directory.file(L"unicode-e\u0301.txt");
        auto nfc = openFile(nfcPath, GENERIC_READ | GENERIC_WRITE, shareAll, CREATE_NEW);
        auto nfd = openFile(nfdPath, GENERIC_READ | GENERIC_WRITE, shareAll, CREATE_NEW);
        const auto nfcIdentity = nfc.handle.valid() ? identity(nfc.handle.get()) : "null";
        const auto nfdIdentity = nfd.handle.valid() ? identity(nfd.handle.get()) : "null";
        const auto sameUnicode =
            nfc.handle.valid() && nfd.handle.valid() ? boolean(nfcIdentity == nfdIdentity) : "null";

        // Native WCHAR names can contain code units our proposed UTF-8 profile rejects.
        std::wstring malformedName = L"surrogate-";
        malformedName += static_cast<wchar_t>(0xD800);
        malformedName += L".bin";
        const auto malformedPath = directory.file(malformedName);
        auto malformed =
            openFile(malformedPath, GENERIC_READ | GENERIC_WRITE, shareAll, CREATE_NEW);
        return scenario("FS-Q05", object({{"case_variant", caseVariant},
                                          {"trailing_dot", trailingDot},
                                          {"trailing_space", trailingSpace},
                                          {"dot_component", dotComponent},
                                          {"extended_trailing_dot", extendedDot},
                                          {"unicode_nfc", openFields(nfc)},
                                          {"unicode_nfd", openFields(nfd)},
                                          {"unicode_nfc_identity", nfcIdentity},
                                          {"unicode_nfd_identity", nfdIdentity},
                                          {"unicode_same_object", sameUnicode},
                                          {"unpaired_surrogate", openFields(malformed)}}));
    }

    std::string ioResult(BOOL success, DWORD error, DWORD count, bool countDefined = true) {
        return object({{"success", boolean(success != FALSE)},
                       {"error", success ? "null" : std::to_string(error)},
                       {"count", success && countDefined ? std::to_string(count) : "null"}});
    }

    std::string transfers(Directory &directory) {
        const auto path = directory.file(L"transfer.bin");
        seed(path);
        auto handle = requiredOpen(path);
        std::array<char, 8> bytes = {};
        DWORD count = 99;
        const BOOL zeroRead = ReadFile(handle.get(), bytes.data(), 0, &count, nullptr);
        auto error = GetLastError();
        const auto zeroReadResult = ioResult(zeroRead, error, count);
        const auto afterZeroRead = position(handle.get());
        count = 99;
        const BOOL zeroWrite = WriteFile(handle.get(), "", 0, &count, nullptr);
        error = GetLastError();
        const auto zeroWriteResult = ioResult(zeroWrite, error, count);
        const auto afterZeroWrite = position(handle.get());
        const auto sizeAfterZero = size(handle.get());
        count = 99;
        const BOOL shortRead =
            ReadFile(handle.get(), bytes.data(), static_cast<DWORD>(bytes.size()), &count, nullptr);
        error = GetLastError();
        const auto shortResult = ioResult(shortRead, error, count);
        const auto shortBytes = shortRead ? quote(hex(std::string(bytes.data(), count))) : "null";
        count = 99;
        const BOOL eofRead = ReadFile(handle.get(), bytes.data(), 1, &count, nullptr);
        error = GetLastError();
        const auto eofResult = ioResult(eofRead, error, count);
        const auto afterEof = position(handle.get());

        constexpr std::int64_t largeOffset = (std::int64_t{1} << 32) + 17;
        const auto largePosition = position(handle.get(), largeOffset, FILE_BEGIN);
        const auto sizeAfterLargeSeek = size(handle.get());
        position(handle.get(), 0, FILE_BEGIN);
        LARGE_INTEGER negative = {};
        negative.QuadPart = -1;
        const BOOL negativeSeek = SetFilePointerEx(handle.get(), negative, nullptr, FILE_CURRENT);
        error = GetLastError();
        const auto negativeResult =
            object({{"success", boolean(negativeSeek != FALSE)},
                    {"error", negativeSeek ? "null" : std::to_string(error)}});
        position(handle.get(), 2, FILE_BEGIN);
        const BOOL truncated = SetEndOfFile(handle.get());
        error = GetLastError();
        const auto truncateResult = object({{"success", boolean(truncated != FALSE)},
                                            {"error", truncated ? "null" : std::to_string(error)},
                                            {"size", std::to_string(size(handle.get()))},
                                            {"position", std::to_string(position(handle.get()))}});
        const BOOL flushed = FlushFileBuffers(handle.get());
        error = GetLastError();
        const auto flushResult = object({{"success", boolean(flushed != FALSE)},
                                         {"error", flushed ? "null" : std::to_string(error)}});
        auto append = requiredOpen(path, FILE_APPEND_DATA, shareAll);
        count = 99;
        const BOOL appended = WriteFile(append.get(), "Z", 1, &count, nullptr);
        error = GetLastError();
        const auto appendResult = ioResult(appended, error, count);
        require(append.close(), "close append handle");
        auto readOnly = duplicate(handle.get(), FILE_GENERIC_READ, 0);
        count = 99;
        const BOOL rejectedWrite = WriteFile(readOnly.get(), "X", 1, &count, nullptr);
        error = GetLastError();
        const auto writeFailure = ioResult(rejectedWrite, error, count, false);
        require(readOnly.close(), "close reduced duplicate");
        const bool closed = handle.close();
        const auto closeError = GetLastError();
        return scenario("FS-Q06",
                        object({{"zero_read", zeroReadResult},
                                {"zero_read_position", std::to_string(afterZeroRead)},
                                {"zero_write", zeroWriteResult},
                                {"zero_write_position", std::to_string(afterZeroWrite)},
                                {"size_after_zero", std::to_string(sizeAfterZero)},
                                {"short_read", shortResult},
                                {"short_read_hex", shortBytes},
                                {"eof_read", eofResult},
                                {"position_after_eof", std::to_string(afterEof)},
                                {"large_position", std::to_string(largePosition)},
                                {"size_after_large_seek", std::to_string(sizeAfterLargeSeek)},
                                {"negative_seek", negativeResult},
                                {"truncate", truncateResult},
                                {"flush", flushResult},
                                {"append", appendResult},
                                {"reduced_rights_write", writeFailure},
                                {"contents_after_hex", quote(contents(path))},
                                {"close_success", boolean(closed)},
                                {"close_error", closed ? "null" : std::to_string(closeError)}}));
    }

    DWORD childOpen(const std::wstring &path, bool retire) {
        auto attempt = openFile(path, GENERIC_WRITE, retire ? 0 : shareAll, OPEN_EXISTING);

        if (!attempt.handle.valid()) {
            return attempt.error;
        }

        if (retire) {
            auto copy = duplicate(attempt.handle.get());
            writeSeed(copy.get(), "R");
            require(attempt.handle.close(), "child close original before retirement");
            // OS process retirement owns the deliberately unclosed duplicate.
            copy.release();
            ExitProcess(37);
        }

        if (!attempt.handle.close()) {
            return 0x10000U | GetLastError();
        }

        return 0;
    }

    DWORD runChild(const std::wstring &path, bool retire) {
        std::array<wchar_t, 32768> executable = {};
        const DWORD length =
            GetModuleFileNameW(nullptr, executable.data(), static_cast<DWORD>(executable.size()));
        require(length > 0 && length < executable.size(), "child executable path");
        std::wstring command = L"\"" + std::wstring(executable.data()) +
                               (retire ? L"\" --child-retire \"" : L"\" --child-open \"") + path +
                               L"\"";
        STARTUPINFOW startup = {};
        PROCESS_INFORMATION process = {};
        startup.cb = static_cast<DWORD>(sizeof(startup));
        require(CreateProcessW(nullptr, command.data(), nullptr, nullptr, FALSE, 0, nullptr,
                               nullptr, &startup, &process) != FALSE,
                "CreateProcessW child");
        Handle thread(process.hThread);
        Handle owner(process.hProcess);
        const auto waited = WaitForSingleObject(owner.get(), waitMilliseconds);

        if (waited != WAIT_OBJECT_0) {
            TerminateProcess(owner.get(), 0xFFFF);
            WaitForSingleObject(owner.get(), waitMilliseconds);
            throw std::runtime_error("bounded child wait failed: " + std::to_string(waited));
        }

        DWORD code = 0;
        require(GetExitCodeProcess(owner.get(), &code) != FALSE, "GetExitCodeProcess");
        return code;
    }

    std::string coordination(Directory &directory) {
        const auto path = directory.file(L"cross-process.bin");
        seed(path);
        auto first = requiredOpen(path, GENERIC_READ, FILE_SHARE_READ);
        auto copy = duplicate(first.get());
        const auto before = runChild(path, false);
        require(first.close(), "close cross-process source");
        const auto afterOriginal = runChild(path, false);
        require(copy.close(), "close cross-process duplicate");
        const auto afterLast = runChild(path, false);
        const auto retirement = runChild(path, true);
        auto reopened = openFile(path, GENERIC_READ, shareAll, OPEN_EXISTING);
        const auto reopenedResult = openFields(reopened);
        const auto byte =
            reopened.handle.valid() ? std::to_string(readByte(reopened.handle.get())) : "null";
        return scenario("FS-Q08",
                        object({{"child_before_close_exit", std::to_string(before)},
                                {"child_after_original_close_exit", std::to_string(afterOriginal)},
                                {"child_after_last_duplicate_exit", std::to_string(afterLast)},
                                {"retiring_child_exit", std::to_string(retirement)},
                                {"open_after_child_retirement", reopenedResult},
                                {"byte_after_child_retirement", byte}}));
    }

    std::string environment(const Directory &directory) {
        std::array<wchar_t, MAX_PATH> volumeRoot = {};
        std::array<wchar_t, MAX_PATH> filesystem = {};
        DWORD serial = 0;
        DWORD maximumComponent = 0;
        DWORD flags = 0;
        require(GetVolumePathNameW(directory.root().c_str(), volumeRoot.data(),
                                   static_cast<DWORD>(volumeRoot.size())) != FALSE,
                "GetVolumePathNameW");
        require(GetVolumeInformationW(volumeRoot.data(), nullptr, 0, &serial, &maximumComponent,
                                      &flags, filesystem.data(),
                                      static_cast<DWORD>(filesystem.size())) != FALSE,
                "GetVolumeInformationW");
        SYSTEM_INFO system = {};
        GetNativeSystemInfo(&system);
        auto directoryHandle = requiredOpen(directory.root(), FILE_READ_ATTRIBUTES, shareAll,
                                            OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS);
        FILE_CASE_SENSITIVE_INFO caseInfo = {};
        const BOOL caseQueried =
            GetFileInformationByHandleEx(directoryHandle.get(), FileCaseSensitiveInfo, &caseInfo,
                                         static_cast<DWORD>(sizeof(caseInfo)));
        const auto caseError = GetLastError();
        const auto caseConfiguration =
            object({{"success", boolean(caseQueried != FALSE)},
                    {"error", caseQueried ? "null" : std::to_string(caseError)},
                    {"flags", caseQueried ? std::to_string(caseInfo.Flags) : "null"}});
        OSVERSIONINFOW version = {};
        version.dwOSVersionInfoSize = static_cast<DWORD>(sizeof(version));
        using RtlGetVersionFunction = LONG(WINAPI *)(OSVERSIONINFOW *);
        const auto address = GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "RtlGetVersion");
        require(address != nullptr, "RtlGetVersion availability");
        // memcpy avoids an incompatible function-pointer cast diagnostic in /W4 /WX.
        RtlGetVersionFunction getVersion = nullptr;
        static_assert(sizeof(getVersion) == sizeof(address));
        std::memcpy(&getVersion, &address, sizeof(getVersion));
        require(getVersion(&version) == 0, "RtlGetVersion");
        const auto versionText = std::to_string(version.dwMajorVersion) + '.' +
                                 std::to_string(version.dwMinorVersion) + '.' +
                                 std::to_string(version.dwBuildNumber);
#if defined(_MSC_FULL_VER)
        const auto compiler = std::string("MSVC ") + std::to_string(_MSC_FULL_VER);
#else
        const auto compiler = std::string("non-MSVC compiler; record invocation in receipt");
#endif
        return object(
            {{"os", quote("Windows " + versionText)},
             {"architecture",
              quote(system.wProcessorArchitecture == PROCESSOR_ARCHITECTURE_AMD64 ? "x86_64"
                                                                                  : "other")},
             {"filesystem", quote(utf8(filesystem.data()))},
             {"compiler", quote(compiler)},
             {"pointer_bits", std::to_string(sizeof(void *) * 8)},
             {"volume_serial", std::to_string(serial)},
             {"volume_flags", std::to_string(flags)},
             {"maximum_component_utf16_units", std::to_string(maximumComponent)},
             {"drive_type", std::to_string(GetDriveTypeW(volumeRoot.data()))},
             {"temporary_directory", quote(utf8(directory.root()))},
             {"directory_case_configuration", caseConfiguration},
             {"case_behavior_probe", quote("FS-Q05.case_variant")},
             {"configuration",
              quote(
                  "normal Win32 paths; no explicit POSIX disposition flag; isolated directory; no "
                  "long-path manifest")}});
    }

} // namespace

int wmain(int argc, wchar_t **argv) {
    std::vector<std::string> results;
    std::string host = "{}";
    std::string failure = "null";
    bool cleaned = false;

    try {
        require(sizeof(void *) == 8, "Windows x64 fixture");

        if (argc == 3 && (std::wstring(argv[1]) == L"--child-open" ||
                          std::wstring(argv[1]) == L"--child-retire")) {
            return static_cast<int>(childOpen(argv[2], std::wstring(argv[1]) == L"--child-retire"));
        }

        require(argc == 1, "no fixture arguments");
        Directory directory;
        host = environment(directory);
        results.push_back(dispositions(directory));
        results.push_back(duplication(directory));
        results.push_back(sharing(directory));
        results.push_back(identityAndDeletion(directory));
        results.push_back(pathProfile(directory));
        results.push_back(transfers(directory));
        results.push_back(coordination(directory));
        cleaned = directory.clean();
        require(cleaned, "bounded temporary directory cleanup");
    } catch (const std::exception &error) {
        failure = quote(error.what());
        std::fprintf(stderr, "%s\n", error.what());
    }

    const auto result = object({{"schema", quote("forge-fs-native-v1")},
                                {"platform", quote("windows")},
                                {"environment", host},
                                {"scenarios", array(results)},
                                {"cleanup_success", boolean(cleaned)},
                                {"failure", failure}});
    std::puts(result.c_str());
    return failure == "null" ? 0 : 2;
}
