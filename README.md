# AI Catalog Enricher

**Clean messy product data and generate descriptions — in one pass.**

Supplier catalogs arrive with inconsistent names, missing descriptions, duplicate entries, and weird formatting. Fixing it manually for 500+ products costs hours every week.

This tool takes raw product data, cleans it, deduplicates it, and generates descriptions where they're missing — all in a single command.

## Before → After

```
Input:
  "cepillo auto. quita pelos"  | no description
  "GUANTE QUITA PELOS MASCOTAS"  | no description
  "Cama Perro Grande"            | no description
  "Cama Perro Grande"            | (duplicate)

Output:
  "Cepillo Automático A Vapor Quita Pelos"  | "Eliminá los pelos de tus mascotas..."
  "Guante Quita Pelos Mascotas"             | "Protege tu hogar con este guante..."
  "Cama Perro Grande"                       | "Cómoda cama para perros grandes..."
```

## Quick start

```bash
pip install -r requirements.txt

# Clean + generate descriptions (templates, no API key needed)
python enrich.py sample_data/productos.csv

# With AI-generated descriptions
export OPENAI_API_KEY=sk-...
python enrich.py sample_data/productos.csv --ai
```

## What it does

| Step | What |
|------|------|
| **Normalize** | Fix capitalization, spacing, special characters |
| **Deduplicate** | Catch near-duplicates with fuzzy matching |
| **Generate descriptions** | Template mode (free) or AI mode (OpenAI/Gemini) |
| **Export** | Clean CSV ready for Shopify, WooCommerce, or Mercado Libre |

## Why combined

Cleaning without descriptions leaves you with half the job done. Generating descriptions without cleaning means AI wastes tokens on garbage data. Together, they give you a store-ready catalog in one step.

## AI mode

```bash
export OPENAI_API_KEY=sk-...
python enrich.py sample_data/productos.csv --ai --model openai
```

```bash
export GEMINI_API_KEY=...
python enrich.py sample_data/productos.csv --ai --model gemini
```

## Sample

```csv
name,category,price
cepillo auto. quita pelos,Mascotas,8000
GUANTE QUITA PELOS MASCOTAS,Mascotas,8540
Cama Perro Grande,Perros,15000
```

```bash
python enrich.py sample_data/productos.csv
→ output/productos_enriched.csv
```

---

**Tech stack:** Python · pandas · OpenAI API · Gemini API
