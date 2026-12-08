# NET.1 upstream source inventory

All sources below were inspected on **2026-12-08**. Public documentation,
comparative implementation code and native observations are separate evidence
classes. Documentation identity is the immutable source revision plus file,
where available; the displayed page update date is not an execution date.
No upstream implementation is copied into Forge or the experimental specimens.

## Windows API contracts

Pinned Microsoft documentation repository:
[MicrosoftDocs/sdk-api `656e9656bfaef34dd29cd7ee9e1146aec17e924c`](https://github.com/MicrosoftDocs/sdk-api/tree/656e9656bfaef34dd29cd7ee9e1146aec17e924c).
The following files were fetched at that exact revision. The Git blob identities
allow subsequent inspection without relying on a mutable Learn rendering.

| ID | API source | Git blob | Architectural question |
| --- | --- | --- | --- |
| W01 | [WSAStartup](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsastartup.md) | `1841c161289cc1ecb296930d25c4b80bcb931a06` | Version negotiation, successful-startup counting and direct error returns. |
| W02 | [WSACleanup](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsacleanup.md) | `4a884f27d90e1ef679337d9eccb6d605a51184d7` | Final cleanup scope, socket reset, pending-operation cancellation and suppressed notification. |
| W03 | [WSAGetLastError](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsagetlasterror.md) | `f9ef18062f4e2791565e748fca06a9a5c20b5957` | Thread error versus per-socket SO_ERROR; clearing and read timing. |
| W04 | [WSASetLastError](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsasetlasterror.md) | `e7daefe84ba39b7e7cd62b50b48931c958ea58e8` | Explicit thread error update; no startup prerequisite. |
| W05 | [socket](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-socket.md) | `dd168754981657b88adf339f1f2a7bd95d0c943f` | Family/type/protocol admission and default overlapped attribute. |
| W06 | [WSASocketW](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsasocketw.md) | `eec07212b06dcc6e0a2a3c298b333f27a7c12b5e` | Provider selection, group/flags and timeout interaction. |
| W07 | [bind](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-bind.md) | `3dad247d9fbc60ffce3d1ec6d99be5632b91e7a7` | Local endpoint acquisition, implicit ports and address conflicts. |
| W08 | [listen](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-listen.md) | `30f3f592c4bbe95beb1fe273ee629ac17c9b24ba` | Listening role and backlog bounds. |
| W09 | [accept](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-accept.md) | `13dc3c7dfc15b31b389cf6308eb630612e2af90e` | Independent accepted connection, output address and inherited properties. |
| W10 | [connect](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-connect.md) | `cd8cb85ab6be2e2524b50a474103a72c2b3d51ed` | Pending TCP completion, retry, connected UDP and peer changes. |
| W11 | [send](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-send.md) | `b79ff3e9d1cca8c21fd913f3ad1a1ebb0d222d73` | Progress versus remote delivery, short sends and zero-length sends. |
| W12 | [recv](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-recv.md) | `7713b80f69135202db7d226cad31f5de91124057` | Stream EOF, datagrams, truncation and zero-length stream-input restriction. |
| W13 | [sendto](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-sendto.md) | `2791758e9aade5b7c371cfd3e6131587f181c8d7` | Datagram atomicity, implicit binding and connected-datagram destination override. |
| W14 | [recvfrom](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-recvfrom.md) | `a0663c2899b025342f456a0ab39911e599d09578` | Sender output, empty datagrams and destructive truncation. |
| W15 | [shutdown](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-shutdown.md) | `a472d4f4da7a2f8daf2fff9bcf680f85808b80fa` | Read/write direction shutdown without resource closure. |
| W16 | [closesocket](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-closesocket.md) | `722b21181390a9b04f970dd1348b33fa7492fb16` | Binding reuse, pending-operation notifications and nonconsuming linger failure. |
| W17 | [select](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-select.md) | `0c03eb3959885dffcae3b635b54ead8d0ee3debc` | Counted sets, provider constraint, ignored nfds, unchanged timeval and connect readiness. |
| W18 | [WSAPoll](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsapoll.md) | `96822680a010b3328928612f04ba5bda20cd020e` | Separate poll mask, cardinality and invalid-entry semantics. |
| W19 | [WSAEventSelect](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsaeventselect.md) | `2221ee41458eee8df0a18dfb5c1842dfa482ddd4` | Forced nonblocking mode, rearming, inheritance and event-record ownership. |
| W20 | [WSAEnumNetworkEvents](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsaenumnetworkevents.md) | `48c347f06d9d1d8ccb2a7ba1de9797c2f3f4e6d1` | Atomic record-copy/reset and per-event errors. |
| W21 | [WSAAsyncSelect](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsaasyncselect.md) | `bfd18f59ad58e85d78cc0d35b25930303c9e5a5e` | Message registration, stale queued messages and rearming. |
| W22 | [WSADuplicateSocketW](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsaduplicatesocketw.md) | `ac1dced36d746b50942eb42a08b8e5bdfff84a6c` | Provider-mediated duplication, shared state and notification registration. |
| W23 | [WSASend](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsasend.md) | `0f7cc96bdff22d555a298fb8ed821ec15e848298` | Pending/immediate writes, source ownership and completion routines. |
| W24 | [WSARecv](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsarecv.md) | `1ee95e1230637cfe31065c054a611db250d9c22d` | Pending/immediate reads, scatter descriptors, buffer lifetime and completion routines. |
| W25 | [ioctlsocket](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-ioctlsocket.md) | `7fc76c63d661bebbb0150f27789793a65bffb767` | Nonblocking control is an API command and guest 32-bit value, not a native fcntl flag. |
| W26 | [getsockopt](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-getsockopt.md) | `c8d475f4449f69e3e63271bdaf57d455824468a4` | Value-result length, option payload and read-and-clear SO_ERROR. |
| W27 | [setsockopt](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-setsockopt.md) | `ddbabaa4aedf913a469c38e6846e1f35df19b3b4` | Option mutation, supported levels and timeout units. |
| W28 | [getaddrinfo](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/ws2tcpip/nf-ws2tcpip-getaddrinfo.md) | `57dbaf00f60cc4bb865e04e35c3f31103cdb6cf0` | Resolver errors, hints and allocated linked results. |
| W29 | [GetAddrInfoW](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/ws2tcpip/nf-ws2tcpip-getaddrinfow.md) | `a508ce51bdc1ed1b97ae0a649f583215edb8636c` | UTF-16 names, namespace-provider behavior and result representation. |
| W30 | [freeaddrinfo](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/ws2tcpip/nf-ws2tcpip-freeaddrinfo.md) | `b9ffc792c8bf6adc7f0d9b6b7d61587a118ef7b6` | Matching allocation family and deep result lifetime. |
| W31 | [CancelIoEx](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/ioapiset/nf-ioapiset-cancelioex.md) | `b3d29f9617b55d210c5b229aa5266e261ab32742` | Cancellation request does not wait for terminal completion. |
| W40 | [getsockname](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-getsockname.md) | `3f449fef71ccda69e2dbb98d96256ba8f0eb07bc` | Bound endpoint publication and value-result length. |
| W41 | [getpeername](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-getpeername.md) | `52331d6ef0d44db661740bb091260c1db63903d2` | Connected peer identity and WSAENOTCONN. |
| W42 | [gethostbyname](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-gethostbyname.md) | `4e6f3680a270af59dda295549aaefad2aa797558` | Thread-local overwritten resolver storage distinct from freeaddrinfo ownership. |
| W43 | [gethostname](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-gethostname.md) | `8f1f2529da512dd2c412ed9c3ae318756a475603` | Hostname output sizing and namespace-provider identity. |

These contracts do not certify all providers or all Windows releases. NET.1's
native Windows receipts identify the actual OS, SDK, compiler and bounded
scenario. In particular, generic provider restrictions must not be silently
replaced by behavior observed only in Microsoft's TCP/UDP provider.

## Supplemental official documentation

These mutable pages were read on 2026-12-08; their explicit URL and title identify
the documentation, not an immutable implementation revision.

| ID | Documentation | Use and limitation |
| --- | --- | --- |
| W32 | [Using SO_REUSEADDR and SO_EXCLUSIVEADDRUSE](https://learn.microsoft.com/en-us/windows/win32/winsock/using-so-reuseaddr-and-so-exclusiveaddruse) | Windows-version, wildcard/specific-address and actor-dependent binding behavior. Not a Darwin equivalence claim. |
| W33 | [Overlapped I/O and Event Objects](https://learn.microsoft.com/en-us/windows/win32/winsock/overlapped-i-o-and-event-objects-2), page date 2021-01-08 | Buffer-order versus completion-order distinction; cancellation followed by continued use has a documented warning. |
| W34 | [SOL_SOCKET Socket Options](https://learn.microsoft.com/en-us/windows/win32/winsock/sol-socket-socket-options) | Option access/type inventory, protocol restrictions and provider-dependent defaults. |
| W35 | [WSAOVERLAPPED](https://learn.microsoft.com/en-us/windows/win32/api/winsock2/ns-winsock2-wsaoverlapped), page date 2021-04-02 | Metadata role. Its summary declaration uses DWORD for Internal fields while member descriptions say ULONG_PTR; use actual pinned SDK/header declarations and ABI probes for layout. |
| W36 | [TIMEVAL](https://learn.microsoft.com/en-us/windows/win32/api/winsock/ns-winsock-timeval), page date 2024-02-22 | Seconds/microseconds; Windows long width must be interpreted through the guest ABI. |
| W37 | [LINGER](https://learn.microsoft.com/en-us/windows/win32/api/winsock/ns-winsock-linger) | Two unsigned-short fields; seconds. Close behavior comes from W16, not from extrapolating a field description. |
| W38 | [InetPtonW](https://learn.microsoft.com/en-us/windows/win32/api/ws2tcpip/nf-ws2tcpip-inetptonw) | Numeric parsing and network-byte-order output; no DNS or resolver allocation. |
| W39 | [Error codes: errno, h_errno and WSAGetLastError](https://learn.microsoft.com/en-us/windows/win32/winsock/error-codes-errno-h-errno-and-wsagetlasterror-2) | Separate Winsock and CRT error interfaces; does not prove independent WSA/Win32 physical storage. |

## Header and ABI comparison

MinGW-w64 v12.0.0, commit
[`819a6ec2ea87c19814b287e21d65e0dc7f05abba`](https://github.com/mingw-w64/mingw-w64/tree/819a6ec2ea87c19814b287e21d65e0dc7f05abba).
These independently maintained declarations corroborate the ABI interpretation;
the native qualification's Microsoft SDK measurements remain the Windows
reference. No MinGW runtime implementation is selected for reuse.

| ID | File | Git blob | Use |
| --- | --- | --- | --- |
| A01 | [mingw-w64-headers/include/winsock2.h](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-headers/include/winsock2.h) | `930616e4e6dee54e06f8fd48308dc80e8c4ac53b` | WSABUF, fixed-width command/option constants and WSAOVERLAPPED alias. |
| A02 | [mingw-w64-headers/include/psdk_inc/_socket_types.h](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-headers/include/psdk_inc/_socket_types.h) | `d2bbca55dcaf683ee03b229628aa5ce972e65b2b` | UINT_PTR SOCKET and width-dependent INVALID_SOCKET. |
| A03 | [mingw-w64-headers/include/psdk_inc/_fd_types.h](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-headers/include/psdk_inc/_fd_types.h) | `e3a5da62ce8564f21b6b0f9fc94078cc035a470f` | Counted fd_set, FD_SETSIZE and array alignment. |
| A04 | [mingw-w64-headers/include/psdk_inc/_wsadata.h](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-headers/include/psdk_inc/_wsadata.h) | `1758f569a0390615c3b85d73a598cc5272588b73` | Different x64 and x86 WSADATA member order. |
| A05 | [mingw-w64-headers/crt/_timeval.h](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-headers/crt/_timeval.h) | `0f52840700a62d1b84ead6f699acc2229919ff02` | Two guest long members. |
| A06 | [mingw-w64-headers/include/minwinbase.h](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-headers/include/minwinbase.h) | `138e0d8511edd2fc778d277efd3250e630dbeac3` | ULONG_PTR OVERLAPPED fields and pointer-width-dependent union. |
| A07 | [mingw-w64-headers/include/ws2ipdef.h](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-headers/include/ws2ipdef.h) | `b7a6482072350d0ec8d8e05b75b64ff243abd0b0` | IPv6 address structures and option constants. |
| A08 | [mingw-w64-headers/include/ws2def.h](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-headers/include/ws2def.h) | `949003ddd77eaee7ff2961e8ecab04452b4ecb45` | Socket/address-family declaration boundary. |

The small `_socket_types.h`, `_fd_types.h`, `_wsadata.h`, `_timeval.h`
and `winsock2.h` inspected headers carry public-domain notices. Other headers
must be audited individually before any reuse; the project's default license
does not erase file-specific notices. This task reads declarations and writes
independent conversion requirements.

## Comparative implementation sources

| ID | Exact source | Mechanism observed | Relevance, limits and reuse position |
| --- | --- | --- | --- |
| U01 | Wine 10.0 `b073859675060c9211fcbccfd90e4e87520dc2c2`: [dlls/ws2_32/socket.c](https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/dlls/ws2_32/socket.c), blob `eb84558cbace64db4037ae5fbd3328a054942b95` | Startup count, socket-list cleanup, WSAGetLastError/WSASetLastError delegation to Win32 and AFD/provider request boundaries. | Demonstrates error-domain separation need not imply separate physical slots. Wine is not the native Windows oracle. LGPL-2.1-or-later; architectural reference only. |
| U02 | Same Wine revision: [server/sock.c](https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/server/sock.c), blob `32d622aaebc626e61641623436b47c3df71c6e08` | Socket object, native fd, pending/reported events and distinct asynchronous request records. | Illustrates compatibility state above native readiness. Its server protocol and synchronization are much broader than Forge's first consumer. LGPL-2.1-or-later; do not import the subsystem. |
| U03 | ReactOS `22fb3bb2c1d8196cf501edbb49b3814739f7b016`: [startup.c](https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/dll/win32/ws2_32/src/startup.c), blob `005ca68353e9049494af7b30c229efe2217f14e9`; [sockctrl.c](https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/dll/win32/ws2_32/src/sockctrl.c), blob `15a13a5505395e01ba5240c57d4839a06ddb2973` | Process reference-counted startup under a lock; referenced socket context delegates to provider service functions and releases afterward. | Supports occurrence/provider/socket separation, not a requirement to build a provider catalogue. Files direct licensing to repository COPYING; no extraction recommended without per-file review. Not a Windows reference run. |
| U04 | Wine 10.0 `b073859675060c9211fcbccfd90e4e87520dc2c2`: [dlls/ws2_32/tests/sock.c](https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/dlls/ws2_32/tests/sock.c), blob `4fd5fc00cdda7a0b521e9d29dcaf8a34e70ecf83` | `test_set_getsockopt`'s option-length matrix expects a one-byte returned extent for TCP_NODELAY and SO_KEEPALIVE even with a four/eight-byte offered buffer; its checks preserve bytes outside returned extents. | Explains the concrete four-byte-only observer assumption exposed by the first Windows NET.1 failure. Guides a new bounded raw-length/raw-byte experiment; it is not substituted for native Windows evidence. Microsoft describes the Boolean/DWORD API types, which alone do not establish the returned byte extent. LGPL-2.1-or-later; no test code copied. |
| X01 | XNU `xnu-12377.1.9`, `f6217f891ac0bb64f3d375211650a4c1ff8ca1ea`: [bsd/sys/socket.h](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/sys/socket.h), blob `2dcc0c0bde60a4776c310dd406affdeca2d3b23b` | Length/family sockaddr prefix, SO_NOSIGPIPE, SO_ERROR and SO_LINGER/SO_LINGER_SEC distinction. | Bind concrete public SDK declarations, not Windows numeric constants or private XNU layout. APSL-2.0 plus inherited notices; no kernel source reuse. |
| X02 | Same XNU revision: [bsd/kern/uipc_syscalls.c](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/uipc_syscalls.c), blob `8e7e708bfd6d94cd366b4b46d62e94d853187256` | Native socket retention during calls; accepted socket flag synchronization; EINPROGRESS connection state. `getpeername` first rejects both-direction shutdown flags with EINVAL, then rejects absent connected/confirming state with ENOTCONN. | Explains operation/state-dependent errors rather than a context-free errno map. Does not establish the exact hosted kernel source identity or qualify a Forge wrapper. APSL-2.0 plus inherited notices; reference only. |
| X03 | libdispatch `libdispatch-1542.0.4`, `2361ffb78a76f7ee488cd052eb0bc5c767118bf9`: [dispatch/source.h](https://github.com/apple-oss-distributions/libdispatch/blob/2361ffb78a76f7ee488cd052eb0bc5c767118bf9/dispatch/source.h), blob `9fc116184a8c4a080090defa02e13f65cdc8d6d6` | Cancellation handler runs after system handle references and current event handler settle; closing earlier risks descriptor reuse. | Concrete native registration ownership contract. Darwin supplies a mechanism, never guest notification authority. Apache-2.0 header; call API rather than copy implementation. |
| X04 | Same XNU revision as X01: [bsd/netinet/tcp_usrreq.c](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/netinet/tcp_usrreq.c), blob `43f59f8e739239f7c42b662147430414b2b4f21a` | `tcp_ctloutput` sets TCP_NODELAY from zero/nonzero input and returns `t_flags & TF_NODELAY` without normalizing to one. `tcp_usrclosed` treats unconnected/listening and established states differently. | Explains why a native Boolean's raw enabled value need not be 1; directly informs the Darwin observer correction. Source inspection does not qualify the runner's whole capture or establish its exact kernel build. APSL-2.0 plus inherited notices; no source reuse. |
| X05 | Same XNU revision: [bsd/netinet/tcp_var.h](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/netinet/tcp_var.h), blob `72c1808f2e0c706e6f77370c7c1e6c91989513f9` | Internal `TF_NODELAY` flag is `0x00004`, explaining the raw mask returned by X04. | Internal flag identity explains a captured value; it is not a guest ABI constant, a public native option number or a mandate to hardcode all native Booleans to 4. APSL-2.0 plus inherited notices; reference only. |
| X06 | Same XNU revision: [bsd/netinet/tcp_input.c](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/netinet/tcp_input.c), blob `b283c3b85e769799bdac5c5c02e0f1a8b0ffefcc` | A matched existing TCB in `TCPS_CLOSED` takes the plain-drop path. An absent PCB instead reaches the reset path unless applicable drop policy intervenes. The `blackhole` sysctl branch separately excludes loopback interfaces. | A bound-but-not-listening endpoint is not an absent endpoint and cannot be assumed to produce prompt refusal. Explains the pending raw Darwin observation without claiming timeout proves a terminal result. Exact runner behavior and source-release applicability remain distinct. APSL-2.0 plus inherited notices; no kernel code copied. |
| X07 | Same XNU revision: [bsd/netinet/in_pcb.c](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/netinet/in_pcb.c), blob `5bef6846bddd67560efe57d964f93ea1e0101013` | `in_pcbladdr` rejects non-raw destination port zero with EADDRNOTAVAIL. Exact connection lookup and wildcard lookup differ; wildcard matches require no foreign address. Ordinary no-reuse bind checks include existing local-port owners. | Guided NET-H02b's held established endpoint. Producer `1bb869aef76ee64ef7f4260243d65ec5bba1a964` records bind exclusion, actual refusal and preserved control traffic, but its capture failed the old peer-query error predicate; row characterization does not make the whole profile pass. Port zero remains input rejection, not deferred refusal. APSL-2.0 plus inherited notices; no reuse. |
| X08 | Same XNU revision: [bsd/netinet/tcp_subr.c](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/netinet/tcp_subr.c), blob `f18449a98a977119f4fe808974df3cdaaa329744` | `tcp_drop` stores the error before `tcp_close`; completed close detaches the PCB and calls `soisdisconnected`. Close can defer cleanup while output remains in progress. | Supports a two-phase peer-query predicate only after independent refusal proof: observed EINVAL or source-supported deferred-cleanup ENOTCONN. The latter has not been observed in retained H02b; pending H02 remains distinct. Historical failed-producer predicates are preserved separately. APSL-2.0 plus inherited notices; no reuse. |
| X09 | Same XNU revision: [bsd/kern/uipc_socket2.c](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/uipc_socket2.c), blob `2b7aa05c42532c0538575ec77e26afe0580b0b2b` | `soisdisconnected` clears connection-progress/connected flags and sets both SS_CANTRCVMORE and SS_CANTSENDMORE; writability can also follow terminal direction/error state. | Supplies the state tested by X02's EINVAL branch. Native writability is not evidence of successful connection establishment. APSL-2.0 plus inherited notices; reference only. |
| X10 | Same XNU revision: [bsd/kern/uipc_socket.c](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/uipc_socket.c), blob `d117de42d3ef5489d67ad71b6587887d14f50841` | SO_ERROR getter copies and clears `so_error` without resetting disconnected/direction flags. | Reading the terminal error does not restore the socket to a virgin/unconnected state or explain away later EINVAL. Qualify guest error consumption separately. APSL-2.0 plus inherited notices; no reuse. |
| L01 | Linux v6.12 `adc218676eef25575469234709c2d87185ca223a`: [fs/eventpoll.c](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/fs/eventpoll.c), blob `1ae4542f0bd88b07e323d0dd75be6c0fe9fff54f` | epoll item retains a file-pointer/descriptor pair, with separate interest and ready structures. | Future Linux counterexample to Windows registration semantics. Kernel GPL-2.0 context; no reuse or Linux subsystem proposed. |
| L02 | liburing 2.8 `80272cbeb42bcd0b39a75685a50b0009b77cd380`: [io_uring_prep_recv_multishot.3](https://github.com/axboe/liburing/blob/80272cbeb42bcd0b39a75685a50b0009b77cd380/man/io_uring_prep_recv_multishot.3), blob `71fe277d6aeb7a7b82aafc49bf54d16ba0c6ed6d`; [io_uring_sqe_set_flags.3](https://github.com/axboe/liburing/blob/80272cbeb42bcd0b39a75685a50b0009b77cd380/man/io_uring_sqe_set_flags.3), blob `ab0bb8e7b531beec3144138a156492bdca21ea1e` | Multishot receive has repeated buffer-bearing CQEs until MORE is absent; CQE_SKIP_SUCCESS can suppress a success CQE. | Reusable lifecycle must permit policy-specific notification cardinality. Primary manual research only; no source code reused. |

The Linux FD sharing stress case additionally inspected the same Linux v6.12
revision's [Documentation/filesystems/files.rst](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/Documentation/filesystems/files.rst)
(blob `eb770f891b275f3e8b905f1bb794494a61dde54d`),
[fs/file.c](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/fs/file.c)
(blob `eb093e73697206c99f290fd9bea1e9e5fba52beb`), and
[kernel/fork.c](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/kernel/fork.c)
(blob `22f43721d031d48fd5be2606e86642334be9735f`). `copy_files` distinguishes
CLONE_FILES shared tables from dup_fd copies; duplication retains the referenced
file rather than creating a separate transport. These GPL kernel sources
establish a comparison boundary, not a reusable Forge FD subsystem.

## Apple documentation and mechanism assessment

Official archived pages below were read on 2026-12-08. Their manual revision dates
are old: they guide experiment design, while native ARM64 captures and the
selected current SDK settle applicability. The archive's historical device/AIO
limitations are not promoted to present-day claims.

| ID | Official documentation | Question |
| --- | --- | --- |
| H01 | [accept(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/accept.2.html), 1993-12-11 | New fd, copied properties, nonblocking empty accept and endpoint output. |
| H02 | [connect(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/connect.2.html), 1993-06-04 | Native pending connection and errors. |
| H03 | [recv(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/recv.2.html) | recvmsg MSG_TRUNC, EOF, short reads and timeout/EAGAIN overlap. |
| H04 | [getsockopt(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/getsockopt.2.html) | timeval timeouts, native integer payloads, read-and-clear SO_ERROR and SIGPIPE control. |
| H05 | [select(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/select.2.html), 1994-03-25 | Bitsets and descriptor-number limits, unlike counted Windows sets. |
| H06 | [poll(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/poll.2.html), 2005-02-27 | Per-entry readiness/errors and finite wait representation. |
| H07 | [kqueue(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/kqueue.2.html) | Registration identity, coalescing, EOF/error fields and deletion. Closing does not recall already copied userspace event records. |
| H08 | [getpeername(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/getpeername.2.html), 1993-06-04; also [pinned XNU manual](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/man/man2/getpeername.2), blob `1db123b2a052237d74982b1d2b98a99945c5d4c5` | Documents EINVAL for a shut-down socket and ENOTCONN for an unconnected socket. The distinction supports connection-state-aware translation; it does not identify a particular failed capture's internal schedule. |

The attempted Apple archived Concurrency Programming Guide Dispatch Sources page
was unavailable through retrieval. No claim relies on its inaccessible content;
X03 supplies the inspected cancellation/lifetime contract instead.

## Reuse decision

No upstream code reuse is recommended by NET.1. A later concrete consumer may
consider a small licensed helper only after its dependencies, license notices,
ownership and native/guest contracts are independently reviewed. Existing Forge
MEM, EXEC, CONC, RTP and IO owners remain authoritative. A matching API name,
source-release tag or license family does not establish semantic equivalence,
permission for wholesale extraction, or native qualification.

