# Changelog

## [1.1.0] - 2026-12-02

### Fixed
- Fuzzy dedup no longer removes size or volume variants.
- Empty cells no longer turn into the text "nan".
- `--ai` falls back to templates when the provider library is missing.

### Added
- `--lang {en,es}` option (English by default) and optional `requirements-ai.txt`.
- Tests, CI workflow and MIT license.
