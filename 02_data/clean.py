"""Stage 02, part 1: clean the raw data (ETL). Fill the TODOs in order.

Check:  pytest 02_data -x
Run:    python 02_data/clean.py
"""

from pathlib import Path

import pandas as pd

RAW = Path(__file__).parents[1] / "data" / "hour.csv"
CLEAN = Path(__file__).parents[1] / "data" / "clean" / "hour.csv"


def add_timestamp(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of `df` with a `timestamp` column: the date `dteday` plus `hr` hours.

    Do not change `df` itself.
    """
    return df.assign(timestamp=df["dteday"] + pd.to_timedelta(df["hr"], unit="h"))


def find_missing_hours(df: pd.DataFrame) -> pd.DatetimeIndex:
    """Return the hours that have no row, between the first and last `timestamp` of `df`.

    `df` already has a `timestamp` column. `pd.date_range(start, end, freq="h")` lists every
    hour in a range, and `.difference(...)` on an index returns what the other index lacks.
    """
    every_hour = pd.date_range(df["timestamp"].min(), df["timestamp"].max(), freq="h")
    return every_hour.difference(pd.DatetimeIndex(df["timestamp"]))


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Add `timestamp`, keep only the first row of any repeated timestamp, sort by timestamp,
    and number the rows 0, 1, 2, ... again (`reset_index(drop=True)`).
    """
    df = add_timestamp(df)
    df = df.drop_duplicates(subset="timestamp", keep="first")
    return df.sort_values("timestamp").reset_index(drop=True)


def write_clean(df: pd.DataFrame, path: Path = CLEAN) -> Path:
    """Save `df` as CSV at `path` without the row numbers, creating the folder if needed.

    Return `path`.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return path


def main() -> None:
    raw = pd.read_csv(RAW, parse_dates=["dteday"])  # extract
    df = clean(raw)  # transform
    print(f"rows: raw {len(raw)}, clean {len(df)}")
    print(f"hours with no row: {len(find_missing_hours(df))}")
    print(f"saved {write_clean(df)}")  # load


if __name__ == "__main__":
    main()
