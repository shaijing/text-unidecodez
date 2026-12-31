# Conversion benchmarks

CPython 3.13.15, Linux x86_64, text-unidecode 1.3, text-unidecodez 2.0.0.
The process had access to 4 logical CPUs.
Times are medians of seven calibrated runs after warmup, including Python call overhead. Inputs are built before timing. Peak Python allocations are measured separately with `tracemalloc` and exclude Zig allocations and thread stacks. Each speedup uses the Python reference for that input. The worker comparison uses the single-threaded Zig batch as its baseline.

| Case | µs per call | Peak Python bytes | Speedup |
|---|---:|---:|---:|
| Short ASCII / Python | 0.364 | 182 | — |
| Short ASCII / Zig | 0.019 | 0 | 19.39x |
| Latin / Python | 0.324 | 181 | — |
| Latin / Zig | 0.035 | 53 | 9.38x |
| Short Chinese / Python | 0.288 | 264 | — |
| Short Chinese / Zig | 0.032 | 58 | 8.91x |
| Mixed / Python | 0.920 | 712 | — |
| Mixed / Zig | 0.054 | 73 | 17.02x |
| 64 KiB ASCII / Python | 1393.549 | 628,009 | — |
| 64 KiB ASCII / Zig | 0.019 | 0 | 74517.28x |
| 64 KiB ASCII + é / Python | 1455.937 | 628,010 | — |
| 64 KiB ASCII + é / Zig | 1.912 | 65,578 | 761.40x |
| 16,384 Chinese characters / Python | 595.754 | 210,437 | — |
| 16,384 Chinese characters / Zig | 21.331 | 73,769 | 27.93x |
| 16,384 mixed characters / Python | 508.393 | 159,603 | — |
| 16,384 mixed characters / Zig | 29.057 | 22,795 | 17.50x |
| 3,000 strings / Python | 450.190 | 137,552 | — |
| 3,000 strings / Zig loop | 41.075 | 83,032 | 10.96x |
| 3,000 strings / Zig batch | 32.599 | 81,000 | 13.81x |
| 3,000 strings / lazy iterator | 32.258 | 83,136 | 13.96x |
| 3,000 strings / chunks | 39.270 | 18,777 | — |
| Output length | 0.936 | 136 | — |
| Bytes | 2.706 | 5,241 | — |
| Writable buffer | 2.694 | 136 | — |
| Character lookup | 0.329 | 136 | — |
| Replacement policy | 17.542 | 5,823 | — |
| Normalization | 7.077 | 6,392 | — |
| Offset map | 14.321 | 34,913 | — |
| Slug | 0.674 | 158 | — |
| Custom dictionary | 28.403 | 2,089 | — |
| Emoji count | 16.227 | 28 | — |
| Grapheme count | 39.945 | 28 | — |
| Display width | 42.457 | 28 | — |
| Script lookup | 0.117 | 60 | — |
| Emoji name (zh) | 0.300 | 723 | — |
| Halfwidth | 0.147 | 79 | — |
| Mandarin with tones | 0.645 | 224 | — |
| Text processor | 1.393 | 398 | — |
| 64 × 65,536 characters / 1 worker | 6907.590 | 10,488,896 | — |
| 64 × 65,536 characters / 4 workers | 3776.294 | 10,522,556 | 1.83x |
