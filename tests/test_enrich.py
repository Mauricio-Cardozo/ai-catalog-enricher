from pathlib import Path

import pandas as pd
import pytest

import enrich

SAMPLE = Path(__file__).resolve().parent.parent / "sample_data" / "messy_catalog.csv"


def catalog(*rows, columns=("Name", "Price")):
    return pd.DataFrame(rows, columns=list(columns), dtype=str)


@pytest.mark.parametrize("raw, expected", [
    ("  cepillo   auto. quita pelos.  ", "Cepillo Auto. Quita Pelos"),
    ("men's usb-c cable 2M", "Men's USB-C Cable 2m"),
    ("SHAMPOO 500 ML", "Shampoo 500 ml"),
    ("SHAMPOO 500ML", "Shampoo 500ml"),
    ("iPhone 15 Pro case", "iPhone 15 Pro Case"),
    ("self-cleaning SLICKER brush", "Self-Cleaning Slicker Brush"),
    ("JBL SPEAKER WITH LED LIGHT", "JBL Speaker with LED Light"),
    ("sony wh-1000xm4", "Sony WH-1000XM4"),
    ("collar para perro talle xl", "Collar para Perro Talle XL"),
])
def test_clean_name(raw, expected):
    assert enrich.clean_name(raw) == expected


@pytest.mark.parametrize("a, b, same", [
    ("Comedero Automatico 5L", "comedero automático 5 litros", True),
    ("Pet Hair Glove", "PET HAIR GLOVES", True),
    ("Dog Bowl Red", "Dog Bowls Red", True),
    ("Strawberry Jam", "Strawbery Jam", True),
    ("Stainless Steel Dog Bowl Red", "Stainless Steel Dog Bowl Blue", False),
    ("Wireless Mouse", "Wireless Mouse Pad", False),
    ("Dog Collar S", "Dog Collar M", False),
    ("Feeder 5L", "Feeder 10L", False),
    ("Food 500 g", "Food 500 kg", False),
])
def test_same_name(a, b, same):
    assert enrich.same_name(a, b) is same


def test_other_color_or_sku_is_another_product():
    df = catalog(("Lamp", "9", "White", "1"), ("Lamp", "9", "Black", "2"), columns=("Name", "Price", "Color", "SKU"))
    assert enrich.enrich(df).removed == {}


def test_repeated_row_is_removed_and_fills_the_gaps():
    df = catalog(("Lamp", "9.00", ""), ("LAMP", "9", "A nice lamp"), columns=("Name", "Price", "Description"))
    result = enrich.enrich(df)
    assert result.removed == {1: 0}
    assert result.table["Description"].tolist() == ["A nice lamp"]


def test_same_name_with_another_price_is_kept_and_reported():
    result = enrich.enrich(catalog(("Lamp", "9"), ("Lamp", "12")))
    assert len(result.table) == 2 and "Rows 1 and 2" in result.warnings[0]


def test_headers_are_found_and_kept():
    df = catalog(("A1", "desk lamp", "Home"), columns=("Item Code", "Product Title", "Type"))
    table = enrich.enrich(df).table
    assert list(table.columns) == ["Item Code", "Product Title", "Type", "description"]
    assert table["description"].iloc[0] == "Desk Lamp, from our Home range."


def test_no_name_column_is_a_readable_error():
    with pytest.raises(ValueError, match="No product name column"):
        enrich.enrich(catalog(("1", "2"), columns=("A", "B")))


def test_template_says_only_what_the_catalog_has():
    facts = {"brand": "Acme", "category": "Pets", "color": "Red"}
    assert enrich.template_description("Bowl", facts) == "Bowl by Acme, from our Pets range. Color: Red."
    assert enrich.template_description("Bowl", facts, "es") == "Bowl de Acme, de nuestra línea Pets. Color: Red."
    assert enrich.template_description("Acme Bowl", {"brand": "ACME"}) == "Acme Bowl."


def test_existing_description_is_untouched():
    df = catalog(("A", "Keep me"), columns=("Name", "Description"))
    result = enrich.enrich(df, writer=lambda prompt: "New")
    assert result.table["Description"].iloc[0] == "Keep me" and result.sources == {0: "kept"}


def test_ai_gets_the_facts_and_its_text_is_used():
    prompts = []
    df = catalog(("dog bowl", "Red"), columns=("Name", "Color"))
    result = enrich.enrich(df, writer=lambda prompt: prompts.append(prompt) or " A red bowl. ")
    assert result.table["description"].iloc[0] == "A red bowl." and result.sources == {0: "ai"}
    assert "Product: Dog Bowl" in prompts[0] and "Color: Red" in prompts[0]


@pytest.mark.parametrize("reply, reason", [
    ("Comes with a 5-year warranty.", "added numbers"),
    ("", "empty"),
    (RuntimeError("api down"), "api down"),
])
def test_bad_ai_replies_fall_back_to_catalog_data(reply, reason):
    def writer(prompt):
        if isinstance(reply, Exception):
            raise reply
        return reply

    result = enrich.enrich(catalog(("Bowl 2L", "9")), writer=writer)
    assert result.table["description"].iloc[0] == "Bowl 2L." and result.sources == {0: "template"}
    assert reason in result.warnings[0]


def test_ai_without_key_or_library(monkeypatch, tmp_path, capsys):
    for key in ("GEMINI_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    enrich.main([str(SAMPLE), "--ai", "-o", str(tmp_path / "o.csv")])
    assert "no API key" in capsys.readouterr().err
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setitem(__import__("sys").modules, "openai", None)
    with pytest.raises(ValueError, match="requirements-ai.txt"):
        enrich.make_writer()


def test_reads_semicolons_and_old_encodings(tmp_path):
    path = tmp_path / "x.csv"
    path.write_bytes("Título;Precio\nLámpara;\"9,50\"\n;\nMesa;20\n".encode("cp1252"))
    df = enrich.load(str(path))
    assert df["Título"].tolist() == ["Lámpara", "Mesa"] and df.index.tolist() == [0, 2]


def test_sample(tmp_path, capsys):
    out = tmp_path / "out.csv"
    enrich.main([str(SAMPLE), "-o", str(out)])
    table = pd.read_csv(out, dtype=str, keep_default_na=False)
    assert len(table) == 9 and (table["Description"] != "").all()
    assert "Stainless Steel Dog Bowl Blue" in table["Product Title"].tolist()
    printed = capsys.readouterr().out
    assert "Removed row 4: repeats row 2" in printed and "Rows 10 and 11" in printed
