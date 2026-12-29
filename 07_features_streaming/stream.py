"""Stage 07, part 2: build the same feature from a stream of events. Fill the TODOs in order.

Check:  pytest 07_features_streaming -x
Run:    python 07_features_streaming/stream.py produce    (Kafka must be up: docker-compose up -d)
        python 07_features_streaming/stream.py consume    (after features.py has run once)
"""

import argparse
import json

import pandas as pd
from kafka import KafkaConsumer, KafkaProducer

import features as ft

BOOTSTRAP = "localhost:9092"
TOPIC = "rentals"
DAY = "2012-12-31"


def to_events(df: pd.DataFrame, day: str = DAY) -> list[dict]:
    """Turn one day of hourly totals back into single rental events.

    For every row of `day`, make `cnt` events like {"ts": "2012-12-31T08:23:00+00:00"}: the hour
    of the row, and minute i % 60 for the i-th event. `pd.Timestamp(...).isoformat()` gives the text.
    """
    events = []
    for row in df[df["dteday"] == day].itertuples():
        hour = row.dteday.tz_localize("UTC") + pd.Timedelta(hours=row.hr)
        for i in range(row.cnt):
            events.append({"ts": (hour + pd.Timedelta(minutes=i % 60)).isoformat()})
    return events


def count_by_hour(messages: list[bytes]) -> dict[pd.Timestamp, int]:
    """Count events per hour. Each message is one event as JSON bytes.

    Read it with json.loads, and find its hour with pd.Timestamp(...).floor("h").
    """
    counts: dict[pd.Timestamp, int] = {}
    for message in messages:
        hour = pd.Timestamp(json.loads(message)["ts"]).floor("h")
        counts[hour] = counts.get(hour, 0) + 1
    return counts


def produce(events: list[dict], topic: str = TOPIC) -> None:
    """Send every event to the Kafka topic.

    producer = KafkaProducer(bootstrap_servers=BOOTSTRAP)
    producer.send(topic, value=<the event as JSON bytes>)   for each event
    producer.flush()                                        wait until all are delivered
    """
    producer = KafkaProducer(bootstrap_servers=BOOTSTRAP)
    for event in events:
        producer.send(topic, value=json.dumps(event).encode())
    producer.flush()


# Given: read every message not read yet. The group remembers how far it got (its "offset"),
# and the loop ends after 5 quiet seconds.
def consume(topic: str = TOPIC) -> list[bytes]:
    consumer = KafkaConsumer(
        topic,
        bootstrap_servers=BOOTSTRAP,
        group_id="feature-builder",
        auto_offset_reset="earliest",
        consumer_timeout_ms=5000,
    )
    messages = [record.value for record in consumer]
    consumer.close()
    return messages


def push_online(store, counts: dict[pd.Timestamp, int]) -> None:
    """Write the streamed counts to the online store.

    Make a DataFrame with one row per hour in `counts`: event_timestamp (the hour PLUS one hour,
    as in features.py), city_id 1, rentals_prev_hour (the count).
    Then store.write_to_online_store(ft.VIEW, frame).
    """
    rows = sorted(counts.items())  # oldest first, so the newest value is written last
    frame = pd.DataFrame(
        {
            "event_timestamp": [hour + pd.Timedelta(hours=1) for hour, _ in rows],
            "city_id": 1,
            "rentals_prev_hour": [count for _, count in rows],
        }
    )
    store.write_to_online_store(ft.VIEW, frame)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["produce", "consume"])
    action = parser.parse_args().action

    data = pd.read_csv(ft.DATA, parse_dates=["dteday"])
    if action == "produce":
        events = to_events(data)
        produce(events)
        print(f"sent {len(events)} rental events to '{TOPIC}'")
        return

    messages = consume()
    print(f"read {len(messages)} new messages")
    if not messages:
        return
    counts = count_by_hour(messages)
    store = ft.open_store(ft.FOLDER, ft.REDIS)
    push_online(store, counts)
    latest = max(counts) + pd.Timedelta(hours=1)
    batch = ft.hourly_features(data).set_index("event_timestamp")["rentals_prev_hour"]
    print(f"latest hour: from the stream {ft.online_value(store)}, from the batch file {batch.loc[latest]}")


if __name__ == "__main__":
    main()
