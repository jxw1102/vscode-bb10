#!/usr/bin/env python3
"""Align the ARM QNX libc bindings with the BlackBerry 10 64-bit file ABI."""

import argparse
from pathlib import Path
import shutil


def add_link_names(path, names):
    text = path.read_text()
    for name in names:
        declaration = f"    pub fn {name}("
        attribute = f'    #[cfg_attr(target_env = "nto65", link_name = "{name}64")]\n'
        if attribute + declaration not in text:
            if text.count(declaration) != 1:
                raise ValueError(f"{path}: unexpected {name} declaration")
            text = text.replace(declaration, attribute + declaration)
    path.write_text(text)


def install(libc, port):
    unix = libc / "src/unix"
    nto = unix / "nto"
    for filename in ("arm.rs", "mod.rs"):
        shutil.copyfile(port / "vendor/libc/src/unix/nto" / filename, nto / filename)

    # QNX's C headers select these symbols when _FILE_OFFSET_BITS=64.
    add_link_names(
        unix / "mod.rs",
        ("creat", "fstat", "ftruncate", "lockf", "lseek", "lstat",
         "mmap", "open", "pread", "pwrite", "readdir", "stat", "truncate"),
    )
    add_link_names(nto / "mod.rs", ("posix_fadvise", "posix_fallocate"))

    mod = nto / "mod.rs"
    text = mod.read_text()
    for field in ("st_mtim", "st_atim", "st_ctim"):
        declaration = f"        pub {field}: crate::timespec,"
        if text.count(declaration) != 1:
            raise ValueError(f"{mod}: unexpected {field} declaration")
        text = text.replace(declaration, '        #[cfg(not(target_env = "nto65"))]\n' + declaration)
    mod.write_text(text)

    # These sizes and offsets come from the BB10 ARM SDK with _FILE_OFFSET_BITS=64.
    with (nto / "arm.rs").open("a") as source:
        source.write('''
// memmap2 uses the BSD names for the POSIX advice operations.
pub const MADV_NORMAL: c_int = crate::POSIX_MADV_NORMAL;
pub const MADV_RANDOM: c_int = crate::POSIX_MADV_RANDOM;
pub const MADV_SEQUENTIAL: c_int = crate::POSIX_MADV_SEQUENTIAL;
pub const MADV_WILLNEED: c_int = crate::POSIX_MADV_WILLNEED;
pub const MADV_DONTNEED: c_int = crate::POSIX_MADV_DONTNEED;

pub unsafe fn madvise(addr: *mut c_void, len: size_t, advice: c_int) -> c_int {
    let error = unsafe { crate::posix_madvise(addr, len, advice) };
    if error > 0 {
        unsafe { *crate::__get_errno_ptr() = error };
        -1
    } else {
        error
    }
}

#[cfg(target_env = "nto65")]
const _: () = {
    core::assert!(core::mem::size_of::<crate::time_t>() == 4);
    core::assert!(core::mem::size_of::<crate::off_t>() == 8);
    core::assert!(core::mem::size_of::<crate::timespec>() == 8);
    core::assert!(core::mem::size_of::<crate::stat>() == 72);
    core::assert!(core::mem::offset_of!(crate::stat, st_size) == 8);
    core::assert!(core::mem::offset_of!(crate::stat, __old_st_mtime) == 32);
    core::assert!(core::mem::offset_of!(crate::stat, st_mode) == 44);
    core::assert!(core::mem::offset_of!(crate::stat, st_blocks) == 64);
    core::assert!(core::mem::offset_of!(crate::dirent, d_name) == 20);
};
''')


def patch_metadata(path):
    text = path.read_text()
    for field in ("atime", "mtime", "ctime"):
        for component, bb10_expr in (
            ("sec", f"self.as_inner().as_inner().__old_st_{field} as i64"),
            ("nsec", "0"),
        ):
            expr = f"self.as_inner().as_inner().st_{field[:-1]}.tv_{component} as i64"
            old = f"        {expr}\n"
            new = (
                '        #[cfg(target_env = "nto65")]\n'
                f"        {{ {bb10_expr} }}\n"
                '        #[cfg(not(target_env = "nto65"))]\n'
                f"        {{ {expr} }}\n"
            )
            if new not in text:
                if text.count(old) != 1:
                    raise ValueError(f"{path}: unexpected {field} {component} implementation")
                text = text.replace(old, new)
    path.write_text(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", type=Path)
    parser.add_argument("libc", type=Path, nargs="+")
    parser.add_argument("--metadata", type=Path, required=True)
    args = parser.parse_args()
    for libc in args.libc:
        install(libc, args.port)
    patch_metadata(args.metadata)


if __name__ == "__main__":
    main()
