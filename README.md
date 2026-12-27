![tests](https://github.com/mauricio-cardozo/ai-catalog-enricher/actions/workflows/tests.yml/badge.svg)

# AI Catalog Enricher

**Fix product names, remove duplicates and write missing descriptions in one pass.**

Supplier catalogs arrive with shouted names, repeated products and empty descriptions. Fixing 500 products by hand takes hours. This tool cleans the file and fills in the descriptions, from your catalog data or with AI.

**[Try it in your browser](https://mauricio-cardozo.github.io/ai-catalog-enricher/)**: nothing to install, and your file is never uploaded. The demo doesn't use AI.

## Before → After

![A messy catalog and the same catalog after cleaning](screenshots/before-after.png)

## Quick start

```bash
pip install -r requirements.txt
python enrich.py sample_data/messy_catalog.csv
```

![Terminal output](screenshots/terminal-output.png)

| Option | Description |
|--------|-------------|
| `--lang {en,es}` | Language of the new descriptions (default `en`) |
| `--ai` | Write descriptions with OpenAI or Gemini |
| `-o, --output` | Output path (default `output/<input>_enriched.csv`) |

## What it does

| Step | What |
|------|------|
| **Finds the columns** | "Product Title", "Item Name" or "Producto" are recognized. Your columns keep their names |
| **Fixes names** | `STAINLESS STEEL BOWL` becomes `Stainless Steel Bowl`, while `iPhone`, `USB-C` and `500ml` stay right |
| **Removes duplicates** | Catches typos, plurals and `5L` / `5 liters`. Another size, color, model or SKU is another product. If only the price differs, both rows stay and you get a warning |
| **Writes descriptions** | Only where there is none. Existing ones are never changed |

Without AI, a description is built only from your columns: "Stainless Steel Dog Bowl Red, from our Pets range. Color: Red. Material: Stainless steel."

## AI mode

```bash
pip install -r requirements-ai.txt
export OPENAI_API_KEY=...      # or GEMINI_API_KEY; if both are set, Gemini is used
python enrich.py sample_data/messy_catalog.csv --ai
```

- The default models are `gpt-6-luna` and `gemini-3.5-flash-lite`. Set `OPENAI_MODEL` or `GEMINI_MODEL` to use another one.
- The AI gets only the facts in your catalog. Text with numbers that aren't there, such as a made-up size or warranty, is rejected.
- If a request fails, that product gets the description from catalog data and the run continues.
- Your provider charges for each request, and the text should be read before publishing.

## Running tests

```bash
pip install -r requirements-dev.txt && pytest
```

## License

MIT — see [LICENSE](LICENSE).

---

**Tech stack:** Python · pandas · OpenAI API · Gemini API · Pyodide (demo)
