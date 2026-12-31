# Implementation milestones

## 2.0.1

Switched to [ZigForge](https://github.com/shaijing/zigforge), pinned to a Git commit in `pyproject.toml`. Use `uv build --wheel -Ctarget=...` to build a wheel for one target. Native editable installs and source archives use the same backend.

Version tags now trigger a GitHub Release with the tested wheels and source archive after all build jobs pass.

## 2.0.0

Lowered the minimum supported CPython version to 3.10. No additional runtime dependencies are required.

Grouped Python helpers into `emoji`, `unicode`, `normalize` and `clean`. Use `romanize` for language profiles and `Transliterator` for buffers, lookups and offsets. Character overrides and phrases now share the `dictionary` argument. Both processors expose `iter`, `batch` and `batches`. See the [migration table](docs/migration.md) for removed entry points.

Moved Unicode tables from compressed Python resources into the Zig extension. Character name lookup now uses the canonical Unicode 18.0 names on every supported interpreter. Python-specific aliases and named sequences are no longer accepted.

Added reusable `TextProcessor` pipelines with ordered batches, lazy iteration and optional language profiles. Added Mandarin pinyin, kana and Hangul romanization, Russian transliteration, Greek letter names and currency codes.

## 1.7.0

Added localized emoji and symbol names using CLDR in 13 locales.

## 1.6.0

Added extended grapheme segmentation, counting, slicing and terminal display width estimates.

## 1.5.0

Added Unicode 18.0 character properties, script detection, block lookup and script predicates.

## 1.4.0

Added selective text cleaning, category removal, punctuation conversion and whitespace handling.

## 1.3.0

Added Unicode names, code points, escapes and HTML entity conversion in both directions.

## 1.2.0

Added selective width, decimal, fraction, superscript, subscript, mathematical, unit, ligature, case and diacritic conversions.

## 1.1.0

Added reverse shortcode conversion, extraction, counting, recognition, modifier stripping and removal.

Added `demojize` and opt-in `emoji=True` support for Unicode Emoji 18.0 sequences. Default transliteration stays compatible with text-unidecode 1.3.

## 1.0.0

The public Python functions and class have type stubs, signature tests, and documented defaults. Cross-platform wheel builds and reference benchmarks are reproducible from the repository.

## 0.5.0

Added Unicode normalization, original-to-output character spans, and ASCII slug generation.

## 0.4.0

Added detached native computation, ordered parallel batches, and a compact deduplicated mapping table.

## 0.3.0

Added reusable translators with character overrides and longest-prefix phrase matching.

## 0.2.0

Added error policies, character lookup, length calculation, bytes, writable buffers, and lazy conversion.

## 0.1.0

Implemented text-unidecode 1.3 compatibility, SIMD ASCII prefix detection, and native batches.
