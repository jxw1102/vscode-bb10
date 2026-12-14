"""Set the main thread stack reservation in a staged BB10 ARM executable."""
import struct
import sys


def set_stack(path, size):
    with open(path, "r+b") as elf:
        header = elf.read(52)
        if header[:6] != b"\x7fELF\x01\x01" or header[18:20] != b"\x28\x00":
            raise ValueError("Expected little-endian ELF32 ARM")
        table, = struct.unpack_from("<I", header, 28)
        stride, count = struct.unpack_from("<HH", header, 42)
        for i in range(count):
            elf.seek(table + i * stride)
            kind, offset, _, _, length = struct.unpack("<5I", elf.read(20))
            if kind != 4:  # PT_NOTE
                continue
            elf.seek(offset)
            notes = elf.read(length)
            pos = 0
            while pos + 12 <= len(notes):
                name, data, tag = struct.unpack_from("<III", notes, pos)
                pos += 12
                if (name, data, tag) == (4, 8, 3) and notes[pos:pos+4] == b"QNX\0":
                    # QNT_STACK stores the reservation followed by the initial commit.
                    current, commit = struct.unpack_from("<II", notes, pos + 4)
                    elf.seek(offset + pos + 4)
                    elf.write(struct.pack("<I", max(current, size)))
                    return
                pos += ((name + 3) & ~3) + ((data + 3) & ~3)
        raise ValueError("Missing QNX stack note")


if __name__ == "__main__":
    set_stack(sys.argv[1], 4 * 1024 * 1024)
