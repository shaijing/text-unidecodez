# Conversion benchmarks

CPython 3.13.15, Linux x86_64, text-unidecode 1.3, text-unidecodez 2.0.0.
The process had access to 4 logical CPUs.
Times are medians of seven calibrated runs after warmup, including Python call overhead. Inputs are built before timing. Peak Python allocations are measured separately with `tracemalloc` and exclude Zig allocations and thread stacks. Each speedup uses the Python reference for that input. The worker comparison uses the single-threaded Zig batch as its baseline.

| Case | µs per call | Peak Python bytes | Speedup |
|---|---:|---:|---:|
| Short ASCII / Python | 0.348 | 182 | — |
| Short ASCII / Zig | 0.019 | 0 | 18.47x |
| Latin / Python | 0.311 | 181 | — |
| Latin / Zig | 0.035 | 53 | 8.93x |
| Short Chinese / Python | 0.273 | 264 | — |
| Short Chinese / Zig | 0.032 | 58 | 8.66x |
| Mixed / Python | 0.853 | 712 | — |
| Mixed / Zig | 0.051 | 73 | 16.59x |
| 64 KiB ASCII / Python | 1389.973 | 628,009 | — |
| 64 KiB ASCII / Zig | 0.019 | 0 | 73582.52x |
| 64 KiB ASCII + é / Python | 1445.549 | 628,010 | — |
| 64 KiB ASCII + é / Zig | 1.893 | 65,578 | 763.80x |
| 16,384 Chinese characters / Python | 555.392 | 210,437 | — |
| 16,384 Chinese characters / Zig | 21.349 | 73,769 | 26.01x |
| 16,384 mixed characters / Python | 484.707 | 159,603 | — |
| 16,384 mixed characters / Zig | 26.108 | 22,795 | 18.57x |
| 3,000 strings / Python | 425.374 | 137,552 | — |
| 3,000 strings / Zig loop | 41.718 | 83,032 | 10.20x |
| 3,000 strings / Zig batch | 31.589 | 81,000 | 13.47x |
| 3,000 strings / lazy iterator | 31.440 | 83,136 | 13.53x |
| 3,000 strings / chunks | 38.301 | 18,689 | — |
| Output length | 0.767 | 28 | — |
| Bytes | 2.581 | 5,153 | — |
| Writable buffer | 2.623 | 28 | — |
| Character lookup | 0.156 | 45 | — |
| Replacement policy | 21.542 | 5,823 | — |
| Normalization | 7.041 | 6,392 | — |
| Offset map | 14.276 | 34,825 | — |
| Slug | 0.678 | 158 | — |
| Custom dictionary | 28.663 | 2,089 | — |
| Emoji count | 15.998 | 28 | — |
| Grapheme count | 39.795 | 28 | — |
| Display width | 42.971 | 28 | — |
| Script lookup | 0.096 | 76 | — |
| Emoji name (zh) | 0.329 | 723 | — |
| Halfwidth | 0.073 | 47 | — |
| Mandarin with tones | 0.392 | 224 | — |
| Text processor | 0.925 | 398 | — |
| 64 × 65,536 characters / 1 worker | 6559.112 | 10,488,896 | — |
| 64 × 65,536 characters / 4 workers | 2223.136 | 10,522,556 | 2.95x |
