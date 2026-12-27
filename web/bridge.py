"""Runs enrich.py for the web demo, once per language, and returns what the page shows."""
import json

import enrich


def _view(df, lang: str) -> dict:
    result = enrich.enrich(df, lang)
    table = result.table
    return {
        "columns": list(table.columns),
        "name": result.columns["name"],
        "description": result.columns["description"],
        "rows": table.values.tolist(),
        "row_numbers": [enrich.row_label(i) for i in table.index],
        "renamed": [enrich.row_label(i) for i in result.renamed if i not in result.removed],
        "written": [enrich.row_label(i) for i, source in result.sources.items() if source != "kept"],
        "removed": {enrich.row_label(i): enrich.row_label(j) for i, j in result.removed.items()},
        "warnings": result.warnings,
        "csv": table.to_csv(index=False),
    }


def process(path: str, limit: int = 300) -> dict:
    """Clean a file. Raises ValueError with a readable message if it can't be read."""
    df = enrich.load(path)
    total = len(df)
    df = df.head(limit)
    return {
        "raw": {
            "columns": list(df.columns), "rows": df.values.tolist(),
            "row_numbers": [enrich.row_label(i) for i in df.index],
        },
        "views": {lang: _view(df, lang) for lang in enrich.TEXT},
        "total": total,
    }


def process_json(path: str) -> str:
    return json.dumps(process(path), ensure_ascii=False)
