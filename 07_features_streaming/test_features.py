"""Self-check for features.py and stream.py. Needs no containers: Feast uses local files here."""

import json

import pandas as pd
import pytest

import features as ft
import stream as st


def utc(text: str) -> pd.Timestamp:
    return pd.Timestamp(text, tz="UTC")


@pytest.fixture
def rows():
    """Three rentals hours on one day, with no row for hour 2."""
    return pd.DataFrame({"dteday": pd.to_datetime(["2012-12-31"] * 3), "hr": [0, 1, 3], "cnt": [5, 7, 2]})


@pytest.fixture
def store(rows, tmp_path):
    store = ft.open_store(tmp_path)
    ft.register(store, ft.hourly_features(rows), tmp_path)
    return store


def test_hourly_features(rows):
    out = ft.hourly_features(rows)
    assert list(out.columns) == ["event_timestamp", "city_id", "rentals_prev_hour"]
    assert out["event_timestamp"].iloc[0] == utc("2012-12-31 01:00")  # the count of 00:00
    assert list(out["rentals_prev_hour"]) == [5, 7, 0, 2]  # the missing hour counts 0


def test_feature_view(tmp_path):
    view = ft.feature_view(tmp_path / "x.parquet")
    assert view.name == ft.VIEW
    assert "rentals_prev_hour" in [field.name for field in view.schema]
    assert view.entities == ["city"]


def test_training_data_never_looks_ahead(store):
    out = ft.training_data(store, [utc("2012-12-31 02:30"), utc("2012-12-31 01:00")])
    assert list(out["rentals_prev_hour"]) == [5, 7]  # sorted by time; 02:30 gets the 02:00 value


def test_online_value(store):
    store.materialize(utc("2012-12-31 00:00"), utc("2013-01-01 00:00"))
    assert ft.online_value(store) == 2


def test_to_events(rows):
    events = st.to_events(rows, "2012-12-31")
    assert len(events) == 14
    assert pd.Timestamp(events[5]["ts"]) == utc("2012-12-31 01:00")
    assert pd.Timestamp(events[6]["ts"]) == utc("2012-12-31 01:01")


def test_count_by_hour():
    messages = [json.dumps({"ts": t}).encode() for t in
                ["2012-12-31T08:00:00+00:00", "2012-12-31T08:59:00+00:00", "2012-12-31T09:01:00+00:00"]]
    assert st.count_by_hour(messages) == {utc("2012-12-31 08:00"): 2, utc("2012-12-31 09:00"): 1}


def test_produce(monkeypatch):
    sent, flushed = [], []

    class FakeProducer:
        def __init__(self, **kwargs):
            pass

        def send(self, topic, value):
            sent.append((topic, json.loads(value)))

        def flush(self):
            flushed.append(True)

    monkeypatch.setattr(st, "KafkaProducer", FakeProducer)
    st.produce([{"ts": "a"}, {"ts": "b"}], "test-topic")
    assert sent == [("test-topic", {"ts": "a"}), ("test-topic", {"ts": "b"})]
    assert flushed


def test_push_online(store):
    st.push_online(store, {utc("2012-12-31 08:00"): 40, utc("2012-12-31 09:00"): 55})
    assert ft.online_value(store) == 55


@pytest.mark.skipif(not ft.DATA.exists(), reason="run 00_foundations/download_data.py first")
def test_real_data():
    raw = pd.read_csv(ft.DATA, parse_dates=["dteday"])
    out = ft.hourly_features(raw)
    assert len(out) == 17544
    assert (out["rentals_prev_hour"] > 0).sum() == 17379
    assert out["rentals_prev_hour"].sum() == raw["cnt"].sum()
