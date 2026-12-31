"""Measure median call time and peak traced allocations on this interpreter."""

import platform
import statistics
import timeit
import tracemalloc

from text_unidecodez import unidecode, unidecode_batch


def measure(label, call, number):
    samples = timeit.repeat(call, number=number, repeat=5)
    ns = statistics.median(samples) * 1e9 / number
    tracemalloc.start()
    try:
        call()
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    print(f"{label:<28} {ns:>10,.1f} ns   {peak:>9,} bytes")


def main():
    print(platform.python_implementation(), platform.python_version(), platform.machine())
    ascii_text = "x" * 65536
    late_accent = ascii_text + "é"
    measure("ASCII (64 KiB)", lambda: unidecode(ascii_text), 2000)
    measure("ASCII + accent", lambda: unidecode(late_accent), 1000)
    for name, texts in [
        ("ASCII", ["hello", "abc", ""] * 1000),
        ("Mixed", ["hello", "abc", "café", "北京", "😀"] * 600),
        ("Single character", ["é"] * 10000),
    ]:
        assert unidecode_batch(texts) == [unidecode(s) for s in texts]
        measure(f"{name} / loop", lambda texts=texts: [unidecode(s) for s in texts], 200)
        measure(f"{name} / batch", lambda texts=texts: unidecode_batch(texts), 200)


if __name__ == "__main__":
    main()
