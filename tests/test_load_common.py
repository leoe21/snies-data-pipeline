from pathlib import Path

import pandas as pd

from src.transformation import load_common


def test_infer_year_from_filename_20xx():
    assert load_common.infer_year_from_filename("2024_dataset.csv") == 2024
    assert load_common.infer_year_from_filename("no_year_dataset.csv") is None


def test_apply_min_year_filter_with_ano_column():
    df = pd.DataFrame({"ano": ["2013", "2014", "2020", "not-year"], "x": [1, 2, 3, 4]})
    out = load_common.apply_min_year_filter(df, min_year=2014)
    assert out["ano"].tolist() == ["2014", "2020"]


def test_apply_min_year_filter_without_ano_column():
    df = pd.DataFrame({"x": [1, 2]})
    out = load_common.apply_min_year_filter(df, min_year=2014)
    assert out.equals(df)


def test_quality_null_rates_expected_values():
    df = pd.DataFrame(
        {
            "a": [1, None, 3, None],
            "b": [None, None, None, None],
        }
    )
    out = load_common.quality_null_rates(df, ["a", "b", "c"])
    assert out["a"] == 0.5
    assert out["b"] == 1.0
    assert out["c"] == 1.0


def test_sha256_file(tmp_path: Path):
    p = tmp_path / "sample.txt"
    p.write_text("snies", encoding="utf-8")
    h1 = load_common.sha256_file(p)
    h2 = load_common.sha256_file(p)
    assert h1 == h2
    assert len(h1) == 64
