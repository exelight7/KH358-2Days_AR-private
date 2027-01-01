"""Mission texts into a game copy. python tools/build_msl.py <game dir>
msl_en.msi: u16 record count, then records [u16 size][46 bytes of mission data]
[title][mission][requirements][extra] as nul-terminated UTF-16LE. Table: 03_translation/msl_ar.tsv."""
import struct, sys
from pathlib import Path
import build_text, p2

SRC = build_text.ORIG.parent / "nitrofs/UI/cm/msl_en.msi.z"

def parse(b):
    n, p, out = struct.unpack_from("<H", b)[0], 2, []
    for _ in range(n):
        size = struct.unpack_from("<H", b, p)[0]
        parts = b[p + 48:p + size].decode("utf-16le").split("\0")
        assert len(parts) == 5 and parts[4] == "", ("record shape", p)
        out.append((b[p + 2:p + 48], parts[:4]))
        p += size
    assert p == len(b), "trailing data"
    return out

def build(records, table):
    out = bytearray(struct.pack("<H", len(records)))
    for head, parts in records:
        body = "".join(table.get(s, s) + "\0" for s in parts).encode("utf-16le")
        out += struct.pack("<H", 48 + len(body)) + head + body
    return bytes(out)

def original():
    return p2.dd.decompress_nitro(SRC.read_bytes())[1]

def unique():
    return list(dict.fromkeys(s for _, parts in parse(original()) for s in parts if s))

if __name__ == "__main__":
    data = Path(sys.argv[1]) / "data/extracted/1ecf5e7a41a2ae48"
    orig = original()
    records = parse(orig)
    assert build(records, {}) == orig, "unchanged rebuild differs"
    table = build_text.translations("02_extracted/msl_unique.json", "03_translation/msl_ar.tsv")
    new = build(records, table)
    packed = build_text.lz11_store(new)
    assert p2.dd.decompress_nitro(packed)[1] == new and len(parse(new)) == len(records)
    (data / "nitrofs/UI/cm/msl_en.msi.z").write_bytes(packed)
    plain = data / "decompressed/UI/cm/msl_en.msi"
    if plain.exists():
        plain.write_bytes(new)
    used = sum(s in table for _, parts in records for s in parts)
    total = sum(bool(s) and s != "%s" for _, parts in records for s in parts)
    print("missions:", len(records), "records,", len(table), "translations,", used, "of", total, "strings")
