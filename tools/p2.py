"""P2 archive: header, u16 sector offsets at 0x10, then u32 sizes (top bit = LZ compressed), 512-byte sectors."""
import importlib.util, struct, sys
_s = importlib.util.spec_from_file_location("dd", "C:/Games/KH3582_AR/01_original/pristine/tools/decompress_data.py")
dd = importlib.util.module_from_spec(_s); sys.modules["dd"] = dd; _s.loader.exec_module(dd)

def unpack(b):
    assert b[:2] == b"P2"
    n, data = struct.unpack_from("<H", b, 2)[0], struct.unpack_from("<I", b, 12)[0]
    offs = struct.unpack_from(f"<{n}H", b, 16)
    sizes = struct.unpack_from(f"<{n}I", b, 16 + (2 * n + 3 & ~3))
    raw = [b[data + o * 512:data + o * 512 + (s & 0x7FFFFFFF)] for o, s in zip(offs, sizes)]
    return [dd.decompress_nitro(r)[1] if s >> 31 else r for r, s in zip(raw, sizes)]

def pack(b, members):
    """same header, members stored uncompressed"""
    n, data = struct.unpack_from("<H", b, 2)[0], struct.unpack_from("<I", b, 12)[0]
    assert len(members) == n
    head, body, offs = bytearray(b[:data]), bytearray(), []
    for m in members:
        offs.append(len(body) // 512)
        body += m + b"\0" * (-len(m) % 512)
    struct.pack_into(f"<{n}H", head, 16, *offs)
    if n % 2 and head[16 + 2 * n:18 + 2 * n] != b"\0\0":  # an odd count leaves room for the end sector
        struct.pack_into("<H", head, 16 + 2 * n, len(body) // 512)
    struct.pack_into(f"<{n}I", head, 16 + (2 * n + 3 & ~3), *map(len, members))
    return bytes(head + body)

def texts(x):
    """database member: u32 count, u32 end offset of each string, then the UTF-16 strings, nul-terminated"""
    n = struct.unpack_from("<I", x)[0]
    ends = struct.unpack_from(f"<{n}I", x, 4)
    base = 4 + 4 * n
    assert base + ends[-1] == len(x)
    return [x[base + a:base + b].decode("utf-16le")[:-1] for a, b in zip((0,) + ends, ends)]

def build(strings):
    blobs = [(s + "\0").encode("utf-16le") for s in strings]
    ends, at = [], 0
    for b in blobs:
        at += len(b)
        ends.append(at)
    return struct.pack(f"<I{len(blobs)}I", len(blobs), *ends) + b"".join(blobs)
