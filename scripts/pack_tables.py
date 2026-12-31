"""Binary row format shared with src/tables.zig. Only used by data generators."""

from struct import pack


def pack_rows(rows):
    """Store integers directly and strings as (byte length, 24-bit pool offset)."""
    width = len(rows[0])
    data = bytearray(pack("<II", len(rows), width))
    pool = bytearray()
    refs = {}
    for row in rows:
        if len(row) != width:
            raise ValueError("inconsistent row width")
        for value in row:
            if isinstance(value, str):
                if value not in refs:
                    encoded = value.encode("utf-8")
                    if len(encoded) > 255 or len(pool) >= 1 << 24:
                        raise ValueError("string exceeds packed format")
                    refs[value] = len(encoded) << 24 | len(pool)
                    pool.extend(encoded)
                value = refs[value]
            data.extend(pack("<I", value))
    return data + pool
