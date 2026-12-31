"""Generate the read-only emoji trie from Unicode Emoji 18.0 test data."""

import argparse
import gzip
import json
import re
import unicodedata
from hashlib import sha256
from pathlib import Path
from struct import pack
from urllib.request import urlopen

SOURCE = "https://www.unicode.org/Public/18.0.0/emoji/emoji-test.txt"
DIGEST = "8f3735cda1f92a779d78af67cf86066bb1f07143dc22f2ac29394d9bc57ab21a"
TARGET = Path(__file__).resolve().parents[1] / "src/unicode/emoji.bin"


def entries(raw):
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("expected the Unicode Emoji 18.0 emoji-test.txt")
    for line in raw.decode("utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        points, rest = line.split(";", 1)
        _, _, name = rest.split(" # ", 1)[1].split(" ", 2)
        name = name.replace("#", "hash").replace("*", "asterisk").replace("’", "")
        ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").lower()
        token = b":" + b"_".join(re.findall(rb"[a-z0-9]+", ascii_name)) + b":"
        yield tuple(int(cp, 16) for cp in points.split()), token


def generate(raw):
    root = {}
    pool = bytearray()
    offsets = {}
    for sequence, token in entries(raw):
        node = root
        for cp in sequence:
            node = node.setdefault(cp, {})
        if token not in offsets:
            offsets[token] = len(pool)
            pool.extend(token)
        if not 2 < len(token) < 256 or offsets[token] >= 1 << 24:
            raise ValueError("shortcode exceeds the packed format")
        node[None] = (len(token) << 24) | offsets[token]

    # Breadth-first order keeps the sorted children of each node contiguous.
    nodes = [(0, root)]
    records = bytearray()
    for cp, node in nodes:
        token = node.pop(None, 0)
        records.extend(pack("<IHHI", cp, len(nodes), len(node), token))
        nodes.extend(sorted(node.items()))
    return pack("<I", 4 + len(records)) + records + pool


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path, help="local emoji-test.txt")
    parser.add_argument(
        "--check", action="store_true", help="verify the index and installed extension"
    )
    args = parser.parse_args()
    if args.file:
        raw = args.file.read_bytes()
    else:
        with urlopen(SOURCE, timeout=30) as response:
            raw = response.read()
    data = generate(raw)
    # The official file lists the fully-qualified spelling before its aliases.
    canonical = {}
    for points, token in entries(raw):
        canonical.setdefault(token.decode("ascii"), "".join(map(chr, points)))
    reverse = TARGET.parents[2] / "python/text_unidecodez/data/shortcodes.json.gz"
    if args.check:
        from text_unidecodez import (
            count_emoji,
            demojize,
            emojize,
            extract_emoji,
            is_emoji,
            remove_emoji,
            unidecode,
        )

        if json.loads(gzip.decompress(reverse.read_bytes())) != canonical:
            raise SystemExit("reverse emoji index is outdated")
        for token, glyph in canonical.items():
            if emojize(token) != glyph:
                raise SystemExit(f"reverse conversion failed for {token}")

        if TARGET.read_bytes() != data:
            raise SystemExit("embedded emoji index is outdated")
        count = 0
        for points, token in entries(raw):
            glyph = "".join(map(chr, points))
            expected = token.decode("ascii")
            if demojize(glyph) != expected or unidecode(glyph, emoji=True) != expected:
                raise SystemExit(f"emoji conversion failed for {points!r}")
            if (
                not is_emoji(glyph)
                or count_emoji(glyph) != 1
                or remove_emoji(glyph)
                or extract_emoji(glyph) != [glyph]
            ):
                raise SystemExit(f"emoji scan failed for {points!r}")
            count += 1
        print(f"Verified {count} Unicode emoji sequences")
    else:
        TARGET.write_bytes(data)
        reverse.parent.mkdir(parents=True, exist_ok=True)
        reverse.write_bytes(
            gzip.compress(json.dumps(canonical, ensure_ascii=False).encode(), mtime=0)
        )
