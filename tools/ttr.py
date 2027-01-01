"""Tutorial file: u32 head=8, u32 count, then entries [u32 size][u32 title_off][u32 body_off][flags..][title][pages];
each page is [u32 bytes incl. itself][UTF-16LE, nul-terminated]."""
import struct

def parse(b):
    head, n = struct.unpack_from("<II", b)
    p, entries = head, []
    for _ in range(n):
        size, t, body = struct.unpack_from("<III", b, p)
        e = b[p:p + size]
        title = e[t:body].decode("utf-16le").split("\0")[0]
        pages, q = [], body
        while q + 4 <= size and 4 <= (ln := struct.unpack_from("<I", e, q)[0]) <= size - q:
            pages.append(e[q + 4:q + ln].decode("utf-16le").split("\0")[0])
            q += ln + (-ln % 4)
        entries.append((e[:t], title, pages, e[q:]))
        p += size
    return b[:head + 0], entries, b[p:]

def _z(s, pad):
    x = (s + "\0").encode("utf-16le")
    return x + b"\0" * (-(len(x) + pad) % 4)

def build(parsed, table=None):
    head, entries, tail = parsed
    tr = (lambda s: table.get(s, s)) if table is not None else (lambda s: s)
    out = bytearray(head[:4] + struct.pack("<I", len(entries)) + head[8:])
    for hdr, title, pages, rest in entries:
        e = bytearray(hdr) + _z(tr(title), 0)
        body = len(e)
        for s in pages:
            x = _z(tr(s), 0)  # the stored length includes the padding
            e += struct.pack("<I", len(x) + 4) + x
        e += rest
        struct.pack_into("<I", e, 0, len(e))
        struct.pack_into("<I", e, 8, body)
        out += e
    return bytes(out + tail)
