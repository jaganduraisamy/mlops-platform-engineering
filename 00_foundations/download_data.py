"""Download the UCI Bike Sharing hourly data into data/hour.csv. Given, no TODOs.

Data: Hadi Fanaee-T, UCI Machine Learning Repository, CC BY 4.0.
"""

import io
import urllib.request
import zipfile
from pathlib import Path

URL = "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip"
TARGET = Path(__file__).parents[1] / "data" / "hour.csv"


def main() -> None:
    with urllib.request.urlopen(URL, timeout=60) as response:
        archive = zipfile.ZipFile(io.BytesIO(response.read()))
    TARGET.parent.mkdir(exist_ok=True)
    TARGET.write_bytes(archive.read("hour.csv"))  # read one named file, never extract all
    print(f"saved {TARGET}")


if __name__ == "__main__":
    main()
