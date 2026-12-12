"""Self-check for clean.py and validate.py. Small made-up rows, except the last two tests."""

import pandas as pd
import pytest

import clean as cl
import validate as va


@pytest.fixture
def rows():
    """Four good hours: every rule passes."""
    return pd.DataFrame(
        {
            "dteday": pd.to_datetime(["2012-03-04"] * 4),
            "hr": [0, 1, 2, 3],
            "weathersit": [1, 1, 2, 3],
            "temp": [0.5] * 4,
            "hum": [0.5] * 4,
            "casual": [4] * 4,
            "registered": [6] * 4,
            "cnt": [10] * 4,
        }
    )


def test_add_timestamp(rows):
    out = cl.add_timestamp(rows)
    assert out["timestamp"].iloc[2] == pd.Timestamp("2012-03-04 02:00")
    assert "timestamp" not in rows.columns  # the input is left alone


def test_find_missing_hours(rows):
    out = cl.add_timestamp(rows.iloc[[0, 1, 3]])  # no row for hour 2
    assert list(cl.find_missing_hours(out)) == [pd.Timestamp("2012-03-04 02:00")]
    assert len(cl.find_missing_hours(cl.add_timestamp(rows))) == 0


def test_clean(rows):
    messy = pd.concat([rows.iloc[[3, 1, 0]], rows.iloc[[1]]])  # out of order, hour 1 twice
    out = cl.clean(messy)
    assert list(out["hr"]) == [0, 1, 3]
    assert list(out.index) == [0, 1, 2]


def test_write_clean(rows, tmp_path):
    path = cl.write_clean(cl.clean(rows), tmp_path / "new_folder" / "hour.csv")
    assert path == tmp_path / "new_folder" / "hour.csv"
    saved = pd.read_csv(path)
    assert len(saved) == 4
    assert "Unnamed: 0" not in saved.columns  # no row numbers saved


def test_good_data_has_no_failures(rows):
    assert va.failures(rows) == []


def test_expectations_cover_the_columns():
    columns = {e.column for e in va.expectations()}
    assert columns == {"hr", "weathersit", "cnt", "temp", "hum", "cnt_gap"}
    assert len(va.expectations()) == 7


@pytest.mark.parametrize(
    "column, bad_value, expected_column",
    [
        ("hr", 25, "hr"),
        ("weathersit", 9, "weathersit"),
        ("cnt", None, "cnt"),
        ("temp", 1.5, "temp"),
        ("hum", -0.2, "hum"),
        ("registered", 99, "cnt_gap"),  # cnt no longer equals casual + registered
    ],
)
def test_bad_data_is_caught(rows, column, bad_value, expected_column):
    rows = rows.astype({column: "float64"}) if bad_value is None else rows
    rows.loc[0, column] = bad_value
    found = [f.split(":")[1] for f in va.failures(rows)]
    assert expected_column in found


def test_negative_count_is_caught(rows):
    rows.loc[0, ["cnt", "casual", "registered"]] = [-1, -1, 0]  # sum still matches
    assert va.failures(rows) == ["expect_column_values_to_be_between:cnt"]


@pytest.mark.skipif(not cl.RAW.exists(), reason="run 00_foundations/download_data.py first")
def test_real_data_cleans_and_passes():
    df = cl.clean(pd.read_csv(cl.RAW, parse_dates=["dteday"]))
    assert len(df) == 17379
    assert len(cl.find_missing_hours(df)) == 165
    assert va.failures(df) == []


@pytest.mark.skipif(not cl.RAW.exists(), reason="run 00_foundations/download_data.py first")
def test_real_data_with_one_bad_hour_fails():
    df = cl.clean(pd.read_csv(cl.RAW, parse_dates=["dteday"]))
    df.loc[100, "hr"] = 25
    assert va.failures(df) == ["expect_column_values_to_be_between:hr"]
