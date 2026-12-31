"""Rebuild the Zig table from the pinned text-unidecode 1.3 development dependency."""

from hashlib import sha256
from importlib.resources import files
from pathlib import Path
from struct import pack


def main():
    raw = files("text_unidecode").joinpath("data.bin").read_bytes()
    if (
        sha256(raw).hexdigest()
        != "7924666da4ce0ad24d4b8142b330e6d8e89465cd883934724cd9e4b7d8130f09"
    ):
        raise ValueError("expected the original text-unidecode 1.3 data.bin")
    entries = [b"\0", *raw.split(b"\0")]
    if len(entries) != 65536:
        raise ValueError("expected one entry per BMP code point")
    offsets, lengths, pool = bytearray(), bytearray(32768), bytearray()
    starts = {}
    for cp, value in enumerate(entries):
        if not value.isascii() or len(value) > 15:
            raise ValueError(f"unsupported mapping at U+{cp:04X}")
        if value not in starts:
            starts[value] = len(pool)
            pool.extend(value)
        offsets.extend(pack("<H", starts[value]))
        lengths[cp // 2] |= len(value) << (4 * (cp % 2))
    target = Path(__file__).resolve().parents[1] / "src/text-unidecode/table.bin"
    target.write_bytes(offsets + lengths + pool)


if __name__ == "__main__":
    main()
