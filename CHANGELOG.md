# Changelog

## [2.0.0] - 2026-12-27

### Added
- Web demo that cleans a catalog in the browser, without AI.
- Product name, category, SKU and other columns are found under their usual headers, in English or Spanish.
- AI text with numbers that aren't in the catalog is rejected.
- Repeated names with different prices are kept and reported.

### Changed
- **BREAKING:** columns keep their original names.
- **BREAKING:** descriptions without AI use only catalog data, with no invented benefits.
- AI mode uses `gpt-6-luna` or `gemini-3.5-flash-lite`, because the previous models were retired or are about to be. Gemini now needs `google-genai`.

### Fixed
- Products that differ only in color, model or SKU are no longer removed as duplicates.
- Names such as "iPhone", "USB-C" or "Men's" are no longer broken.

## [1.1.0] - 2026-12-02

### Fixed
- Fuzzy dedup no longer removes size or volume variants.
- Empty cells no longer turn into the text "nan".
- `--ai` falls back to templates when the provider library is missing.

### Added
- `--lang {en,es}` option (English by default) and optional `requirements-ai.txt`.
- Tests, CI workflow and MIT license.
