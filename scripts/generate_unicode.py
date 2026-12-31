"""Rebuild pinned Unicode datasets. Pass --cache DIR to reuse verified downloads."""

import argparse
import gzip
import json
import unicodedata
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from struct import pack
from urllib.request import urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from pack_tables import pack_rows

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src/unicode"
UCD = "https://www.unicode.org/Public/18.0.0/ucd/"
CLDR = "https://unicode.org/Public/cldr/49.1/core.zip"
FILES = {
    CLDR: "948c19a20b6d5c2856b6f4ee9bed2754503f7d0e49af3293873f451aee17a90a",
    "Unihan.zip": "4c93ea9c1f636451729a840978f1667a53886af37ba854fdcce109721c63d43e",
    "auxiliary/GraphemeBreakTest.txt": "b0cf047ee94485bbdc846de2b902f5f8a815f6b674f9d04223cddadd91c9df31",
    "emoji/emoji-data.txt": "80d00f8e616a0ef27fd6b8de3b758c06383b5d917e2977709578e68baf733bf1",
    "DerivedCoreProperties.txt": "09c928886a178fcafd93c29e4bd59073a058e5a100b716d425cb563ab50f68c9",
    "auxiliary/GraphemeBreakProperty.txt": "0839dcb79e4ac639ecd538b1abf7c9d22e3f9dd265b7e182d33627aa4d75b45a",
    "EastAsianWidth.txt": "a0cf29eacd00cfcaec4381c6b7c281685f18dbb4e7ff82b4076ccb342ca839aa",
    "extracted/DerivedGeneralCategory.txt": "d6b151d2d40ee9b1876d26f417980f45ffae47b6055ccf7203cb31f07a030f94",
    "Blocks.txt": "a58f8d322f3c5e254f9f97b1cbf76a454a7e02de6ac35619a5e4f27aaabfd553",
    "Scripts.txt": "0071fd81b6aeae25f6e8bce8efec3066a6476a91b49bdb2f52dc76e817862a6a",
    "UnicodeData.txt": "0736451de439ae7baf1425136617da495e09ee5afbe6e394374db7009ea08950",
    "extracted/DerivedName.txt": "ac6cf808ea4ee29323031d5ba9449de13da51398a3f5ce401546d8fceb976df7",
}


def read(cache, path):
    target = cache / Path(path).name
    if target.is_file():
        raw = target.read_bytes()
    else:
        with urlopen(path if path.startswith("https:") else UCD + path, timeout=90) as response:
            raw = response.read()
    if sha256(raw).hexdigest() != FILES[path]:
        raise ValueError(f"checksum mismatch for {path}")
    if not target.is_file():
        target.write_bytes(raw)
    return raw


def records(cache, path):
    for line in read(cache, path).decode().splitlines():
        line = line.partition("#")[0].strip()
        if line:
            interval, *values = (s.strip() for s in line.split(";"))
            ends = interval.split("..")
            yield int(ends[0], 16), int(ends[-1], 16), values


def translation_maps(cache):
    tables = defaultdict(dict)
    for line in read(cache, "UnicodeData.txt").decode().splitlines():
        cp, name, _, _, _, decomposition, decimal, *_ = line.split(";")
        ch = chr(int(cp, 16))
        if decimal:
            tables["digits"][ch] = decimal
        if not decomposition.startswith("<"):
            continue
        tag, *codes = decomposition.split()
        value = "".join(chr(int(c, 16)) for c in codes)
        if tag in ("<wide>", "<narrow>"):
            direct, reverse = ("half", "full") if tag == "<wide>" else ("full", "half")
            tables[direct][ch] = value
            tables[reverse][value] = ch
        if tag in ("<super>", "<sub>", "<circle>", "<font>", "<square>", "<fraction>"):
            tables[tag[1:-1]][ch] = value.replace("⁄", "/")
        if "ROMAN NUMERAL" in name:
            tables["roman"][ch] = value
        if "LIGATURE" in name:
            tables["ligatures"][ch] = value
    for cp in range(0x30A0, 0x3100):
        ch = chr(cp)
        parts = unicodedata.normalize("NFD", ch)
        if len(parts) == 2 and all(c in tables["half"] for c in parts):
            pair = "".join(tables["half"][c] for c in parts)
            tables["half"][ch] = pair
            tables["kana"][pair] = ch
    tables["fraction"]["⁄"] = "/"
    return tables


def translations(cache):
    tables = translation_maps(cache)
    # Order matches Transform in tables.zig. Each kind has a directory of
    # 256-code-point pages, ending with a dedicated page for voiced kana.
    kinds = (
        "half",
        "full",
        "digits",
        "fraction",
        "super",
        "sub",
        "font",
        "circle",
        "roman",
        "ligatures",
        "square",
    )
    pages = {}
    pool = bytearray(b"\0")
    offsets = {}
    for i, kind in enumerate(kinds):
        for text, value in tables[kind].items():
            cp = ord(text)
            if cp >= 0x20000:
                raise ValueError("increase the translation directory size")
            page = i * 513 + (cp >> 8)
            if page not in pages:
                pages[page] = [0] * 256
            if value not in offsets:
                offsets[value] = len(pool)
                encoded = value.encode()
                pool.extend(bytes([len(encoded), len(value)]) + encoded)
            pages[page][cp & 255] = offsets[value]

    voiced = [0] * 256
    for (base, mark), value in tables["kana"].items():
        key = (ord(base) - 0xFF66) * 2 + ord(mark) - 0xFF9E
        encoded = value.encode()
        voiced[key] = len(pool)
        pool.extend(bytes([len(encoded), len(value)]) + encoded)
    pages[kinds.index("full") * 513 + 512] = voiced
    directory = bytearray(len(kinds) * 513)
    data = bytearray()
    for i, (page, indexes) in enumerate(pages.items(), start=1):
        directory[page] = i
        data.extend(pack("<256H", *indexes))
    header = pack("<II", 8 + len(directory), 8 + len(directory) + len(data))
    (DATA / "translations.bin").write_bytes(header + directory + data + pool)


def names(cache):
    # Keep algorithmic names as ranges. Column 3 is a permutation of row
    # indices sorted by name, allowing reverse lookup without a second pool.
    entries = []
    for first, last, (name,) in records(cache, "extracted/DerivedName.txt"):
        if name.endswith("*"):
            entries.append((first, name[:-1], last))
        elif first == last:
            entries.append((first, name, 0))
        else:
            raise ValueError(f"unexpected name range {name}")
    entries.sort()
    reverse = sorted(range(len(entries)), key=lambda i: entries[i][1])
    rows = [(*row, index) for row, index in zip(entries, reverse, strict=True)]
    (DATA / "names.bin").write_bytes(pack_rows(rows))


GCB = (
    "Other",
    "CR",
    "LF",
    "Control",
    "Extend",
    "ZWJ",
    "Regional_Indicator",
    "Prepend",
    "SpacingMark",
    "L",
    "V",
    "T",
    "LV",
    "LVT",
)
INCB = ("None", "Linker", "Extend", "Consonant")


def properties(cache):
    # Merge changes across independent interval lists into a single lookup.
    fields = {
        "Scripts.txt": "Unknown",
        "Blocks.txt": "No_Block",
        "extracted/DerivedGeneralCategory.txt": "Cn",
        "EastAsianWidth.txt": "N",
        "auxiliary/GraphemeBreakProperty.txt": "Other",
        "DerivedCoreProperties.txt": "None",
        "Extended_Pictographic": False,
        "Emoji_Presentation": False,
        "Emoji": False,
    }
    changes = defaultdict(dict)
    changes[0] = {}
    for field, default in fields.items():
        source = "emoji/emoji-data.txt" if default is False else field
        intervals = []
        for start, end, values in records(cache, source):
            if default is False:
                if values[0] != field:
                    continue
                value = True
            elif field == "DerivedCoreProperties.txt":
                if values[0] != "InCB":
                    continue
                value = values[1]
            else:
                value = values[0]
            intervals.append((start, end, value))
        for start, end, value in sorted(intervals):
            changes[start][field] = value
            changes[end + 1][field] = default
    result = bytearray()
    labels = {}
    last = None
    for start, updates in sorted(changes.items()):
        if start > 0x10FFFF:
            break
        fields.update(updates)
        script, block, category, width, gcb, incb, pict, presentation, is_emoji = fields.values()
        label = (script, block, category, width)
        index = labels.setdefault(label, len(labels))
        flags = GCB.index(gcb) | (INCB.index(incb) << 4) | (pict << 6) | (presentation << 7)
        zero = category in ("Cc", "Cf", "Cs", "Mn", "Me", "Zl", "Zp") or gcb in ("Extend", "ZWJ")
        columns = (width in ("W", "F")) | ((width == "A") << 1) | (zero << 2) | (is_emoji << 3)
        item = index, flags, columns
        if item != last:
            result.extend(pack("<IHBB", start, *item))
            last = item
    (ROOT / "src/unicode/properties.bin").write_bytes(result)
    (DATA / "fields.bin").write_bytes(pack_rows(list(labels)))


LOCALES = ("en", "zh", "zh_Hant", "ja", "ko", "fr", "de", "es", "it", "pt", "ru", "ar", "hi")


def annotations(cldr, locale):
    names = {}
    for folder in ("annotations", "annotationsDerived"):
        root = ET.fromstring(cldr.read(f"common/{folder}/{locale}.xml"))
        for node in root.iter("annotation"):
            if node.get("type") == "tts" and node.text not in (None, "↑↑↑", "∅∅∅"):
                names[node.attrib["cp"].replace("\ufe0f", "")] = node.text
    return names


def languages(cache):
    with ZipFile(BytesIO(read(cache, CLDR))) as cldr:
        (DATA / "CLDR-LICENSE.txt").write_bytes(cldr.read("LICENSE"))
        locales = [annotations(cldr, lang) for lang in LOCALES]
    keys = sorted(set().union(*locales))
    rows = [(key, *(names.get(key, "") for names in locales)) for key in keys]
    (DATA / "labels.bin").write_bytes(pack_rows(rows))

    unihan = ZipFile(BytesIO(read(cache, "Unihan.zip")))
    mandarin = {}
    for line in unihan.read("Unihan_Readings.txt").decode().splitlines():
        if "\tkMandarin\t" in line:
            cp, _, readings = line.split("\t")
            mandarin[chr(int(cp.removeprefix("U+"), 16))] = readings.split()[0]
    # A two-level index avoids building a 44K-entry dictionary per processor.
    pages = {}
    offsets = {}
    pool = bytearray(b"\0")
    tones = dict.fromkeys((0x300, 0x301, 0x304, 0x30C))
    for ch, reading in sorted(mandarin.items()):
        if reading not in offsets:
            offsets[reading] = len(pool)
            plain = unicodedata.normalize(
                "NFC", unicodedata.normalize("NFD", reading).translate(tones)
            )
            assert len(plain) == len(reading)
            a, b = plain.encode(), reading.encode()
            pool.extend(bytes([len(plain), len(a), len(b)]) + a + b)
        page, index = divmod(ord(ch), 256)
        if page not in pages:
            pages[page] = [0] * 256
        pages[page][index] = offsets[reading]
    directory = [0] * 0x1100
    data = bytearray()
    for i, (page, indexes) in enumerate(pages.items(), start=1):
        directory[page] = i
        data.extend(pack("<256H", *indexes))
    header = pack("<I4352H", 4 + len(directory) * 2 + len(data), *directory)
    (ROOT / "src/unicode/pinyin.bin").write_bytes(header + data + pool)


def verify(cache):
    """Compare installed public functions against the upstream source files."""
    from text_unidecodez import (
        NAME_LANGUAGES,
        TextProcessor,
        _native,
        unicode_lookup,
        unicode_name,
    )

    count = 0
    for kind, mappings in translation_maps(cache).items():
        for text, expected in mappings.items():
            if _native._translate(text, "full" if kind == "kana" else kind) != expected:
                raise SystemExit(f"incorrect {kind} conversion for {text!r}")
            count += 1
    print(f"Verified {count} selective conversions")

    count = 0
    for first, last, (name,) in records(cache, "extracted/DerivedName.txt"):
        for cp in range(first, last + 1):
            expected = name.replace("*", f"{cp:04X}")
            if unicode_name(cp) != expected or unicode_lookup(expected) != chr(cp):
                raise SystemExit(f"name mismatch at U+{cp:04X}")
            count += 1
    print(f"Verified {count} Unicode names in both directions")

    plain = TextProcessor(language="zh")
    tones = TextProcessor(language="zh", tones=True)
    count = 0
    with ZipFile(BytesIO(read(cache, "Unihan.zip"))) as unihan:
        for line in unihan.read("Unihan_Readings.txt").decode().splitlines():
            if "\tkMandarin\t" not in line:
                continue
            cp, _, values = line.split("\t")
            ch = chr(int(cp.removeprefix("U+"), 16))
            expected = values.split()[0]
            stripped = "".join(
                c
                for c in unicodedata.normalize("NFD", expected)
                if c not in "\u0300\u0301\u0304\u030c"
            )
            if tones(ch) != expected or plain(ch) != unicodedata.normalize("NFC", stripped):
                raise SystemExit(f"Mandarin reading mismatch at {cp}")
            count += 1
    print(f"Verified {count} Mandarin readings with and without tones")

    count = 0
    with ZipFile(BytesIO(read(cache, CLDR))) as cldr:
        for i, language in enumerate(NAME_LANGUAGES):
            for glyph, expected in annotations(cldr, language.replace("-", "_")).items():
                if _native._label(glyph, i) != expected:
                    raise SystemExit(f"incorrect label for {glyph} in {language}")
                count += 1
    print(f"Verified {count} labels in {len(NAME_LANGUAGES)} locales")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / ".zig-cache/unicode")
    parser.add_argument(
        "--check", action="store_true", help="check installed conversions, names and readings"
    )
    args = parser.parse_args()
    cache = args.cache
    cache.mkdir(exist_ok=True, parents=True)
    if args.check:
        verify(cache)
        return
    DATA.mkdir(exist_ok=True)
    translations(cache)
    names(cache)
    properties(cache)
    languages(cache)
    cases = []
    for row in read(cache, "auxiliary/GraphemeBreakTest.txt").decode().splitlines():
        case = row.partition("#")[0].strip()
        if case:
            cases.append(
                [
                    "".join(chr(int(cp, 16)) for cp in group.replace("×", " ").split())
                    for group in case.split("÷")
                    if group.strip()
                ]
            )
    target = ROOT / "tests/data/graphemes.json.gz"
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(gzip.compress(json.dumps(cases).encode(), mtime=0))


if __name__ == "__main__":
    main()
