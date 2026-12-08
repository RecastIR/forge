// NET.1 standalone native mechanism characterization. No Forge code is linked.
#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0602
#include <windows.h>
#include <winsock2.h>
#include <ws2tcpip.h>
#else
#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <unistd.h>
#endif

#include <algorithm>
#include <array>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <thread>
#include <utility>
#include <vector>

namespace {
#if defined(_WIN32)
    using NativeSocket = SOCKET;
    using AddressLength = int;
    constexpr NativeSocket invalidSocket = INVALID_SOCKET;
    constexpr int wouldBlockError = WSAEWOULDBLOCK;
    constexpr int refusedError = WSAECONNREFUSED;
    constexpr int notConnectedError = WSAENOTCONN;
    constexpr int shutdownWrite = SD_SEND;
    constexpr const char *platform = "windows-x64";
#else
    using NativeSocket = int;
    using AddressLength = socklen_t;
    constexpr NativeSocket invalidSocket = -1;
    constexpr int wouldBlockError = EWOULDBLOCK;
    constexpr int refusedError = ECONNREFUSED;
    constexpr int notConnectedError = ENOTCONN;
    constexpr int shutdownWrite = SHUT_WR;
#if defined(__APPLE__)
    constexpr const char *platform = "darwin-arm64";
#else
    constexpr const char *platform = "linux-portability";
#endif
#endif

    constexpr int observationSchema = 2;
    constexpr int watchdogMilliseconds = 5000;
    bool CleanupFailed = false;

    int nativeError() {
#if defined(_WIN32)
        return WSAGetLastError();
#else
        return errno;
#endif
    }

    void clearNativeError() {
#if defined(_WIN32)
        WSASetLastError(0);
#else
        errno = 0;
#endif
    }

    void require(bool condition, const char *reason) {
        if (!condition) {
            throw std::runtime_error(std::string(reason) +
                                     " (native_error=" + std::to_string(nativeError()) + ")");
        }
    }

    struct Call {
        long long result;
        int error;
    };

    template <typename Function> Call capture(Function &&function) {
        clearNativeError();
        const auto result = static_cast<long long>(function());
        const auto error = nativeError();
        return {result, error};
    }

    std::string quote(std::string_view value) {
        std::ostringstream output;
        output << '"';

        for (const auto character : value) {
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

    std::string bytesHex(const char *data, std::size_t length) {
        std::ostringstream output;

        for (std::size_t index = 0; index < length; ++index) {
            output << std::hex << std::setfill('0') << std::setw(2)
                   << static_cast<unsigned>(static_cast<unsigned char>(data[index]));
        }

        return output.str();
    }

    class Observation {
      public:
        explicit Observation(std::string_view scenario) : scenario_(scenario) {}

        void number(std::string_view name, long long value) { raw(name, std::to_string(value)); }

        void text(std::string_view name, std::string_view value) { raw(name, quote(value)); }

        void boolean(std::string_view name, bool value) { raw(name, value ? "true" : "false"); }

        void identity(std::string_view name, NativeSocket value) {
            text(name, std::to_string(static_cast<unsigned long long>(value)));
        }

        void call(std::string_view name, Call value) {
            number(std::string(name) + "_return", value.result);
            number(std::string(name) + "_error", value.error);
        }

        void numbers(std::string_view name, const std::vector<long long> &values) {
            std::string output = "[";

            for (const auto value : values) {
                if (output.size() > 1) {
                    output += ',';
                }

                output += std::to_string(value);
            }

            raw(name, output + "]");
        }

        void emit() const {
            std::cout << "{\"schema\":" << observationSchema << ",\"scenario\":" << quote(scenario_)
                      << ",\"platform\":" << quote(platform) << ",\"values\":{";

            for (std::size_t index = 0; index < fields_.size(); ++index) {
                if (index != 0) {
                    std::cout << ',';
                }

                std::cout << fields_[index];
            }

            std::cout << "}}\n" << std::flush;
        }

      private:
        void raw(std::string_view name, std::string value) {
            fields_.push_back(quote(name) + ":" + std::move(value));
        }

        std::string scenario_;
        std::vector<std::string> fields_;
    };

    const char *scenario(const char *windows, const char *host) {
#if defined(_WIN32)
        (void)host;
        return windows;
#else
        (void)windows;
        return host;
#endif
    }

    Call closeSocket(NativeSocket value) {
#if defined(_WIN32)
        return capture([&] { return closesocket(value); });
#else
        return capture([&] { return close(value); });
#endif
    }

    class Socket {
      public:
        explicit Socket(NativeSocket value) : value_(value) {
            require(value != invalidSocket, "socket ownership acquisition");
        }

        Socket(const Socket &) = delete;
        Socket &operator=(const Socket &) = delete;

        Socket(Socket &&other) noexcept : value_(std::exchange(other.value_, invalidSocket)) {}

        Socket &operator=(Socket &&) = delete;

        ~Socket() {
            if (value_ != invalidSocket) {
                const auto result = finish();

                if (result.result != 0) {
                    CleanupFailed = true;
                    std::cerr << "socket cleanup failure: " << result.error << '\n';
                }
            }
        }

        NativeSocket get() const { return value_; }

        NativeSocket release() { return std::exchange(value_, invalidSocket); }

        Call finish() {
            // A close error is never retried against a potentially reused native identity.
            return closeSocket(std::exchange(value_, invalidSocket));
        }

      private:
        NativeSocket value_;
    };

    Socket createSocket(int type = SOCK_STREAM, int protocol = IPPROTO_TCP) {
#if defined(_WIN32)
        return Socket(WSASocketW(AF_INET, type, protocol, nullptr, 0, WSA_FLAG_OVERLAPPED));
#else
        return Socket(socket(AF_INET, type, protocol));
#endif
    }

    Call setOption(NativeSocket value, int level, int option, const void *data,
                   AddressLength size) {
        return capture([&] {
            return setsockopt(value, level, option, static_cast<const char *>(data), size);
        });
    }

    Call getOption(NativeSocket value, int level, int option, void *data, AddressLength &size) {
        return capture(
            [&] { return getsockopt(value, level, option, static_cast<char *>(data), &size); });
    }

    int integerOption(NativeSocket value, int level, int option, Observation *observation = nullptr,
                      std::string_view name = {}) {
        static_assert(sizeof(int) == 4);
        std::array<unsigned char, sizeof(int)> storage{};
        storage.fill(0xa5);
        auto size = static_cast<AddressLength>(storage.size());
        const auto call = getOption(value, level, option, storage.data(), size);
        bool shortBooleanOption = false;
#if defined(_WIN32)
        shortBooleanOption = (level == IPPROTO_TCP && option == TCP_NODELAY) ||
                             (level == SOL_SOCKET && option == SO_KEEPALIVE);
#endif
        const auto raw = bytesHex(reinterpret_cast<const char *>(storage.data()), storage.size());

        if (shortBooleanOption && observation != nullptr) {
            const auto prefix = std::string(name) + "_query";
            observation->call(prefix, call);
            observation->number(prefix + "_level", level);
            observation->number(prefix + "_option", option);
            observation->number(prefix + "_requested_length", storage.size());
            observation->number(prefix + "_returned_length", size);
            observation->text(prefix + "_storage_hex", raw);
        }

        const bool admittedWidth =
            size == static_cast<AddressLength>(sizeof(int)) || (shortBooleanOption && size == 1);

        if (call.result != 0 || !admittedWidth) {
            std::cerr << "getsockopt detail: socket=" << static_cast<unsigned long long>(value)
                      << " level=" << level << " option=" << option << " return=" << call.result
                      << " error=" << call.error << " requested_length=" << storage.size()
                      << " returned_length=" << size << " storage_hex=" << raw << '\n';
            throw std::runtime_error("integer getsockopt result/width contract");
        }

        if (size == 1) {
            return storage[0];
        }

        int result = 0;
        std::memcpy(&result, storage.data(), sizeof(result));
        return result;
    }

    Call nonblocking(NativeSocket value) {
#if defined(_WIN32)
        unsigned long enabled = 1;
        return capture([&] { return ioctlsocket(value, FIONBIO, &enabled); });
#else
        const auto flags = fcntl(value, F_GETFL, 0);
        require(flags >= 0, "F_GETFL");
        return capture([&] { return fcntl(value, F_SETFL, flags | O_NONBLOCK); });
#endif
    }

    sockaddr_in loopback(unsigned short port = 0) {
        sockaddr_in result{};
        result.sin_family = AF_INET;
        result.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        result.sin_port = htons(port);
#if defined(__APPLE__)
        result.sin_len = sizeof(result);
#endif
        return result;
    }

    sockaddr_in localAddress(NativeSocket value) {
        sockaddr_in address{};
        auto length = static_cast<AddressLength>(sizeof(address));
        const auto result = capture(
            [&] { return getsockname(value, reinterpret_cast<sockaddr *>(&address), &length); });
        require(result.result == 0 && length == static_cast<AddressLength>(sizeof(address)),
                "getsockname IPv4");
        return address;
    }

    sockaddr_in peerAddress(NativeSocket value) {
        sockaddr_in address{};
        auto length = static_cast<AddressLength>(sizeof(address));
        const auto result = capture(
            [&] { return getpeername(value, reinterpret_cast<sockaddr *>(&address), &length); });
        require(result.result == 0 && length == static_cast<AddressLength>(sizeof(address)),
                "getpeername IPv4");
        return address;
    }

    Call bindLoopback(NativeSocket value, unsigned short port = 0) {
        const auto address = loopback(port);
        return capture([&] {
            return bind(value, reinterpret_cast<const sockaddr *>(&address), sizeof(address));
        });
    }

    struct Ready {
        Call call;
        bool read;
        bool write;
        bool exception;
        long long seconds;
        long long microseconds;
    };

    Ready readiness(NativeSocket value, bool read, bool write, int milliseconds) {
        fd_set reads;
        fd_set writes;
        fd_set exceptions;
        FD_ZERO(&reads);
        FD_ZERO(&writes);
        FD_ZERO(&exceptions);
#if !defined(_WIN32)
        require(value >= 0 && value < FD_SETSIZE, "native fd_set bound");
#endif

        if (read) {
            FD_SET(value, &reads);
        }

        if (write) {
            FD_SET(value, &writes);
        }

        FD_SET(value, &exceptions);
        timeval timeout{};
        timeout.tv_sec = milliseconds / 1000;
        timeout.tv_usec = (milliseconds % 1000) * 1000;
#if defined(_WIN32)
        // Winsock ignores nfds; a guest adapter cannot reuse the POSIX meaning.
        constexpr int nfds = 0;
#else
        const auto nfds = value + 1;
#endif
        const auto result = capture([&] {
            return select(nfds, read ? &reads : nullptr, write ? &writes : nullptr, &exceptions,
                          &timeout);
        });
        return {result,
                read && FD_ISSET(value, &reads) != 0,
                write && FD_ISSET(value, &writes) != 0,
                FD_ISSET(value, &exceptions) != 0,
                timeout.tv_sec,
                timeout.tv_usec};
    }

    void recordReady(Observation &output, std::string_view name, const Ready &ready) {
        output.call(name, ready.call);
        output.boolean(std::string(name) + "_read", ready.read);
        output.boolean(std::string(name) + "_write", ready.write);
        output.boolean(std::string(name) + "_exception", ready.exception);
        output.number(std::string(name) + "_timeout_seconds", ready.seconds);
        output.number(std::string(name) + "_timeout_microseconds", ready.microseconds);
    }

    void requireRead(NativeSocket value) {
        const auto ready = readiness(value, true, false, watchdogMilliseconds);
        require(ready.call.result > 0 && ready.read, "bounded readable barrier");
    }

    bool connectionPending(Call value) {
#if defined(_WIN32)
        return value.result < 0 && value.error == WSAEWOULDBLOCK;
#else
        return value.result < 0 && (value.error == EINPROGRESS || value.error == EWOULDBLOCK);
#endif
    }

    Call beginConnect(NativeSocket value, const sockaddr_in &address) {
        return capture([&] {
            return connect(value, reinterpret_cast<const sockaddr *>(&address), sizeof(address));
        });
    }

    void connectBounded(NativeSocket value, const sockaddr_in &address) {
        require(nonblocking(value).result == 0, "nonblocking connect mode");
        const auto initiation = beginConnect(value, address);
        require(initiation.result == 0 || connectionPending(initiation), "connect initiation");

        if (initiation.result != 0) {
            const auto ready = readiness(value, false, true, watchdogMilliseconds);
            require(ready.call.result > 0, "connect completion readiness");
        }

        require(integerOption(value, SOL_SOCKET, SO_ERROR) == 0, "connect SO_ERROR success");
    }

    Socket listener() {
        auto result = createSocket();
        require(bindLoopback(result.get()).result == 0, "ephemeral loopback bind");
        require(nonblocking(result.get()).result == 0, "listener nonblocking mode");
        require(listen(result.get(), 4) == 0, "listen");
        return result;
    }

    Socket acceptReady(NativeSocket value) {
        requireRead(value);
        sockaddr_in source{};
        auto length = static_cast<AddressLength>(sizeof(source));
        return Socket(accept(value, reinterpret_cast<sockaddr *>(&source), &length));
    }

    struct Pair {
        Socket client;
        Socket server;
    };

    Pair connectedPair() {
        auto listening = listener();
        auto client = createSocket();
        connectBounded(client.get(), localAddress(listening.get()));
        auto server = acceptReady(listening.get());
        require(nonblocking(server.get()).result == 0, "accepted socket nonblocking mode");
        return {std::move(client), std::move(server)};
    }

    Call sendBytes(NativeSocket value, const char *bytes, int length, int flags = 0) {
        return capture([&] { return send(value, bytes, length, flags); });
    }

    Call receiveBytes(NativeSocket value, char *bytes, int length, int flags = 0) {
        return capture([&] { return recv(value, bytes, length, flags); });
    }

    void abiObservation() {
        Observation output("NET-ABI");
        output.number("pointer_bytes", sizeof(void *));
        output.number("socket_bytes", sizeof(NativeSocket));
        output.number("sockaddr_bytes", sizeof(sockaddr));
        output.number("sockaddr_in_bytes", sizeof(sockaddr_in));
        output.number("sockaddr_in_family_offset", offsetof(sockaddr_in, sin_family));
        output.number("sockaddr_in_port_offset", offsetof(sockaddr_in, sin_port));
        output.number("sockaddr_in_address_offset", offsetof(sockaddr_in, sin_addr));
        output.number("sockaddr_in6_bytes", sizeof(sockaddr_in6));
        output.number("fd_set_bytes", sizeof(fd_set));
        output.number("fd_set_capacity", FD_SETSIZE);
        output.number("timeval_bytes", sizeof(timeval));
        output.number("linger_bytes", sizeof(linger));
        output.number("address_length_bytes", sizeof(AddressLength));
#if defined(_WIN32)
        output.number("fd_set_count_offset", offsetof(fd_set, fd_count));
        output.number("fd_set_array_offset", offsetof(fd_set, fd_array));
        output.number("wsabuf_bytes", sizeof(WSABUF));
        output.number("wsabuf_pointer_offset", offsetof(WSABUF, buf));
        output.number("overlapped_bytes", sizeof(WSAOVERLAPPED));
        output.number("overlapped_event_offset", offsetof(WSAOVERLAPPED, hEvent));
#endif
        output.emit();
    }

#if defined(_WIN32)
    class Startup {
      public:
        Startup() {
            WSADATA data{};
            require(WSAStartup(MAKEWORD(2, 2), &data) == 0, "fixture Winsock initialization");
        }

        Startup(const Startup &) = delete;
        Startup &operator=(const Startup &) = delete;

        ~Startup() {
            if (WSACleanup() != 0) {
                CleanupFailed = true;
                std::cerr << "fixture Winsock cleanup failed\n";
            }
        }
    };

    void initializationObservation() {
        Observation output("NET-W01");
        clearNativeError();
        const auto uninitialized = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
        const auto uninitializedError = nativeError();
        require(uninitialized == INVALID_SOCKET, "pre-startup socket rejected");
        output.boolean("before_startup_invalid", uninitialized == INVALID_SOCKET);
        output.number("before_startup_error", uninitializedError);
        WSADATA first{};
        WSADATA second{};
        const auto startupFirst = WSAStartup(MAKEWORD(2, 2), &first);
        const auto startupSecond = WSAStartup(MAKEWORD(2, 2), &second);
        output.number("startup_first_return", startupFirst);
        output.number("startup_second_return", startupSecond);
        output.number("negotiated_version", first.wVersion);
        output.number("highest_version", first.wHighVersion);
        require(startupFirst == 0 && startupSecond == 0, "double startup");
        const auto live = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
        require(live != INVALID_SOCKET, "socket with two startup references");
        output.identity("live_socket", live);
        const auto cleanupFirst = capture([] { return WSACleanup(); });
        output.call("cleanup_first", cleanupFirst);
        output.number("type_after_nonfinal_cleanup", integerOption(live, SOL_SOCKET, SO_TYPE));

        int childBefore = -1;
        int childAfter = -1;
        std::atomic<bool> childStart{false};
        std::atomic<bool> childDone{false};
        std::thread child([&] {
            while (!childStart.load(std::memory_order_acquire)) {
            }

            childBefore = WSAGetLastError();
            WSASetLastError(WSAEACCES);
            childAfter = WSAGetLastError();
            childDone.store(true, std::memory_order_release);
        });
        WSASetLastError(WSAEINTR);
        childStart.store(true, std::memory_order_release);
        const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(5);

        while (!childDone.load(std::memory_order_acquire)) {
            if (std::chrono::steady_clock::now() >= deadline) {
                std::cerr << "thread-error handshake watchdog expired\n";
                ExitProcess(2);
            }
        }

        const auto parentError = WSAGetLastError();
        child.join();
        output.number("parent_wsa_error_after_child", parentError);
        output.number("child_wsa_error_before", childBefore);
        output.number("child_wsa_error_after", childAfter);
        SetLastError(ERROR_ACCESS_DENIED);
        output.number("wsa_after_win32_set", WSAGetLastError());
        WSASetLastError(WSAEWOULDBLOCK);
        output.number("win32_after_wsa_set", GetLastError());

        const auto cleanupFinal = capture([] { return WSACleanup(); });
        output.call("cleanup_final", cleanupFinal);
        const auto closeUninitialized = closeSocket(live);
        output.call("close_without_startup", closeUninitialized);
        WSADATA restarted{};
        const auto startupRestart = WSAStartup(MAKEWORD(2, 2), &restarted);
        output.number("startup_restart_return", startupRestart);
        require(startupRestart == 0, "startup after final cleanup");
        output.call("close_retired_socket", closeSocket(live));
        output.call("cleanup_restart", capture([] { return WSACleanup(); }));
        output.emit();
    }
#endif

    void endpointObservation() {
        Observation output(scenario("NET-W02", "NET-H01"));
        auto listening = listener();
        const int noDelay = 1;
        require(setOption(listening.get(), IPPROTO_TCP, TCP_NODELAY, &noDelay, sizeof(noDelay))
                        .result == 0,
                "listener TCP_NODELAY");
        auto client = createSocket();
        const auto listenAddress = localAddress(listening.get());
        connectBounded(client.get(), listenAddress);
        auto accepted = acceptReady(listening.get());
        const auto clientLocal = localAddress(client.get());
        const auto acceptedLocal = localAddress(accepted.get());
        const auto acceptedPeer = peerAddress(accepted.get());
        output.identity("listener", listening.get());
        output.identity("client", client.get());
        output.identity("accepted", accepted.get());
        output.number("listener_port", ntohs(listenAddress.sin_port));
        output.number("client_port", ntohs(clientLocal.sin_port));
        output.number("accepted_local_port", ntohs(acceptedLocal.sin_port));
        output.number("accepted_peer_port", ntohs(acceptedPeer.sin_port));
        output.number("accepted_family", acceptedLocal.sin_family);
        output.number("accepted_address", ntohl(acceptedLocal.sin_addr.s_addr));
        output.number("accepted_nodelay", integerOption(accepted.get(), IPPROTO_TCP, TCP_NODELAY,
                                                        &output, "accepted_nodelay"));
#if defined(_WIN32)
        const DWORD timeout = 200;
        require(
            setOption(accepted.get(), SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)).result ==
                0,
            "accepted probe timeout bound");
        char byte = 0;
        output.call("inherited_empty_receive", receiveBytes(accepted.get(), &byte, 1));
#else
        const auto acceptedFlags = fcntl(accepted.get(), F_GETFL, 0);
        require(acceptedFlags >= 0, "accepted flags observation");
        output.boolean("accepted_nonblocking", (acceptedFlags & O_NONBLOCK) != 0);
#endif
        output.emit();
    }

    void transferObservation() {
        Observation output(scenario("NET-W03", "NET-H03a"));
        auto pair = connectedPair();
        const std::string source = "abcde";
        const auto sent =
            sendBytes(pair.client.get(), source.data(), static_cast<int>(source.size()));
        require(sent.result == 5, "small controlled TCP send");
        requireRead(pair.server.get());
        std::array<char, 8> destination{};
        const auto first = receiveBytes(pair.server.get(), destination.data(), 2);
        require(first.result > 0 && first.result <= 2, "first TCP receive progress");
        std::vector<long long> reads{first.result};
        auto total = first.result;

        while (total < sent.result) {
            requireRead(pair.server.get());
            const auto next = receiveBytes(pair.server.get(), destination.data() + total,
                                           static_cast<int>(sent.result - total));
            require(next.result > 0, "remaining TCP receive progress");
            reads.push_back(next.result);
            total += next.result;
        }

        const auto zeroSend = sendBytes(pair.client.get(), source.data(), 0);
        const auto shut = capture([&] { return shutdown(pair.client.get(), shutdownWrite); });
        require(shut.result == 0, "graceful write shutdown");
        requireRead(pair.server.get());
        const auto eof = receiveBytes(pair.server.get(), destination.data() + 5, 1);
        const auto zeroReceive = receiveBytes(pair.server.get(), destination.data() + 5, 0);
        output.call("send", sent);
        output.numbers("receive_counts", reads);
        output.number("receive_total", total);
        output.text("payload_hex", bytesHex(destination.data(), 5));
        output.call("zero_send", zeroSend);
        output.call("shutdown_write", shut);
        output.call("eof_receive", eof);
        output.call("zero_receive_at_eof", zeroReceive);
        output.emit();
    }

    void connectObservation() {
        Observation output(scenario("NET-W04", "NET-H02"));
        auto listening = listener();
        clearNativeError();
        const auto absent = accept(listening.get(), nullptr, nullptr);
        const auto absentError = nativeError();
        require(absent == invalidSocket, "empty nonblocking accept");
        output.boolean("empty_accept_invalid", absent == invalidSocket);
        output.number("empty_accept_error", absentError);
        auto client = createSocket();
        require(nonblocking(client.get()).result == 0, "client nonblocking");
        const auto started = beginConnect(client.get(), localAddress(listening.get()));
        output.call("connect", started);
        require(started.result == 0 || connectionPending(started), "connect accepted or pending");
        const auto ready = readiness(client.get(), false, true, watchdogMilliseconds);
        recordReady(output, "success_ready", ready);
        output.number("success_so_error", integerOption(client.get(), SOL_SOCKET, SO_ERROR));
        auto accepted = acceptReady(listening.get());
        output.number("connected_peer_port", ntohs(peerAddress(client.get()).sin_port));
        output.number("listener_port", ntohs(localAddress(listening.get()).sin_port));

        // Retain the bound endpoint. Darwin can drop its SYN while the CLOSED
        // TCP control block awaits listen/connect, leaving the attempt pending.
        auto reserved = createSocket();
        require(bindLoopback(reserved.get()).result == 0, "reserved nonlistener endpoint");
        const auto reservedAddress = localAddress(reserved.get());
        auto probe = createSocket();
        require(nonblocking(probe.get()).result == 0, "nonlistener client nonblocking");
        output.identity("nonlistener_endpoint", reserved.get());
        output.identity("nonlistener_probe", probe.get());
        output.number("nonlistener_port", ntohs(reservedAddress.sin_port));
        const auto probeStart = beginConnect(probe.get(), reservedAddress);
        output.call("nonlistener_connect", probeStart);
        const auto probeReady = readiness(probe.get(), false, true, watchdogMilliseconds);
        recordReady(output, "nonlistener_ready", probeReady);
        int probeError = -1;
        auto errorLength = static_cast<AddressLength>(sizeof(probeError));
        const auto queried = getOption(probe.get(), SOL_SOCKET, SO_ERROR, &probeError, errorLength);
        output.call("nonlistener_so_error_query", queried);
        output.number("nonlistener_so_error_length", errorLength);
        output.number("nonlistener_so_error", probeError);
        sockaddr_in notPeer{};
        auto length = static_cast<AddressLength>(sizeof(notPeer));
        const auto peerQuery = capture([&] {
            return getpeername(probe.get(), reinterpret_cast<sockaddr *>(&notPeer), &length);
        });
        output.call("nonlistener_getpeername", peerQuery);
        const bool hasError =
            queried.result == 0 && errorLength == static_cast<AddressLength>(sizeof(probeError));
        const bool notConnected = peerQuery.result == -1 && peerQuery.error == notConnectedError;
        const bool pending = connectionPending(probeStart) && probeReady.call.result == 0 &&
                             !probeReady.read && !probeReady.write && !probeReady.exception &&
                             hasError && probeError == 0 && notConnected;
        const bool refused =
            probeStart.result == -1 &&
            (connectionPending(probeStart) || probeStart.error == refusedError) &&
            probeReady.call.result > 0 && hasError &&
            (probeError == refusedError || (probeStart.error == refusedError && probeError == 0)) &&
            notConnected;
        output.text("nonlistener_observation", pending   ? "pending"
                                               : refused ? "refused"
                                                         : "unclassified");
        output.emit();
    }

#if defined(__APPLE__)
    void retainedPortRefusalObservation() {
        Observation output("NET-H02b");
        auto listening = listener();
        const auto listenAddress = localAddress(listening.get());
        auto control = createSocket();
        connectBounded(control.get(), listenAddress);
        auto anchor = acceptReady(listening.get());
        require(nonblocking(anchor.get()).result == 0, "retained anchor nonblocking");
        const auto anchorLocal = localAddress(anchor.get());
        const auto anchorPeer = peerAddress(anchor.get());
        const auto controlLocal = localAddress(control.get());
        output.identity("closed_listener", listening.get());
        output.identity("anchor", anchor.get());
        output.identity("control_peer", control.get());
        output.number("listener_port", ntohs(listenAddress.sin_port));
        output.number("anchor_local_port", ntohs(anchorLocal.sin_port));
        output.number("anchor_peer_port", ntohs(anchorPeer.sin_port));
        output.number("control_local_port", ntohs(controlLocal.sin_port));
        output.number("anchor_family", anchorLocal.sin_family);
        output.number("anchor_address", ntohl(anchorLocal.sin_addr.s_addr));
        output.call("close_listener", listening.finish());

        // The established anchor retains its local port without accepting a new
        // foreign tuple. Observe the ordinary bind exclusion before probing it.
        auto bindProbe = createSocket();
        output.identity("bind_probe", bindProbe.get());
        output.call("competing_bind", bindLoopback(bindProbe.get(), ntohs(anchorLocal.sin_port)));
        auto probe = createSocket();
        require(nonblocking(probe.get()).result == 0, "retained-port probe nonblocking");
        output.identity("probe", probe.get());
        output.call("refused_connect", beginConnect(probe.get(), anchorLocal));
        const auto ready = readiness(probe.get(), false, true, watchdogMilliseconds);
        recordReady(output, "failure_ready", ready);
        int error = -1;
        auto errorLength = static_cast<AddressLength>(sizeof(error));
        output.call("failure_so_error_query",
                    getOption(probe.get(), SOL_SOCKET, SO_ERROR, &error, errorLength));
        output.number("failure_so_error_length", errorLength);
        output.number("failure_so_error", error);
        sockaddr_in peer{};
        auto length = static_cast<AddressLength>(sizeof(peer));
        output.call("failed_getpeername", capture([&] {
                        return getpeername(probe.get(), reinterpret_cast<sockaddr *>(&peer),
                                           &length);
                    }));

        // The pre-existing connection stays usable while the new tuple fails.
        const auto sent = sendBytes(control.get(), "A", 1);
        output.call("control_send", sent);
        require(sent.result == 1, "retained control connection send");
        requireRead(anchor.get());
        char byte = '?';
        output.call("anchor_receive", receiveBytes(anchor.get(), &byte, 1));
        output.number("anchor_byte", static_cast<unsigned char>(byte));
        output.emit();
    }
#endif

    void readinessObservation() {
        Observation output(scenario("NET-W05", "NET-H03"));
        auto pair = connectedPair();
        const auto sent = sendBytes(pair.client.get(), "R", 1);
        require(sent.result == 1, "readiness seed");
        const auto before = readiness(pair.server.get(), true, false, watchdogMilliseconds);
        require(before.call.result > 0 && before.read, "readiness before intervening receive");
        char first = 0;
        const auto consumed = receiveBytes(pair.server.get(), &first, 1);
        require(consumed.result == 1, "intervening receive");
        char second = '?';
        const auto later = receiveBytes(pair.server.get(), &second, 1);
        const auto after = readiness(pair.server.get(), true, false, 0);
        output.call("seed_send", sent);
        recordReady(output, "before", before);
        output.call("consume", consumed);
        output.number("consumed_byte", static_cast<unsigned char>(first));
        output.call("after_consume_receive", later);
        output.number("unchanged_destination", static_cast<unsigned char>(second));
        recordReady(output, "after", after);
        output.emit();
    }

    Call sendDatagram(NativeSocket value, const char *bytes, int length,
                      const sockaddr_in &destination) {
        return capture([&] {
            return sendto(value, bytes, length, 0, reinterpret_cast<const sockaddr *>(&destination),
                          sizeof(destination));
        });
    }

    Call receiveDatagram(NativeSocket value, char *bytes, int length, sockaddr_in &sender,
                         AddressLength &senderLength, int flags = 0) {
        return capture([&] {
            return recvfrom(value, bytes, length, flags, reinterpret_cast<sockaddr *>(&sender),
                            &senderLength);
        });
    }

    void datagramObservation() {
        Observation output(scenario("NET-W06", "NET-H04"));
        auto sender = createSocket(SOCK_DGRAM, IPPROTO_UDP);
        auto receiver = createSocket(SOCK_DGRAM, IPPROTO_UDP);
        require(bindLoopback(sender.get()).result == 0, "UDP sender bind");
        require(bindLoopback(receiver.get()).result == 0, "UDP receiver bind");
        require(nonblocking(receiver.get()).result == 0, "UDP nonblocking receiver");
        const auto destination = localAddress(receiver.get());
        const auto senderPort = ntohs(localAddress(sender.get()).sin_port);
        const auto zeroSent = sendDatagram(sender.get(), "", 0, destination);
        require(zeroSent.result == 0, "zero datagram submission");
        requireRead(receiver.get());
        sockaddr_in source{};
        auto sourceLength = static_cast<AddressLength>(sizeof(source));
        std::array<char, 8> bytes{};
        const auto zeroReceived =
            receiveDatagram(receiver.get(), bytes.data(), 8, source, sourceLength);
        output.call("zero_send", zeroSent);
        output.call("zero_receive", zeroReceived);
        output.number("zero_source_port", ntohs(source.sin_port));
        output.number("zero_source_length", sourceLength);
        output.number("sender_port", senderPort);
        const auto longSent = sendDatagram(sender.get(), "ABCDEFGH", 8, destination);
        require(longSent.result == 8, "long datagram submission");
        requireRead(receiver.get());
        // Do not let a previous sender address masquerade as this call's output.
        source = sockaddr_in{};
        sourceLength = sizeof(source);
        const auto truncated =
            receiveDatagram(receiver.get(), bytes.data(), 3, source, sourceLength);
        output.call("long_send", longSent);
        output.call("truncated_receive", truncated);
        output.text("truncated_prefix_hex", bytesHex(bytes.data(), 3));
        output.number("truncated_source_port", ntohs(source.sin_port));
        output.number("truncated_source_length", sourceLength);
        sourceLength = sizeof(source);
        const auto remainder =
            receiveDatagram(receiver.get(), bytes.data() + 3, 5, source, sourceLength);
        output.call("discarded_tail_receive", remainder);
        const auto nextSent = sendDatagram(sender.get(), "PQ", 2, destination);
        require(nextSent.result == 2, "next datagram submission");
        requireRead(receiver.get());
        sourceLength = sizeof(source);
        const auto peek =
            receiveDatagram(receiver.get(), bytes.data(), 8, source, sourceLength, MSG_PEEK);
        const auto peekHex = bytesHex(bytes.data(), 2);
        sourceLength = sizeof(source);
        const auto final = receiveDatagram(receiver.get(), bytes.data(), 8, source, sourceLength);
        output.call("next_send", nextSent);
        output.call("peek_receive", peek);
        output.text("peek_hex", peekHex);
        output.call("next_receive", final);
        output.text("next_hex", bytesHex(bytes.data(), 2));
        output.emit();
    }

    Socket duplicateSocket(NativeSocket value, Observation &output) {
#if defined(_WIN32)
        WSAPROTOCOL_INFOW information{};
        const auto prepare = capture(
            [&] { return WSADuplicateSocketW(value, GetCurrentProcessId(), &information); });
        output.call("duplicate_prepare", prepare);
        require(prepare.result == 0, "same-process Winsock duplication preparation");
        Socket duplicate(WSASocketW(FROM_PROTOCOL_INFO, FROM_PROTOCOL_INFO, FROM_PROTOCOL_INFO,
                                    &information, 0, WSA_FLAG_OVERLAPPED));
#else
        const auto duplicated = capture([&] { return dup(value); });
        output.call("duplicate", duplicated);
        Socket duplicate(static_cast<NativeSocket>(duplicated.result));
#endif
        output.identity("duplicate_identity", duplicate.get());
        return duplicate;
    }

    void shutdownObservation() {
        Observation output(scenario("NET-W07", "NET-H05"));
        auto pair = connectedPair();
        output.identity("original_identity", pair.client.get());
        auto duplicate = duplicateSocket(pair.client.get(), output);
        const auto closedOriginal = pair.client.finish();
        output.call("close_original", closedOriginal);
        require(closedOriginal.result == 0, "close original socket reference");
        const auto sent = sendBytes(duplicate.get(), "D", 1);
        require(sent.result == 1, "retained duplicate still sends");
        requireRead(pair.server.get());
        char byte = 0;
        const auto received = receiveBytes(pair.server.get(), &byte, 1);
        output.call("duplicate_send", sent);
        output.call("peer_receive", received);
        output.number("peer_byte", static_cast<unsigned char>(byte));
        const auto shut = capture([&] { return shutdown(duplicate.get(), shutdownWrite); });
        output.call("shutdown_write", shut);
        require(shut.result == 0, "duplicate write shutdown");
        requireRead(pair.server.get());
        output.call("peer_eof", receiveBytes(pair.server.get(), &byte, 1));
        const auto reverseSent = sendBytes(pair.server.get(), "B", 1);
        require(reverseSent.result == 1, "reverse direction survives half-close");
        requireRead(duplicate.get());
        const auto reverseReceived = receiveBytes(duplicate.get(), &byte, 1);
        output.call("reverse_send", reverseSent);
        output.call("reverse_receive", reverseReceived);
        output.number("reverse_byte", static_cast<unsigned char>(byte));
        output.call("close_duplicate", duplicate.finish());
        output.emit();
    }

#if !defined(_WIN32)
    void descriptorReuseObservation() {
        Observation output("NET-H06");
        auto pair = connectedPair();
        const auto original = pair.client.get();
        auto retained = duplicateSocket(original, output);
        output.identity("original_identity", original);
        output.call("close_original", pair.client.finish());
        auto temporary = createSocket();
        NativeSocket replacementValue = temporary.get();

        if (replacementValue != original) {
            const auto installed = capture([&] { return dup2(temporary.get(), original); });
            require(installed.result == original, "controlled descriptor number reuse");
            replacementValue = original;
        } else {
            replacementValue = temporary.release();
        }

        Socket replacement(replacementValue);
        output.identity("replacement_identity", replacement.get());
        sockaddr_in notPeer{};
        auto length = static_cast<AddressLength>(sizeof(notPeer));
        output.call("replacement_getpeername", capture([&] {
                        return getpeername(replacement.get(),
                                           reinterpret_cast<sockaddr *>(&notPeer), &length);
                    }));
        const auto sent = sendBytes(retained.get(), "I", 1);
        require(sent.result == 1, "retained original endpoint transfer");
        requireRead(pair.server.get());
        char byte = 0;
        output.call("retained_send", sent);
        output.call("peer_receive", receiveBytes(pair.server.get(), &byte, 1));
        output.number("peer_byte", static_cast<unsigned char>(byte));
        output.emit();
    }
#endif

    void creationProbe(Observation &output, std::string_view name, int type, int protocol) {
        clearNativeError();
        const auto value = socket(AF_INET, type, protocol);
        const auto error = nativeError();
        output.boolean(std::string(name) + "_valid", value != invalidSocket);
        output.number(std::string(name) + "_error", error);
        require(value != invalidSocket, "admitted socket family/type/protocol combination");
        Socket owned(value);
        output.call(std::string(name) + "_close", owned.finish());
    }

    void timeoutProbe(Observation &output, NativeSocket value) {
#if defined(_WIN32)
        const DWORD requested = 200;
        DWORD observed = 0;
#else
        timeval requested{};
        requested.tv_usec = 200000;
        timeval observed{};
#endif
        output.call("set_receive_timeout",
                    setOption(value, SOL_SOCKET, SO_RCVTIMEO, &requested, sizeof(requested)));
        auto length = static_cast<AddressLength>(sizeof(observed));
        output.call("get_receive_timeout",
                    getOption(value, SOL_SOCKET, SO_RCVTIMEO, &observed, length));
        output.number("receive_timeout_length", length);
#if defined(_WIN32)
        output.number("receive_timeout_milliseconds", observed);
#else
        output.number("receive_timeout_seconds", observed.tv_sec);
        output.number("receive_timeout_microseconds", observed.tv_usec);
#endif
    }

    void optionObservation() {
        Observation output(scenario("NET-W08", "NET-H07"));
        creationProbe(output, "stream_implicit", SOCK_STREAM, 0);
        creationProbe(output, "stream_tcp", SOCK_STREAM, IPPROTO_TCP);
        creationProbe(output, "datagram_implicit", SOCK_DGRAM, 0);
        creationProbe(output, "datagram_udp", SOCK_DGRAM, IPPROTO_UDP);
        auto stream = createSocket();
        output.number("stream_type", integerOption(stream.get(), SOL_SOCKET, SO_TYPE));
        output.number("nodelay_default", integerOption(stream.get(), IPPROTO_TCP, TCP_NODELAY,
                                                       &output, "nodelay_default"));
        const int enabled = 1;
        output.call("set_nodelay",
                    setOption(stream.get(), IPPROTO_TCP, TCP_NODELAY, &enabled, sizeof(enabled)));
        output.number("nodelay_enabled", integerOption(stream.get(), IPPROTO_TCP, TCP_NODELAY,
                                                       &output, "nodelay_enabled"));
        output.number("reuse_default", integerOption(stream.get(), SOL_SOCKET, SO_REUSEADDR));
        output.number("keepalive_default", integerOption(stream.get(), SOL_SOCKET, SO_KEEPALIVE,
                                                         &output, "keepalive_default"));
        const int requestedBuffer = 8192;
        output.call("set_send_buffer", setOption(stream.get(), SOL_SOCKET, SO_SNDBUF,
                                                 &requestedBuffer, sizeof(requestedBuffer)));
        output.number("send_buffer_observed", integerOption(stream.get(), SOL_SOCKET, SO_SNDBUF));
        linger lingerValue{};
        auto lingerLength = static_cast<AddressLength>(sizeof(lingerValue));
        output.call("get_linger",
                    getOption(stream.get(), SOL_SOCKET, SO_LINGER, &lingerValue, lingerLength));
        output.number("linger_enabled", lingerValue.l_onoff);
        output.number("linger_value_raw", lingerValue.l_linger);
        output.number("linger_length", lingerLength);
        timeoutProbe(output, stream.get());
        output.call("bind_first", bindLoopback(stream.get()));
        auto other = createSocket();
        output.call("bind_conflict",
                    bindLoopback(other.get(), ntohs(localAddress(stream.get()).sin_port)));
        clearNativeError();
        const auto mismatch = socket(AF_INET, SOCK_STREAM, IPPROTO_UDP);
        const auto mismatchError = nativeError();
        output.boolean("mismatched_protocol_invalid", mismatch == invalidSocket);
        output.number("mismatched_protocol_error", mismatchError);

        if (mismatch != invalidSocket) {
            Socket unexpected(mismatch);
        }

        auto datagram = createSocket(SOCK_DGRAM, IPPROTO_UDP);
        output.number("datagram_type", integerOption(datagram.get(), SOL_SOCKET, SO_TYPE));
        output.number("broadcast_default", integerOption(datagram.get(), SOL_SOCKET, SO_BROADCAST));
        auto sharedFirst = createSocket();
        auto sharedSecond = createSocket();
        output.call("set_shared_first", setOption(sharedFirst.get(), SOL_SOCKET, SO_REUSEADDR,
                                                  &enabled, sizeof(enabled)));
        output.call("set_shared_second", setOption(sharedSecond.get(), SOL_SOCKET, SO_REUSEADDR,
                                                   &enabled, sizeof(enabled)));
        require(bindLoopback(sharedFirst.get()).result == 0, "first reuse-address bind");
        output.call("shared_bind", bindLoopback(sharedSecond.get(),
                                                ntohs(localAddress(sharedFirst.get()).sin_port)));
#if defined(_WIN32)
        Socket flagsZeroStream(WSASocketW(AF_INET, SOCK_STREAM, IPPROTO_TCP, nullptr, 0, 0));
        Socket flagsZeroDatagram(WSASocketW(AF_INET, SOCK_DGRAM, IPPROTO_UDP, nullptr, 0, 0));
        output.identity("wsa_flags_zero_stream", flagsZeroStream.get());
        output.identity("wsa_flags_zero_datagram", flagsZeroDatagram.get());
        output.call("wsa_flags_zero_stream_close", flagsZeroStream.finish());
        output.call("wsa_flags_zero_datagram_close", flagsZeroDatagram.finish());
        auto exclusive = createSocket();
        output.call("set_exclusive", setOption(exclusive.get(), SOL_SOCKET, SO_EXCLUSIVEADDRUSE,
                                               &enabled, sizeof(enabled)));
        require(bindLoopback(exclusive.get()).result == 0, "exclusive bind");
        auto reuse = createSocket();
        output.call("set_reuse",
                    setOption(reuse.get(), SOL_SOCKET, SO_REUSEADDR, &enabled, sizeof(enabled)));
        output.call("exclusive_conflict",
                    bindLoopback(reuse.get(), ntohs(localAddress(exclusive.get()).sin_port)));
#endif
        output.emit();
    }

    void backpressureObservation() {
        Observation output(scenario("NET-W08b", "NET-H08"));
        auto pair = connectedPair();
        const int buffer = 4096;
        require(
            setOption(pair.client.get(), SOL_SOCKET, SO_SNDBUF, &buffer, sizeof(buffer)).result ==
                0,
            "bounded sender buffer");
        require(
            setOption(pair.server.get(), SOL_SOCKET, SO_RCVBUF, &buffer, sizeof(buffer)).result ==
                0,
            "bounded receiver buffer");
        std::array<char, 65536> payload{};
        payload.fill('P');
        std::vector<long long> counts;
        std::vector<long long> errors;
        long long sent = 0;
        bool blocked = false;
        bool partial = false;
        const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(5);

        for (int attempt = 0; attempt < 256; ++attempt) {
            require(std::chrono::steady_clock::now() < deadline, "bounded backpressure submission");
            const auto result =
                sendBytes(pair.client.get(), payload.data(), static_cast<int>(payload.size()));
            counts.push_back(result.result);
            errors.push_back(result.error);

            if (result.result < 0) {
                require(result.error == wouldBlockError, "backpressure error classification");
                blocked = true;
                break;
            }

            require(result.result > 0, "positive nonzero-length stream send progress");
            sent += result.result;
            partial = partial || result.result < static_cast<long long>(payload.size());
        }

        require(blocked, "bounded backpressure reached");
        std::array<char, 65536> destination{};
        std::vector<long long> receivedCounts;
        long long received = 0;
        bool exactPayload = true;

        while (received < sent) {
            require(receivedCounts.size() < 65536, "bounded drain inventory");
            requireRead(pair.server.get());
            const auto count =
                static_cast<int>(std::min<long long>(destination.size(), sent - received));
            const auto result = receiveBytes(pair.server.get(), destination.data(), count);
            require(result.result > 0 && result.result <= count, "drain committed send progress");
            receivedCounts.push_back(result.result);
            received += result.result;
            exactPayload = exactPayload &&
                           std::all_of(destination.begin(), destination.begin() + result.result,
                                       [](char value) { return value == 'P'; });
        }

        output.number("send_request_bytes", payload.size());
        output.number("send_buffer", integerOption(pair.client.get(), SOL_SOCKET, SO_SNDBUF));
        output.number("receive_buffer", integerOption(pair.server.get(), SOL_SOCKET, SO_RCVBUF));
        output.numbers("send_returns", counts);
        output.numbers("send_errors", errors);
        output.number("send_total", sent);
        output.boolean("partial_observed", partial);
        output.numbers("receive_counts", receivedCounts);
        output.number("receive_total", received);
        output.boolean("payload_matches", exactPayload);
        output.emit();
    }

#if defined(_WIN32)
    void pendingRequire(bool condition, const char *reason) {
        if (!condition) {
            std::cerr << "retained-operation failure: " << reason << " (error=" << nativeError()
                      << ")\n"
                      << std::flush;
            // Do not unwind storage while the kernel could still access OVERLAPPED/buffers.
            ExitProcess(2);
        }
    }

    void retainedObservation() {
        Observation output("NET-W09");
        auto pair = connectedPair();
        WSAOVERLAPPED operation{};
        operation.hEvent = WSACreateEvent();
        require(operation.hEvent != WSA_INVALID_EVENT, "overlapped event acquisition");
        char byte = '?';
        WSABUF buffer{1, &byte};
        DWORD flags = 0;
        clearNativeError();
        const auto submitted =
            WSARecv(pair.server.get(), &buffer, 1, nullptr, &flags, &operation, nullptr);
        const auto submitError = nativeError();
        pendingRequire(submitted == SOCKET_ERROR && submitError == WSA_IO_PENDING,
                       "controlled empty receive must remain pending");
        const auto before = WaitForSingleObject(operation.hEvent, 0);
        pendingRequire(before == WAIT_TIMEOUT, "pending event must remain unsignaled");
        SetLastError(0);
        const auto cancelled = CancelIoEx(reinterpret_cast<HANDLE>(pair.server.get()), &operation);
        const auto cancelError = GetLastError();
        pendingRequire(cancelled != 0, "targeted cancellation request");
        const auto wait = WaitForSingleObject(operation.hEvent, watchdogMilliseconds);
        pendingRequire(wait == WAIT_OBJECT_0, "terminal completion before storage retirement");
        constexpr DWORD transferredSentinel = 0xa1b2c3d4;
        constexpr DWORD flagsSentinel = 0x55667788;
        DWORD transferred = transferredSentinel;
        DWORD terminalFlags = flagsSentinel;
        clearNativeError();
        const auto terminal = WSAGetOverlappedResult(pair.server.get(), &operation, &transferred,
                                                     FALSE, &terminalFlags);
        const auto terminalError = nativeError();
        pendingRequire(terminal == FALSE && terminalError == WSA_OPERATION_ABORTED,
                       "cancelled empty receive terminal result");
        output.number("submit_return", submitted);
        output.number("submit_error", submitError);
        output.number("event_before", before);
        output.boolean("cancel_return", cancelled != 0);
        output.number("cancel_error", cancelError);
        output.number("terminal_wait", wait);
        output.boolean("terminal_return", terminal != 0);
        output.number("terminal_error", terminalError);
        // Failed result queries do not establish valid transfer/flag outputs.
        // Retain their raw storage observations without inventing a zero count.
        output.number("terminal_bytes_initial", transferredSentinel);
        output.number("terminal_bytes_output", transferred);
        output.boolean("terminal_bytes_valid", terminal != FALSE);
        output.boolean("terminal_bytes_unchanged", transferred == transferredSentinel);
        output.number("terminal_flags_initial", flagsSentinel);
        output.number("terminal_flags_output", terminalFlags);
        output.boolean("terminal_flags_valid", terminal != FALSE);
        output.boolean("terminal_flags_unchanged", terminalFlags == flagsSentinel);
        output.number("buffer_after_cancel", static_cast<unsigned char>(byte));
        require(WSACloseEvent(operation.hEvent) != FALSE, "terminal event release");
        const auto sent = sendBytes(pair.client.get(), "C", 1);
        require(sent.result == 1, "socket survives operation cancellation");
        requireRead(pair.server.get());
        output.call("post_cancel_send", sent);
        output.call("post_cancel_receive", receiveBytes(pair.server.get(), &byte, 1));
        output.number("post_cancel_byte", static_cast<unsigned char>(byte));
        output.emit();
    }
#endif
} // namespace

int main(int argc, char **) {
    if (argc != 1) {
        std::cerr << "native NET.1 fixture takes no arguments\n";
        return 2;
    }

    try {
        {
            abiObservation();
#if defined(_WIN32)
            initializationObservation();
            Startup startup;
#endif
            endpointObservation();
            transferObservation();
            connectObservation();
#if defined(__APPLE__)
            retainedPortRefusalObservation();
#endif
            readinessObservation();
            datagramObservation();
            shutdownObservation();
#if !defined(_WIN32)
            descriptorReuseObservation();
#endif
            optionObservation();
            backpressureObservation();
#if defined(_WIN32)
            retainedObservation();
#endif
        }

        return CleanupFailed ? 2 : 0;
    } catch (const std::exception &error) {
        std::cerr << "NET.1 native characterization failed: " << error.what() << '\n';
        return 2;
    }
}
