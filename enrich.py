#!/usr/bin/env python3
"""Clean a product catalog and write the descriptions that are missing."""

import argparse, os, re, sys, unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from io import StringIO
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------- columns

ALIASES = {
    "name": ["name", "product name", "title", "product title", "product", "item name", "item", "nombre", "producto", "titulo"],
    "description": ["description", "product description", "body html", "body", "long description", "descripcion"],
    "category": ["category", "product category", "type", "product type", "department", "categoria", "tipo", "rubro"],
    "sku": ["sku", "code", "item code", "product code", "item number", "codigo"],
    "price": ["price", "retail price", "unit price", "regular price", "precio"],
    "brand": ["brand", "vendor", "manufacturer", "marca"],
    "color": ["color", "colour"],
    "size": ["size", "talle", "talla", "medida"],
    "material": ["material", "fabric", "composition"],
    "capacity": ["capacity", "volume", "capacidad"],
    "dimensions": ["dimensions", "measurements", "dimensiones", "medidas"],
    "weight": ["weight", "peso"],
}
# Facts a description can mention, in this order
FACTS = ["color", "size", "material", "capacity", "dimensions", "weight"]
# Two rows with different values here are different products, whatever their names say
TELLS_APART = ["sku", "brand", *FACTS]


def _plain(text) -> str:
    text = unicodedata.normalize("NFKD", str(text).lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def find_columns(headers) -> dict[str, str]:
    """{field: header}, using the first alias that is present."""
    by_name = {}
    for header in headers:
        by_name.setdefault(re.sub(r"[^a-z0-9]+", " ", _plain(header)).strip(), header)
    found = {}
    for name, aliases in ALIASES.items():
        header = next((by_name[a] for a in aliases if a in by_name), None)
        if header is not None:
            found[name] = header
    return found


def load(path: str) -> pd.DataFrame:
    """Read a CSV or Excel file as text. Raises ValueError if it can't be used."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in (".csv", ".tsv"):
        raw = p.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
        first = text.lstrip().splitlines()[:1]
        if not first:
            raise ValueError("The file is empty")
        df = pd.read_csv(StringIO(text), sep=max(",;\t|", key=first[0].count), dtype=str, keep_default_na=False)
    elif suffix == ".xlsx":
        df = pd.read_excel(p, dtype=str, keep_default_na=False)
    else:
        raise ValueError("Unsupported format. Use CSV, TSV or XLSX")
    df.columns = [str(c).strip() for c in df.columns]
    df = df.fillna("").astype(str).apply(lambda column: column.str.strip())
    # Index = position in the file, so every message can name the row
    df = df[(df != "").any(axis=1)]
    return df.loc[:, [not (c.startswith("Unnamed:") and (df[c] == "").all()) for c in df.columns]]


# ------------------------------------------------------------------ names

UPPER = {
    "usb", "led", "hdmi", "tv", "lcd", "pc", "uv", "rgb", "bpa", "gps", "nfc", "ssd", "hd", "uhd", "ac", "dc",
    "diy", "pvc", "xs", "xl", "xxl", "xxxl", "ii", "iii", "iv", "uk", "us", "eu",
}
SMALL = {
    "a", "an", "and", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with", "w/",
    "con", "de", "del", "el", "en", "la", "las", "los", "para", "por", "sin", "y",
}
UNITS = {u.lower(): u for u in ["ml", "cl", "L", "kg", "g", "mg", "lb", "oz", "cm", "mm", "m", "ft", "in", "W", "kW", "V", "mAh", "GB", "TB", "MB", "Hz"]}


def _word(word: str, shouting: bool) -> str:
    low = word.lower()
    if low in UPPER:
        return word.upper()
    quantity = re.fullmatch(r"(\d+(?:[.,]\d+)?)([a-z]+)", low)
    if quantity and quantity[2] in UNITS:
        return quantity[1] + UNITS[quantity[2]]
    shouted = word.isupper() and (shouting or (len(word) > 4 and word.isalpha()))
    if word.islower() or shouted:
        if any(c.isdigit() for c in word):
            return word.upper()  # model numbers: wh1000 -> WH1000
        if shouted and len(word) in (3, 4) and not re.search(r"[AEIOUYÁÉÍÓÚÜ]", word):
            return word  # JBL, TWS
        return low[:1].upper() + low[1:]
    return word  # iPhone, McCormick, or an acronym in a normal name


def clean_name(name: str) -> str:
    """Fix spacing and capitals. Words that already mix capitals, like iPhone, are kept."""
    name = re.sub(r"\s+", " ", str(name)).strip().rstrip(".,;:")
    shouting = name.isupper()
    words = []
    for i, word in enumerate(name.split(" ")):
        if i and word.lower() in SMALL and (word.islower() or shouting):
            words.append(word.lower())
        elif i and word.lower() in UNITS and words[-1][-1:].isdigit():
            words.append(UNITS[word.lower()])
        elif re.search(r"-\d{2,}", word) and (word.islower() or shouting):
            words.append(word.upper())  # model numbers: wh-1000xm4
        else:
            words.append("-".join(_word(part, shouting) for part in word.split("-")))
    return " ".join(words)


# ------------------------------------------------------------- duplicates

UNIT_WORDS = [
    (r"(?:litros?|liters?|litres?|lts?|l)", "l"),
    (r"(?:kilos?|kilograms?|kgs?)", "kg"),
    (r"(?:gramos|grams?|grs?|g)", "g"),
    (r"(?:milliliters?|ml)", "ml"),
    (r"(?:ounces?|oz)", "oz"),
    (r"(?:pounds?|lbs?)", "lb"),
    (r"(?:inch(?:es)?|in)", "in"),
]


def _tokens(name: str) -> list[str]:
    text = _plain(name)
    for words, unit in UNIT_WORDS:
        text = re.sub(rf"(\d)\s*{words}\b", rf"\g<1>{unit}", text)
    return sorted(re.findall(r"\d+(?:[.,]\d+)?[a-z]*|[^\W_]+", text))


def _same_word(a: str, b: str) -> bool:
    """Equal, or a typo or plural of a long word. Never for numbers or short words such as sizes."""
    if a == b:
        return True
    short, long = sorted((a, b), key=len)
    if len(short) == 4 and short.isalpha() and long == short + "s":
        return True
    if len(short) < 5 or any(c.isdigit() for c in a + b):
        return False
    return SequenceMatcher(None, a, b).ratio() >= 0.85


def same_name(a: str, b: str) -> bool:
    """Every word must have its match, so 'Bowl Red' and 'Bowl Blue' are different products."""
    ta, tb = _tokens(a), _tokens(b)
    return bool(ta) and len(ta) == len(tb) and all(map(_same_word, ta, tb))


def _find_duplicates(df: pd.DataFrame, columns: dict[str, str]):
    """({row: row it repeats}, {row: similar row with another price})."""
    apart = [columns[f] for f in TELLS_APART if f in columns]
    price = columns.get("price")
    rows = df.to_dict("index")
    words = {i: _tokens(row[columns["name"]]) for i, row in rows.items()}
    kept: dict[tuple, list[int]] = {}
    repeats, unsure = {}, {}
    for i, row in rows.items():
        tokens = words[i]
        if not tokens:
            continue
        # Only rows with the same initials are compared, so large catalogs stay fast
        group = kept.setdefault(tuple(t if t[0].isdigit() else t[0] for t in tokens), [])
        for j in group:
            other = rows[j]
            if not all(map(_same_word, tokens, words[j])):
                continue
            if any(row[c] and other[c] and _plain(row[c]) != _plain(other[c]) for c in apart):
                continue
            if price and row[price] and other[price] and _number(row[price]) != _number(other[price]):
                unsure[i] = j
                continue
            repeats[i] = j
            unsure.pop(i, None)
            break
        else:
            group.append(i)
    return repeats, unsure


def _number(text: str):
    digits = re.sub(r"[^\d.,]", "", text)
    if re.fullmatch(r"\d+[.,]\d{1,2}|\d+", digits):
        return float(digits.replace(",", "."))
    return digits or text


# ----------------------------------------------------------- descriptions

TEXT = {
    "en": {
        "by": " by {}", "from": ", from our {} range",
        "labels": {"color": "Color", "size": "Size", "material": "Material", "capacity": "Capacity",
                   "dimensions": "Dimensions", "weight": "Weight", "category": "Category", "brand": "Brand"},
    },
    "es": {
        "by": " de {}", "from": ", de nuestra línea {}",
        "labels": {"color": "Color", "size": "Medida", "material": "Material", "capacity": "Capacidad",
                   "dimensions": "Dimensiones", "weight": "Peso", "category": "Categoría", "brand": "Marca"},
    },
}

PROMPT = """Write a product description for an online store, in {language}, in 2 or 3 short sentences.
Use only the facts below. Do not add features, materials, sizes, numbers, guarantees or claims that are not there.
Reply with the description only, as plain text.

Product: {name}
{facts}"""

OPENAI_MODEL = "gpt-6-luna"
GEMINI_MODEL = "gemini-3.5-flash-lite"


def product_facts(row, columns: dict[str, str]) -> dict[str, str]:
    return {f: row[columns[f]] for f in ["brand", "category", *FACTS] if f in columns and row[columns[f]]}


def template_description(name: str, facts: dict[str, str], lang: str = "en") -> str:
    """Only what the catalog says: no invented benefits."""
    text = TEXT[lang]
    first = name
    if facts.get("brand") and _plain(facts["brand"]) not in _plain(name):
        first += text["by"].format(facts["brand"])
    if facts.get("category"):
        first += text["from"].format(facts["category"])
    details = [f"{text['labels'][f]}: {facts[f]}" for f in FACTS if facts.get(f)]
    return ". ".join([first, *details]) + "."


def ai_prompt(name: str, facts: dict[str, str], lang: str = "en") -> str:
    lines = "\n".join(f"{TEXT['en']['labels'][f]}: {value}" for f, value in facts.items())
    return PROMPT.format(language={"en": "English", "es": "Spanish"}[lang], name=name, facts=lines)


def invented_numbers(description: str, name: str, facts: dict[str, str]) -> set[str]:
    """Numbers in the text that the catalog doesn't have, such as a made-up size or warranty."""
    numbers = lambda text: {n.replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)?", text)}
    return numbers(description) - numbers(" ".join([name, *facts.values()]))


def make_writer():
    """prompt -> text, using whichever API key is set. Raises ValueError if AI can't be used."""
    try:
        if os.environ.get("GEMINI_API_KEY"):
            from google import genai

            client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
            model = os.environ.get("GEMINI_MODEL", GEMINI_MODEL)
            return lambda prompt: client.interactions.create(model=model, input=prompt).output_text
        if os.environ.get("OPENAI_API_KEY"):
            from openai import OpenAI

            client = OpenAI()
            model = os.environ.get("OPENAI_MODEL", OPENAI_MODEL)
            return lambda prompt: client.responses.create(model=model, input=prompt).output_text
    except ImportError:
        raise ValueError("the AI library is missing. Run: pip install -r requirements-ai.txt") from None
    raise ValueError("no API key found. Set OPENAI_API_KEY or GEMINI_API_KEY")


# --------------------------------------------------------------- all steps

@dataclass
class Result:
    table: pd.DataFrame  # keeps the row numbers of the input as index
    columns: dict[str, str]
    renamed: dict[int, str] = field(default_factory=dict)  # row -> name before
    removed: dict[int, int] = field(default_factory=dict)  # row -> row it repeats
    sources: dict[int, str] = field(default_factory=dict)  # row -> "kept", "template" or "ai"
    warnings: list[str] = field(default_factory=list)


def row_label(i: int) -> int:
    """Data row number, starting at 1."""
    return i + 1


def enrich(df: pd.DataFrame, lang: str = "en", writer=None) -> Result:
    columns = find_columns(df.columns)
    if "name" not in columns:
        raise ValueError("No product name column found. Use a header such as Name, Title or Product")
    df = df.copy()
    name = columns["name"]
    result = Result(df, columns)

    before = df[name].copy()
    df[name] = df[name].map(clean_name)
    result.renamed = {i: before[i] for i in df.index if before[i] != df.at[i, name]}

    result.removed, unsure = _find_duplicates(df, columns)
    for i, j in result.removed.items():  # what the kept row lacks may be in the repeated one
        for column in df.columns:
            if not df.at[j, column]:
                df.at[j, column] = df.at[i, column]
    for i, j in unsure.items():
        result.warnings.append(
            f"Rows {row_label(j)} and {row_label(i)} have the same name and different prices. Both were kept"
        )
    df = df.drop(index=list(result.removed))

    if "description" not in columns:
        columns["description"] = "description"
        df["description"] = ""
    description = columns["description"]

    pending = [i for i in df.index if not df.at[i, description] and df.at[i, name]]
    facts = {i: product_facts(df.loc[i], columns) for i in pending}
    written, failures = {}, Counter()
    if writer and pending:
        def write(i):
            try:
                return i, (writer(ai_prompt(df.at[i, name], facts[i], lang)) or "").strip(), None
            except Exception as e:  # one failed request must not lose the rest of the catalog
                return i, "", f"{type(e).__name__}: {e}".splitlines()[0][:160]

        with ThreadPoolExecutor(max_workers=4) as pool:
            for i, text, error in pool.map(write, pending):
                if error:
                    failures[error] += 1
                elif not text:
                    failures["the reply was empty"] += 1
                elif extra := invented_numbers(text, df.at[i, name], facts[i]):
                    failures[f"it added numbers that aren't in the catalog, such as {min(extra)}"] += 1
                else:
                    written[i] = text
    for reason, count in failures.most_common(3):
        result.warnings.append(f"AI text not used in {count} product{'s' * (count != 1)}: {reason}")

    for i in df.index:
        if i not in facts:
            if df.at[i, description]:
                result.sources[i] = "kept"
            continue
        result.sources[i] = "ai" if i in written else "template"
        df.at[i, description] = written.get(i) or template_description(df.at[i, name], facts[i], lang)

    nameless = [i for i in df.index if not df.at[i, name]]
    if nameless:
        rows = ", ".join(str(row_label(i)) for i in nameless[:5]) + ("…" if len(nameless) > 5 else "")
        result.warnings.append(f"No product name in row {rows}")
    result.table = df
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Clean a product catalog and write the missing descriptions")
    parser.add_argument("input", help="CSV, TSV or XLSX with product data")
    parser.add_argument("--ai", action="store_true", help="Write descriptions with AI (needs OPENAI_API_KEY or GEMINI_API_KEY)")
    parser.add_argument("--lang", choices=["en", "es"], default="en", help="Description language (default: en)")
    parser.add_argument("--output", "-o", help="Output CSV path (default: output/<input>_enriched.csv)")
    args = parser.parse_args(argv)

    writer = None
    try:
        df = load(args.input)
        if args.ai:
            try:
                writer = make_writer()
            except ValueError as e:
                print(f"Warning: AI not used, {e}", file=sys.stderr)
        result = enrich(df, args.lang, writer)
    except FileNotFoundError:
        sys.exit(f"File not found: {args.input}")
    except ValueError as e:
        sys.exit(str(e))

    out = Path(args.output) if args.output else Path("output") / f"{Path(args.input).stem}_enriched.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    result.table.to_csv(out, index=False)

    for i, j in result.removed.items():
        print(f"Removed row {row_label(i)}: repeats row {row_label(j)}")
    for warning in result.warnings:
        print(f"Warning: {warning}")
    count = Counter(result.sources.values())
    print(f"Names fixed: {len([i for i in result.renamed if i not in result.removed])}")
    print(f"Descriptions: {count['ai']} by AI, {count['template']} from catalog data, {count['kept']} already there")
    print(f"✓ {len(result.table)} of {len(df)} products → {out}")


if __name__ == "__main__":
    main()
