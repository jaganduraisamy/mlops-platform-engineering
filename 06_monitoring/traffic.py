"""Stage 06: pretend to be production. Given, no TODOs.

Sends real hours from the data to the API one by one, and keeps what happened (inputs, prediction,
true answer) in data/prod_log.csv. A real system collects the true answers later.

  python 06_monitoring/traffic.py                         normal traffic, summer to winter 2012
  python 06_monitoring/traffic.py --shift-temp 0.3        the sensor reads 0.3 too high (data drift)
  python 06_monitoring/traffic.py --bad-share 0.2         20% of requests are invalid (client errors)
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "04_serving"))
from serve import FEATURES  # noqa: E402


def post(url: str, body: dict) -> tuple[int, dict]:
    request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, {}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--n", type=int, default=500)
    parser.add_argument("--start", default="2012-07-01")
    parser.add_argument("--end", default="2012-12-31")
    parser.add_argument("--shift-temp", type=float, default=0.0)
    parser.add_argument("--bad-share", type=float, default=0.0)
    parser.add_argument("--delay", type=float, default=0.02, help="seconds between requests")
    args = parser.parse_args()

    raw = pd.read_csv(ROOT / "data" / "hour.csv", parse_dates=["dteday"])
    rows = raw[(raw["dteday"] >= args.start) & (raw["dteday"] <= args.end)]
    rows = rows.sample(min(args.n, len(rows)), random_state=0).sort_values(["dteday", "hr"])

    kept, codes = [], {}
    for i, row in enumerate(rows.to_dict("records")):  # plain Python values, ready for JSON
        body = {name: row[name] for name in FEATURES}
        body["temp"] = min(1.0, body["temp"] + args.shift_temp)
        body["atemp"] = min(1.0, body["atemp"] + args.shift_temp)
        if args.bad_share and i % round(1 / args.bad_share) == 0:
            body["hr"] = 25  # impossible hour: the API must refuse it
        code, answer = post(f"{args.url}/predict", body)
        codes[code] = codes.get(code, 0) + 1
        if code == 200:
            kept.append({"dteday": row["dteday"], **body, "actual": row["cnt"], "prediction": answer["prediction"]})
        time.sleep(args.delay)

    out = ROOT / "data" / "prod_log.csv"
    pd.DataFrame(kept).to_csv(out, index=False)
    print(f"sent {len(rows)} requests, status codes {codes}; saved {len(kept)} rows to {out}")


if __name__ == "__main__":
    main()
