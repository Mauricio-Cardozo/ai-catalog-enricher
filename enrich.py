#!/usr/bin/env python3
import argparse, os, re, sys, unicodedata
from pathlib import Path
from difflib import SequenceMatcher

import pandas as pd

TEMPLATES = {
    "mascotas": "Ideal para tu mascota. {name} está diseñado para brindar comodidad y bienestar. ¡Compralo ahora!",
    "perros": "Perfecto para tu perro. {name} combina calidad y funcionalidad para el cuidado de tu mascota.",
    "electronica": "{name} — tecnología de punta al mejor precio. Aprovechá esta oferta única.",
    "hogar": "Transformá tu hogar con {name}. Práctico, funcional y al mejor precio.",
    "default": "{name} — calidad y buen precio. Ideal para vos.",
}


SIZE_TOKENS = {
    "xs", "s", "m", "l", "xl", "xxl", "xxxl",
    "chico", "chica", "mediano", "mediana", "grande", "small", "medium", "large",
}
UNIT_PATTERNS = [
    (r"(litros|litro|lts|lt|l)", "l"),
    (r"(kilos|kilo|kgs|kg)", "kg"),
    (r"(gramos|grs|gr|g)", "g"),
    (r"(ml)", "ml"),
]
NUMBER_RE = r"\d+(?:[.,]\d+)?"
# A number plus its (already normalized) unit, so "500g" and "500kg" differ
QUANTITY_RE = NUMBER_RE + r"(?:ml|kg|l|g)?"


def _normalize_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s).lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    for pattern, unit in UNIT_PATTERNS:
        s = re.sub(rf"({NUMBER_RE})\s*{pattern}\b", rf"\g<1>{unit}", s)
    return re.sub(r"\s+", " ", s).strip()


def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def _sizes(s: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", s) if t in SIZE_TOKENS}


def _is_duplicate(a: str, b: str) -> bool:
    """True only if the names are near-identical AND share the same numbers and sizes."""
    na, nb = _normalize_name(a), _normalize_name(b)
    if _similar(na, nb) <= 0.85:
        return False
    if set(re.findall(QUANTITY_RE, na)) != set(re.findall(QUANTITY_RE, nb)):
        return False
    return _sizes(na) == _sizes(nb)


def load(path: str) -> pd.DataFrame:
    p = Path(path)
    if p.suffix == ".csv":
        return pd.read_csv(p, dtype=str)
    elif p.suffix in (".xls", ".xlsx"):
        return pd.read_excel(p, dtype=str)
    else:
        sys.exit("Unsupported format. Use CSV or Excel.")


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna(how="all").dropna(axis=1, how="all").copy()
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    df = df.fillna("")

    # Normalize text columns
    for col in df.columns:
        df[col] = df[col].astype(str).str.strip()

    # Clean name column
    name_col = "name" if "name" in df.columns else None
    if name_col:
        df[name_col] = df[name_col].apply(
            lambda x: re.sub(r"\s+", " ", x).title().rstrip(".,;:")
        )

    # Fuzzy dedup on name
    if name_col:
        seen, keep = [], []
        for n in df[name_col]:
            dup = any(_is_duplicate(n, s) for s in seen)
            keep.append(not dup)
            if not dup:
                seen.append(n)
        df = df[keep].reset_index(drop=True)

    return df


def _template_desc(name: str, category: str) -> str:
    tmpl = TEMPLATES.get(category.lower().strip(), TEMPLATES["default"])
    return tmpl.format(name=name)


def _ai_desc(name: str, category: str, client, use_gemini: bool) -> str:
    prompt = (
        f"Generá una descripción corta de producto para e-commerce en español "
        f"(máx 3 oraciones) para: '{name}'."
        f"{' Categoría: ' + category if category else ''}"
        f" Incluí beneficios y llamada a la acción."
    )
    try:
        if use_gemini:
            return client.generate_content(prompt).text.strip()
        return client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=120,
        ).choices[0].message.content.strip()
    except Exception as e:
        print(f"  AI error: {e}", file=sys.stderr)
        return _template_desc(name, category)


def generate_descriptions(df: pd.DataFrame, use_ai: bool) -> pd.DataFrame:
    name_col = "name" if "name" in df.columns else df.columns[0]
    cat_col = "category" if "category" in df.columns else None

    if "description" not in df.columns:
        df["description"] = ""

    client, use_gemini = None, False
    if use_ai:
        try:
            if "GEMINI_API_KEY" in os.environ:
                import google.generativeai as genai
                genai.configure(api_key=os.environ["GEMINI_API_KEY"])
                client = genai.GenerativeModel("gemini-2.0-flash")
                use_gemini = True
            elif "OPENAI_API_KEY" in os.environ:
                from openai import OpenAI
                client = OpenAI()
            else:
                print("No API key found. Falling back to templates.")
                use_ai = False
        except ImportError:
            print(
                "Install openai (pip install openai) or google-generativeai "
                "(pip install google-generativeai), or use: pip install -r requirements-ai.txt. "
                "Falling back to templates."
            )
            use_ai = False

    descs = []
    for _, row in df.iterrows():
        name = str(row[name_col])
        cat = str(row[cat_col]) if cat_col else ""
        existing = str(row.get("description", ""))
        if existing.strip():
            descs.append(existing)
        elif use_ai:
            descs.append(_ai_desc(name, cat, client, use_gemini))
        else:
            descs.append(_template_desc(name, cat))

    df["description"] = descs
    return df


def main():
    parser = argparse.ArgumentParser(description="Clean catalog data and generate descriptions")
    parser.add_argument("input", help="CSV/Excel with product data")
    parser.add_argument("--ai", action="store_true", help="Use AI for descriptions")
    parser.add_argument("--output", "-o", default=None)
    args = parser.parse_args()

    df = load(args.input)
    print(f"Loaded: {len(df)} rows")

    df = clean(df)
    print(f"After cleaning: {len(df)} rows")

    df = generate_descriptions(df, args.ai)

    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    out = Path(args.output) if args.output else output_dir / f"{Path(args.input).stem}_enriched.csv"
    df.to_csv(out, index=False)
    print(f"Output: {out}")


if __name__ == "__main__":
    main()
