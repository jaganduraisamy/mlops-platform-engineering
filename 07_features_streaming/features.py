"""Stage 07, part 1: one feature, defined once, used for training and for serving. Fill the TODOs in order.

Check:  pytest 07_features_streaming -x
Run:    python 07_features_streaming/features.py     (Redis must be up: docker-compose up -d)

The feature: rentals_prev_hour, how many bikes were rented in the hour before.
"""

import sys
import warnings
from datetime import timedelta
from pathlib import Path

warnings.filterwarnings("ignore")  # Feast prints many deprecation warnings

import pandas as pd
from feast import Entity, FeatureStore, FeatureView, Field, FileSource, RepoConfig, ValueType
from feast.types import Int64

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data" / "hour.csv"
FOLDER = ROOT / "data" / "feast"  # Feast's files, not in Git
REDIS = {"type": "redis", "connection_string": "localhost:6379"}
VIEW = "rentals_hourly"
FEATURE = f"{VIEW}:rentals_prev_hour"

# Given: the thing a feature describes. There is one city, so city_id is always 1.
city = Entity(name="city", join_keys=["city_id"], value_type=ValueType.INT64)


def hourly_features(df: pd.DataFrame) -> pd.DataFrame:
    """One row for every hour: `event_timestamp`, `city_id` (1) and `rentals_prev_hour`.

    The value at 09:00 is the `cnt` of 08:00. An hour with no row in `df` had no rentals: count 0.
    `df` has `dteday` (datetime), `hr` and `cnt`.

    1. Build each row's timestamp: dteday plus hr hours, then `.dt.tz_localize("UTC")`.
    2. Make a Series of `cnt` indexed by it, then `.reindex(pd.date_range(first, last, freq="h"), fill_value=0)`.
    3. Move the index one hour later: the count of 08:00 is what is known at 09:00.
    """
    ts = (df["dteday"] + pd.to_timedelta(df["hr"], unit="h")).dt.tz_localize("UTC")
    counts = pd.Series(df["cnt"].to_numpy(), index=ts)
    counts = counts.reindex(pd.date_range(ts.min(), ts.max(), freq="h"), fill_value=0)
    return pd.DataFrame(
        {
            "event_timestamp": counts.index + pd.Timedelta(hours=1),  # known one hour later
            "city_id": 1,
            "rentals_prev_hour": counts.to_numpy(),
        }
    )


def feature_view(path: Path) -> FeatureView:
    """Describe the feature to Feast. Return a FeatureView with:

    name=VIEW, entities=[city], ttl=timedelta(days=1) (older values count as missing),
    schema=[Field(name="rentals_prev_hour", dtype=Int64)],
    source=FileSource(path=str(path), timestamp_field="event_timestamp")
    """
    return FeatureView(
        name=VIEW,
        entities=[city],
        ttl=timedelta(days=1),
        schema=[Field(name="rentals_prev_hour", dtype=Int64)],
        source=FileSource(path=str(path), timestamp_field="event_timestamp"),
    )


# Given: a feature store whose files live in `folder`. `online` says where fresh values are kept.
def open_store(folder: Path, online: dict | None = None) -> FeatureStore:
    folder.mkdir(parents=True, exist_ok=True)
    config = RepoConfig(
        project="bike",
        registry=str(folder / "registry.db"),
        provider="local",
        online_store=online or {"type": "sqlite", "path": str(folder / "online.db")},
        offline_store={"type": "file"},
        entity_key_serialization_version=3,
    )
    return FeatureStore(config=config)


# Given: save the history as a file and register the definitions (what `feast apply` does).
def register(store: FeatureStore, features: pd.DataFrame, folder: Path) -> None:
    path = folder / "rentals.parquet"
    features.to_parquet(path, index=False)
    store.apply([city, feature_view(path)])


def training_data(store: FeatureStore, times: list[pd.Timestamp]) -> pd.DataFrame:
    """The feature as it was known at each of `times`, sorted by time (the offline store).

    Call store.get_historical_features(entity_df=..., features=[FEATURE]).to_df(), where
    entity_df has the columns city_id (1) and event_timestamp. Feast picks, for every row, the
    latest value at or before that time, never a later one. This is a "point-in-time join".
    """
    entity_df = pd.DataFrame({"city_id": 1, "event_timestamp": times})
    result = store.get_historical_features(entity_df=entity_df, features=[FEATURE]).to_df()
    return result.sort_values("event_timestamp").reset_index(drop=True)


def online_value(store: FeatureStore) -> int:
    """The latest value, as a live API would read it (the online store).

    store.get_online_features(features=[FEATURE], entity_rows=[{"city_id": 1}]).to_dict()
    gives {"city_id": [1], "rentals_prev_hour": [value]}.
    """
    answer = store.get_online_features(features=[FEATURE], entity_rows=[{"city_id": 1}]).to_dict()
    return int(answer["rentals_prev_hour"][0])


def main() -> None:
    features = hourly_features(pd.read_csv(DATA, parse_dates=["dteday"]))
    nonzero = features[features["rentals_prev_hour"] > 0]
    print(f"feature rows {len(features)}, rows above 0: {len(nonzero)}, sum {nonzero['rentals_prev_hour'].sum()}")

    store = open_store(FOLDER, REDIS)
    register(store, features, FOLDER)

    times = [pd.Timestamp("2012-07-02 08:00", tz="UTC"), pd.Timestamp("2012-07-02 17:30", tz="UTC")]
    print("\nfor training (history):")
    print(training_data(store, times).to_string(index=False))

    store.materialize(features["event_timestamp"].min(), features["event_timestamp"].max())
    print(f"\nfor serving (latest value, from Redis): {online_value(store)}")


if __name__ == "__main__":
    sys.exit(main())
