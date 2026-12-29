"""Stage 06, part 2: has the data changed, and has the model got worse? Fill the TODOs in order.

Check:  pytest 06_monitoring -x
Run:    python 06_monitoring/drift.py      (after traffic.py has filled data/prod_log.csv)

Data drift:  the inputs in production no longer look like the inputs the model learned from.
Model drift: the errors in production grew. Needs the true answer, which arrives later.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "04_serving"))
from serve import FEATURES  # noqa: E402

# Compare like with like: production is July to December 2012, so the reference is July to December
# 2011, seen in training. Against a different season, every temperature would look "drifted".
REFERENCE = ("2011-07-01", "2011-12-31")
# Only columns that can really drift. season, mnth and yr change by construction, so they are left out.
DRIFT_COLUMNS = ["temp", "atemp", "hum", "windspeed", "weathersit"]
# Typical MAE of the champion on normal traffic. Run traffic.py without drift, read the MAE by month
# below, and set this to your own number: a baseline is something you measure when things are fine.
BASELINE_MAE = 55.0
RAW = ROOT / "data" / "hour.csv"
PROD_LOG = ROOT / "data" / "prod_log.csv"


def psi(reference: pd.Series, current: pd.Series, bins: int = 10) -> float:
    """Population Stability Index: how far the `current` values moved from the `reference` ones.

    1. Cut the reference into `bins` pieces of equal size:
         edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
       (np.unique drops repeated edges, which happen for columns with few distinct values.)
    2. Share of each sample per piece. Clip the current values into the outer edges first, so
       values beyond the reference range still land in the first or last piece:
         ref_share = np.histogram(reference, edges)[0] / len(reference)
         cur_share = np.histogram(np.clip(current, edges[0], edges[-1]), edges)[0] / len(current)
    3. Replace any share below 1e-4 by 1e-4 (np.clip), so the logarithm is defined.
    4. Return float(np.sum((cur_share - ref_share) * np.log(cur_share / ref_share))).

    Rule of thumb: below 0.1 stable, 0.1 to 0.25 some shift, above 0.25 a real shift.
    """
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    ref_share = np.histogram(reference, edges)[0] / len(reference)
    cur_share = np.histogram(np.clip(current, edges[0], edges[-1]), edges)[0] / len(current)
    ref_share = np.clip(ref_share, 1e-4, None)
    cur_share = np.clip(cur_share, 1e-4, None)
    return float(np.sum((cur_share - ref_share) * np.log(cur_share / ref_share)))


def drifted_columns(
    reference: pd.DataFrame, current: pd.DataFrame, columns: list[str], threshold: float = 0.25
) -> list[str]:
    """The names in `columns` whose PSI between the two frames is above `threshold`, in order."""
    return [c for c in columns if psi(reference[c], current[c]) > threshold]


def mae_by_month(log: pd.DataFrame) -> pd.Series:
    """Mean absolute error of `prediction` against `actual`, per calendar month of `dteday`.

    `log` has the columns dteday (datetime), actual and prediction. The index of the result is the
    month (use log["dteday"].dt.to_period("M")). Sorted by month.
    """
    error = (log["prediction"] - log["actual"]).abs()
    return error.groupby(log["dteday"].dt.to_period("M")).mean().sort_index()


def bad_months(mae: pd.Series, baseline: float, factor: float = 1.5) -> list[str]:
    """The months, as text like "2012-09", whose MAE is more than `factor` times the baseline."""
    return [str(month) for month, value in mae.items() if value > factor * baseline]


def main() -> None:
    raw = pd.read_csv(RAW, parse_dates=["dteday"])
    reference = raw[(raw["dteday"] >= REFERENCE[0]) & (raw["dteday"] <= REFERENCE[1])]
    log = pd.read_csv(PROD_LOG, parse_dates=["dteday"])

    print(f"reference rows {len(reference)}, production rows {len(log)}\n")
    print("data drift (PSI per feature)")
    for column in DRIFT_COLUMNS:
        value = psi(reference[column], log[column])
        flag = "  <-- shifted" if value > 0.25 else ""
        print(f"  {column:11s} {value:6.3f}{flag}")
    print(f"drifted: {drifted_columns(reference, log, DRIFT_COLUMNS)}\n")

    mae = mae_by_month(log)
    print("model error by month")
    print(mae.round(1).to_string())
    print(f"baseline {BASELINE_MAE}, months over 1.5x baseline: {bad_months(mae, BASELINE_MAE)}")


if __name__ == "__main__":
    main()
