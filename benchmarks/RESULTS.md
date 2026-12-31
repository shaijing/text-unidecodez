# Conversion benchmarks

CPython 3.13.15, Linux x86_64, text-unidecode 1.3, text-unidecodez 1.0.0.
The process had access to 4 logical CPUs.
Times are medians of seven calibrated runs after warmup, including Python call overhead. Inputs are built before timing. Peak Python allocations are measured separately with `tracemalloc` and exclude Zig allocations and thread stacks. Each speedup uses the Python reference for that input. The worker comparison uses the single-threaded Zig batch as its baseline.

| Case | µs per call | Peak Python bytes | Speedup |
|---|---:|---:|---:|
| Short ASCII / Python | 0.348 | 182 | — |
| Short ASCII / Zig | 0.019 | 0 | 18.59x |
| Latin / Python | 0.305 | 181 | — |
| Latin / Zig | 0.034 | 53 | 9.01x |
| Short Chinese / Python | 0.304 | 264 | — |
| Short Chinese / Zig | 0.031 | 58 | 9.71x |
| Mixed / Python | 0.919 | 712 | — |
| Mixed / Zig | 0.052 | 73 | 17.79x |
| 64 KiB ASCII / Python | 1435.354 | 628,009 | — |
| 64 KiB ASCII / Zig | 0.019 | 0 | 74305.98x |
| 64 KiB ASCII + é / Python | 1508.509 | 628,010 | — |
| 64 KiB ASCII + é / Zig | 1.799 | 65,578 | 838.56x |
| 16,384 Chinese characters / Python | 667.098 | 210,437 | — |
| 16,384 Chinese characters / Zig | 21.328 | 73,769 | 31.28x |
| 16,384 mixed characters / Python | 511.349 | 159,603 | — |
| 16,384 mixed characters / Zig | 26.562 | 22,795 | 19.25x |
| 3,000 strings / Python | 464.718 | 137,552 | — |
| 3,000 strings / Zig loop | 48.575 | 83,032 | 9.57x |
| 3,000 strings / Zig batch | 31.399 | 81,000 | 14.80x |
| 3,000 strings / lazy iterator | 32.560 | 83,136 | 14.27x |
| 3,000 strings / chunks | 37.454 | 18,769 | — |
| Output length | 0.922 | 108 | — |
| Bytes | 2.856 | 5,233 | — |
| Writable buffer | 2.773 | 108 | — |
| Character lookup | 0.282 | 125 | — |
| Replacement policy | 9.666 | 5,815 | — |
| Normalization | 7.013 | 6,322 | — |
| Offset map | 13.084 | 34,905 | — |
| Slug | 0.589 | 158 | — |
| Custom dictionary | 16.811 | 2,089 | — |
| 64 × 65,536 characters / 1 worker | 6619.412 | 10,488,896 | — |
| 64 × 65,536 characters / 4 workers | 2219.895 | 10,522,548 | 2.98x |
