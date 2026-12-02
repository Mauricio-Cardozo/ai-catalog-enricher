from pathlib import Path

import pandas as pd
import pytest

import enrich

SAMPLE = Path(__file__).resolve().parent.parent / "sample_data" / "productos.csv"


def test_clean_fixes_spacing_case_and_trailing_punctuation():
    df = pd.DataFrame({"Name": ["  cepillo   AUTO. quita pelos.  ", "bebedero tipo fuente;"]})
    out = enrich.clean(df)
    assert out["name"].tolist() == ["Cepillo Auto. Quita Pelos", "Bebedero Tipo Fuente"]


def test_dedup_removes_real_duplicates_and_keeps_variants():
    names = [
        "GUANTE QUITA PELOS MASCOTAS",
        "guante quita pelos mascotas",
        "Collar Perro Talle S",
        "Collar Perro Talle M",
        "Comedero 5L",
        "Comedero 10L",
        "COMEDERO AUTOMATICO 5L",
        "comedero automatico 5 litros",
    ]
    out = enrich.clean(pd.DataFrame({"name": names}))
    assert out["name"].tolist() == [
        "Guante Quita Pelos Mascotas",
        "Collar Perro Talle S",
        "Collar Perro Talle M",
        "Comedero 5L",
        "Comedero 10L",
        "Comedero Automatico 5L",
    ]


@pytest.mark.parametrize("lang", ["en", "es"])
def test_templates_without_ai(lang):
    df = pd.DataFrame({"name": ["A", "B"], "category": ["Perros", "Unknown"], "description": ["", ""]})
    out = enrich.generate_descriptions(df, use_ai=False, lang=lang)
    templates = enrich.TEMPLATES_BY_LANG[lang]
    assert out["description"].iloc[0] == templates["perros"].format(name="A")
    assert out["description"].iloc[1] == templates["default"].format(name="B")


def test_english_categories():
    assert enrich._template_desc("X", "Dogs", "en") == enrich.TEMPLATES_EN["dogs"].format(name="X")
    assert enrich._template_desc("X", "Electronics", "en") == enrich.TEMPLATES_EN["electronics"].format(name="X")


def test_existing_description_is_untouched():
    df = pd.DataFrame({"name": ["A"], "description": ["Keep me"]})
    assert enrich.generate_descriptions(df, use_ai=False)["description"].iloc[0] == "Keep me"


def test_no_nan_strings_in_output(tmp_path):
    out_path = tmp_path / "out.csv"
    enrich.main([str(SAMPLE), "-o", str(out_path)])
    out = pd.read_csv(out_path, dtype=str, keep_default_na=False)
    assert not (out == "nan").any().any()
    assert "Esta es una descripción existente que se conserva" in out["description"].tolist()
    assert (out["description"] != "").all()


def test_ai_failure_falls_back_to_template(capsys):
    class Boom:
        def __getattr__(self, name):
            raise RuntimeError("api down")

    desc = enrich._ai_desc("Dog Bed", "Dogs", Boom(), use_gemini=False, lang="en")
    assert desc == enrich.TEMPLATES_EN["dogs"].format(name="Dog Bed")
    assert "AI error" in capsys.readouterr().err


def test_missing_ai_library_falls_back(monkeypatch, capsys):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setitem(__import__("sys").modules, "openai", None)  # makes `import openai` raise ImportError
    df = pd.DataFrame({"name": ["A"], "category": ["Dogs"], "description": [""]})
    out = enrich.generate_descriptions(df, use_ai=True, lang="en")
    assert out["description"].iloc[0] == enrich.TEMPLATES_EN["dogs"].format(name="A")
    assert "Install openai (pip install openai)" in capsys.readouterr().out
