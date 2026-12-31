"""Reproducible conversion microbenchmarks, including the original Python package."""

import os
import platform
import tracemalloc
from importlib.metadata import version
from statistics import median
from timeit import Timer

import text_unidecodez as z
from text_unidecode import unidecode as reference


def measure(fn, expected):
    if fn() != expected:
        raise AssertionError(f"unexpected output from {fn}")
    timer = Timer(fn)
    n = 1
    while (elapsed := timer.timeit(n)) < 0.003:
        n *= 5
    n = max(1, round(0.02 * n / elapsed))
    duration = median(timer.repeat(7, n)) * 1e6 / n
    tracemalloc.start()
    try:
        fn()
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return duration, peak


def row(name, fn, expected, reference_time=None):
    t, peak = measure(fn, expected)
    factor = f"{reference_time / t:.2f}x" if reference_time else "—"
    print(f"| {name} | {t:.3f} | {peak:,} | {factor} |", flush=True)
    return t


def main():
    print("# Conversion benchmarks\n")
    print(
        f"{platform.python_implementation()} {platform.python_version()}, {platform.system()} "
        f"{platform.machine()}, text-unidecode {version('text-unidecode')}, "
        f"text-unidecodez {z.__version__}."
    )
    if hasattr(os, "sched_getaffinity"):
        print(f"The process had access to {len(os.sched_getaffinity(0))} logical CPUs.")
    print(
        "Times are medians of seven calibrated runs after warmup, including Python call overhead. "
        "Inputs are built before timing. Peak Python allocations are measured separately with "
        "`tracemalloc` and exclude Zig allocations and thread stacks. "
        "Each speedup uses the Python reference for that input. The worker comparison uses "
        "the single-threaded Zig batch as its baseline.\n"
    )
    print("| Case | µs per call | Peak Python bytes | Speedup |\n|---|---:|---:|---:|")
    for label, s in [
        ("Short ASCII", "Hello, world!"),
        ("Latin", "Straße café"),
        ("Short Chinese", "你好，世界！"),
        ("Mixed", "Hello, 北京！café — Москва 😀"),
        ("64 KiB ASCII", "a" * 65536),
        ("64 KiB ASCII + é", "a" * 65536 + "é"),
        ("16,384 Chinese characters", "北京" * 8192),
        ("16,384 mixed characters", ("abc 中文 café 😀 xyz " * 1024)[:16384]),
    ]:
        expected = reference(s)
        base = row(label + " / Python", lambda s=s: reference(s), expected)
        row(label + " / Zig", lambda s=s: z.unidecode(s), expected, base)
    default = z.Transliterator()

    items = ["hello", "abc", "café", "北京", "😀"] * 600
    expected = list(map(reference, items))
    base = row("3,000 strings / Python", lambda: [reference(s) for s in items], expected)
    row("3,000 strings / Zig loop", lambda: [z.unidecode(s) for s in items], expected, base)
    row("3,000 strings / Zig batch", lambda: z.unidecode_batch(items), expected, base)
    row("3,000 strings / lazy iterator", lambda: list(default.iter(items)), expected, base)
    row("3,000 strings / chunks", lambda: sum(map(len, default.batches(items, 512))), len(items))
    text = "北京😀é" * 512
    result = reference(text)
    buffer = bytearray(len(result))
    row("Output length", lambda: default.length(text), len(result))
    row("Bytes", lambda: default.bytes(text), result.encode())
    row("Writable buffer", lambda: default.into(text, buffer), len(result))
    assert buffer == result.encode()
    row("Character lookup", lambda: default.lookup("北"), "Bei ")
    row("Replacement policy", lambda: z.unidecode(text, errors="replace"), "Bei Jing ?e" * 512)
    row("Normalization", lambda: z.unidecode("e\u0301" * 512, normalize="NFC"), "e" * 512)
    row(
        "Offset map",
        lambda: default.with_offsets("北" * 512),
        ("Bei " * 512, [(4 * i, 4 * i + 4) for i in range(512)]),
    )
    row("Slug", lambda: z.slugify("Café 北京!"), "cafe-bei-jing")
    converter = z.Transliterator({"😀": "X", "北京": "BJ"})
    row("Custom dictionary", lambda: converter(text), "BJXe" * 512)
    emoji_text = "A👩🏽‍💻中e\u0301" * 512
    row("Emoji count", lambda: z.emoji.count(emoji_text), 512)
    row("Grapheme count", lambda: z.unicode.grapheme_len(emoji_text), 2048)
    row("Display width", lambda: z.unicode.display_width(emoji_text), 3072)
    row("Script lookup", lambda: z.unicode.script("中"), "Han")
    row("Emoji name (zh)", lambda: z.emoji.name("😀", "zh"), "嘿嘿")
    row("Halfwidth", lambda: z.normalize.width("ＡＢＣ１２３", "half"), "ABC123")
    row(
        "Mandarin with tones",
        lambda: z.romanize("北京重庆", "zh", tones=True),
        "běi jīng chóng qìng",
    )
    process = z.TextProcessor(language="zh", emoji="shortcode", whitespace="normalize")
    row("Text processor", lambda: process(" 北京  😀"), "bei jing :grinning_face:")
    large = [text * 32] * 64
    expected = [result * 32] * len(large)
    serial = row("64 × 65,536 characters / 1 worker", lambda: z.unidecode_batch(large), expected)
    row(
        "64 × 65,536 characters / 4 workers",
        lambda: z.unidecode_batch(large, workers=4),
        expected,
        serial,
    )


if __name__ == "__main__":
    main()
