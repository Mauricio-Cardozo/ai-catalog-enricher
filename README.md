![tests](https://github.com/mauricio-cardozo/ai-catalog-enricher/actions/workflows/tests.yml/badge.svg)

# AI Catalog Enricher

**Clean messy product data and generate descriptions — in one pass.**

Supplier catalogs arrive with inconsistent names, missing descriptions, duplicate entries, and weird formatting. Fixing it manually for 500+ products costs hours every week.

This tool takes raw product data, cleans it, deduplicates it, and generates descriptions where they're missing — all in a single command.

## Before → After

![AI Catalog Enricher](screenshots/before-after.png)

## Quick start

```bash
pip install -r requirements.txt

# Clean + generate descriptions (templates, no API key needed)
python enrich.py sample_data/productos.csv

# Descriptions in Spanish instead of English
python enrich.py sample_data/productos.csv --lang es

# With AI-generated descriptions (see "AI mode" below)
pip install -r requirements-ai.txt
export OPENAI_API_KEY=sk-...
python enrich.py sample_data/productos.csv --ai
```

| Option | Description |
|--------|-------------|
| `--lang {en,es}` | Language of the generated descriptions (default `en`) |
| `--ai` | Generate descriptions with OpenAI or Gemini instead of templates |
| `-o, --output` | Output path (default `output/<input>_enriched.csv`) |

## Example run

![Terminal output](screenshots/terminal-output.png)

## What it does

| Step | What |
|------|------|
| **Normalize** | Fix capitalization, spacing, special characters |
| **Deduplicate** | Catch near-duplicates with fuzzy matching, while keeping real variants (`Talle S` vs `Talle M`, `5L` vs `10L`) |
| **Generate descriptions** | Template mode (free) or AI mode (OpenAI/Gemini), in English or Spanish. Existing descriptions are never overwritten |
| **Export** | Clean CSV ready for Shopify, WooCommerce, or Mercado Libre |

## Why combined

Cleaning without descriptions leaves you with half the job done. Generating descriptions without cleaning means AI wastes tokens on garbage data. Together, they give you a store-ready catalog in one step.

## AI mode

The AI libraries are optional. Install them with:

```bash
pip install -r requirements-ai.txt
```

Then set one API key. If both are set, Gemini is used.

```bash
export OPENAI_API_KEY=sk-...    # OpenAI (gpt-4o-mini)
export GEMINI_API_KEY=...       # Gemini (gemini-2.0-flash)
python enrich.py sample_data/productos.csv --ai
```

If the library or the key is missing, or a request fails, the tool falls back to the built-in templates for the affected rows.

## Example: before → after

**Before** (excerpt of `sample_data/productos.csv`):

```csv
name,category,price,description
cepillo auto. quita pelos,Mascotas,8000,
GUANTE QUITA PELOS MASCOTAS,Mascotas,8540,
GUANTE QUITA PELOS MASCOTAS,Mascotas,8540,
Cama Perro Grande,Perros,15000,
COMEDERO AUTOMATICO 5L,Mascotas,22000,
comedero automatico 5 litros,Mascotas,22000,
```

```bash
python enrich.py sample_data/productos.csv
```

**After** (`output/productos_enriched.csv`: duplicates removed, names fixed, descriptions filled in):

```csv
name,category,price,description
Cepillo Auto. Quita Pelos,Mascotas,8000,Made for your pet. Cepillo Auto. Quita Pelos is designed for comfort and well-being. Order yours today!
Guante Quita Pelos Mascotas,Mascotas,8540,Made for your pet. Guante Quita Pelos Mascotas is designed for comfort and well-being. Order yours today!
Cama Perro Grande,Perros,15000,Perfect for your dog. Cama Perro Grande combines quality and function for everyday care. Order yours today!
Comedero Automatico 5L,Mascotas,22000,Made for your pet. Comedero Automatico 5L is designed for comfort and well-being. Order yours today!
```

Templates are available for the categories `pets`, `dogs`, `electronics` and `home` (and their Spanish equivalents); any other category uses a generic template.

---

**Tech stack:** Python · pandas · OpenAI API · Gemini API

## Running tests

```bash
pip install -r requirements-dev.txt && pytest
```

## License

MIT — see [LICENSE](LICENSE).
