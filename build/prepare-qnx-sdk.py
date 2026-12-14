#!/usr/bin/env python3
"""Create a build-local C++ header overlay from the BB10 SDK."""

import argparse
from pathlib import Path


def write_header(path, contents):
    # Every Chromium translation unit that includes this header depends on
    # its mtime. Preserve unchanged files on incremental SDK refreshes.
    if not path.exists() or path.read_text() != contents:
        path.write_text(contents)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sdk", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    declaration = "extern int __cxa_atexit(void (*__func)(void *), void *, void *);"
    source = (args.sdk / "usr/include/stdlib.h").read_text()
    if source.count(declaration) != 1:
        parser.error("the SDK stdlib.h does not match the expected BB10 declaration")

    replacement = (
        "#ifdef __cplusplus\n"
        + declaration[:-1] + " noexcept;\n"
        + "#else\n" + declaration + "\n#endif"
    )
    args.output.mkdir(parents=True, exist_ok=True)
    write_header(args.output / "stdlib.h", source.replace(declaration, replacement))

    source = (args.sdk / "usr/include/string.h").read_text()
    namespace_start = (
        "// posix defines these with non-const return. BB's const_casting further below.\n"
        "// we use these globals because libstdc++ funcs collide with BB's C++ ones\n"
        '#if defined(__cplusplus)\nnamespace QNX {\nextern "C" {\n#endif\n'
    )
    wrappers_start = "#if defined (__cplusplus)\n}}\ninline void *memchr("
    wrappers_end = "\n#endif\n\nextern int   memcmp("
    if any(source.count(marker) != 1 for marker in (namespace_start, wrappers_start, wrappers_end)):
        parser.error("the SDK string.h does not match the expected BB10 C++ wrappers")
    # Clang gives each inline wrapper the same C symbol as the function it
    # calls. Use the existing libc declarations directly.
    start = source.index(wrappers_start)
    end = source.index(wrappers_end, start) + len("\n#endif")
    source = (source[:start] + source[end:]).replace(namespace_start, "")
    write_header(args.output / "string.h", source)

    source = (args.sdk / "usr/include/math.h").read_text()
    declaration = "double log1p(double);\ndouble logb(double);"
    if source.count(declaration) != 1:
        parser.error("the SDK math.h does not match the expected BB10 declarations")
    pack_start = "#ifdef __QNX__\n#include <_pack64.h>\n#endif"
    header_end = "#endif /* _MATH */"
    if source.count(pack_start) != 1 or source.count(header_end) != 1:
        parser.error("the SDK math.h does not match the expected BB10 packing directives")
    # The SDK's libm returns INT_MIN for ilogb(0). Its header uses an undefined
    # representation macro for that constant.
    ilogb_zero = "(-0x7fffffff - _C2)"
    if source.count(ilogb_zero) != 1:
        parser.error("the SDK math.h does not match the expected BB10 FP_ILOGB0")
    source = source.replace(ilogb_zero, "(-0x7fffffff - 1)")
    # Keep the SDK declarations packed, then restore the caller's alignment.
    # The BB10 header selects eight-byte packing and omits the matching reset.
    source = source.replace(pack_start, "#ifdef __QNX__\n#pragma pack(push, 8)\n#endif")
    source = source.replace(header_end, "#ifdef __QNX__\n#pragma pack(pop)\n#endif\n\n" + header_end)
    source = source.replace(declaration, "double log1p(double);\ndouble log2(double);\ndouble logb(double);")
    write_header(args.output / "math.h", source)

    source = (args.sdk / "usr/include/sys/types.h").read_text()
    for name in ("minor", "major"):
        start = f"#define {name}(device)"
        lines = [line for line in source.splitlines() if line.startswith(start)]
        if len(lines) != 1:
            parser.error(f"the SDK sys/types.h does not match the expected BB10 {name} macro")
        macro = lines[0]
        expression = macro[len(start):].strip()
        replacement = (
            "#ifdef __cplusplus\n"
            f"static inline constexpr int {name}(_CSTD dev_t device) {{ return {expression}; }}\n"
            f"#else\n{macro}\n#endif"
        )
        source = source.replace(macro, replacement)
    (args.output / "sys").mkdir(exist_ok=True)
    write_header(args.output / "sys/types.h", source)
    write_header(args.output / "sys/resource.h",
        "#pragma once\n#include <sys/time.h>\n#include_next <sys/resource.h>\n"
    )
    write_header(args.output / "elf.h",
        """#pragma once
#include <sys/elf.h>
#include <sys/elf_dyn.h>
#include <sys/elf_notes.h>

/* ELF notes use three 32-bit words in both object formats. */
typedef Elf32_Nhdr Elf64_Nhdr;
#define ELF_NOTE_GNU "GNU"
#define STT_COMMON 5
#define STT_TLS 6

/* The SDK versions reference a name other than their macro argument. */
#undef ELF32_ST_VISIBILITY
#undef ELF64_ST_VISIBILITY
#define ELF32_ST_VISIBILITY(other) ((other) & 0x3)
#define ELF64_ST_VISIBILITY(other) ((other) & 0x3)
"""
    )
    write_header(args.output / "endian.h",
        """#pragma once
#include <stdint.h>

#if __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
#define htobe16(value) __builtin_bswap16(value)
#define htobe32(value) __builtin_bswap32(value)
#define htobe64(value) __builtin_bswap64(value)
#define htole16(value) ((uint16_t)(value))
#define htole32(value) ((uint32_t)(value))
#define htole64(value) ((uint64_t)(value))
#else
#define htobe16(value) ((uint16_t)(value))
#define htobe32(value) ((uint32_t)(value))
#define htobe64(value) ((uint64_t)(value))
#define htole16(value) __builtin_bswap16(value)
#define htole32(value) __builtin_bswap32(value)
#define htole64(value) __builtin_bswap64(value)
#endif

#define be16toh(value) htobe16(value)
#define be32toh(value) htobe32(value)
#define be64toh(value) htobe64(value)
#define le16toh(value) htole16(value)
#define le32toh(value) htole32(value)
#define le64toh(value) htole64(value)
"""
    )


if __name__ == "__main__":
    main()
