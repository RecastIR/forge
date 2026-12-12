# Candidate decision

**Approved workload — qrencode 4.1.1.** The review stopped at three C programs.
Only qrencode advanced to cross-compilation. Footprints for the alternatives below
are source observations, with no claims about their linked Windows images.

| Candidate and inspected source | Work and dependencies | Qualification value and limits |
|---|---|---|
| [qrencode 4.1.1](https://github.com/fukuchi/libqrencode/blob/715e29fd4cd71b6e452ae0f4e36d917b43122ce8/qrenc.c) | LGPL-2.1-or-later. Real utility, 1,453 lines in the CLI, nine library C units, 7,310 lines across compiled C sources and upstream headers. MinGW getopt, input segmentation, bit packing, Reed–Solomon coding, mask selection and stream writes. | Multiple success and failure paths. ASCII preserves the computation while excluding libpng, files and terminal interpretation. More recovery work than the examples, including compiler-generated tables, MinGW formatted I/O and optimized vector operations. |
| [TinyExpr example2](https://github.com/codeplea/tinyexpr/blob/ba2e32bbcc2d1e644a7e132d24c2f542821cabe0/example2.c) | zlib license. A small demonstration front end plus expression compiler/evaluator, recursive allocation, math calls and floating conversion. | One expression argument, hardcoded variable values. Parse errors and usage go to stdout with status zero. Limited option and error-status coverage, plus floating-point comparison and locale questions. |
| [libcrc tstcrc](https://github.com/lammertb/libcrc/blob/7719e2112a9a960b1bba130d02bebdf58e8701f1/examples/tstcrc.c) | MIT. Sample front end with multiple CRC engines and tables. | Substantive input comes from files or interactive reads. The `-a` and `-x` switches ignore following operands. An argument-only driver would replace the interface being tested. |

The qrencode tag dates to 2020-09-28. Upstream's [release notes](../../../../tests/differential/workloads/qrencode/upstream/NEWS)
and the tagged Windows fix provide provenance. The default revision observed during selection
was still the release commit. Recent active maintenance is uncertain. The stable interface,
small frozen input set and meaningful diagnostic paths justified this tradeoff.

## What the selected profile actually requires

The [recipe and distribution record](../../../../tests/differential/workloads/qrencode/README.md)
preserve original source, build inputs and licenses. Both maps include all nine library objects,
the application object and `libmingwex.a(lib64_libmingwex_a-getopt.o)`. No PNG, zlib,
Iconv or pthread library is required. Both final import directories contain only KERNEL32
and MSVCRT. No link-time thread creation, dynamic provider lookup or network service
appeared. The Win32 compiler thread model, TLS metadata and CRT locks remain relevant
in a single execution chain. No thread trace was captured.

The four successful encodes take their payload from argv, never a path or stdin.
`-t ASCII` alone would wait for input, so the missing-argument case uses no switches.
No pixels, terminal capability queries, timing or randomized data participate in comparison.
PNG-disabled help still mentions PNG. Preserve this original text. Empty-input `perror`
wording and line endings are observations tied to the particular CRT and backend.
