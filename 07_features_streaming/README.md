# 07: Features and streams

One feature, `rentals_prev_hour` (bikes rented in the hour before), built from a file and from a stream.

## The problem: training/serving skew

Training computes a feature from history. A live API has to compute it again, often in other code, from other data. If the two disagree, the model gets inputs that differ from what it learned, and nothing raises an error.

## Feature store (Feast)

A **feature store** holds one definition of a feature and serves it two ways:

| | Holds | Used for | Here |
|---|---|---|---|
| **Offline store** | all history | training | a Parquet file |
| **Online store** | latest value per entity | live predictions, fast | Redis |

| Feast word | Meaning | Here |
|---|---|---|
| Entity | what a feature describes | the city |
| Feature view | a named group of features and where they come from | `rentals_hourly` |
| Materialize | copy latest values from offline to online | before serving |

**Point-in-time correctness:** for a training row at 17:30, Feast takes the latest value known at 17:30, never a later one. Joining by hand, it is easy to leak the future.

## Streaming (Kafka)

A batch file is old by the time you read it. With a stream, each rental is an **event**.

```
producer -> topic "rentals" -> consumer group -> count per hour -> online store
```

- A **topic** is a durable log. Producers append, consumers read at their own pace.
- A **consumer group** remembers its **offset**: how far it has read.
- **Consumer lag** is how far behind it is. It is the main thing to alert on.

## Exercise

Run from the repo root. Colima must be running.

1. This stage has its own virtual environment, because Feast does not support pandas 3 yet:

```bash
python3.12 -m venv .venv-07 && source .venv-07/bin/activate && pip install -r 07_features_streaming/requirements.txt
```

2. Fill TODOs 1 to 4 in `features.py`, then TODOs 5 to 8 in `stream.py`. The tests need no containers:

```bash
pytest 07_features_streaming -x
```

3. Start Kafka and Redis:

```bash
docker-compose -f 07_features_streaming/compose.yaml up -d
```

4. Build the feature, read it for training and for serving:

```bash
python 07_features_streaming/features.py
```

5. Stream one day of rentals, then consume them:

```bash
python 07_features_streaming/stream.py produce
```

```bash
python 07_features_streaming/stream.py consume
```

The stream and the batch file must give the same number. Run `consume` again, then `produce` once and `consume` again, and explain what you see.

6. Watch the consumer group's offset and lag:

```bash
docker-compose -f 07_features_streaming/compose.yaml exec kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group feature-builder
```

7. Clean up:

```bash
docker-compose -f 07_features_streaming/compose.yaml down
```

```bash
deactivate
```

## Answer these before moving on

1. What is training/serving skew, and how does a feature store reduce it?
2. A training row is at 17:30. Why must it not use a value written at 18:00?
3. What happens to the counts if the same events are consumed twice? How would you guard against it?
4. An hour with no rentals produces no events. What does the online store hold for it, and why is that a problem?

## Not here

Kafka with several brokers, stream processors such as Flink, a shared Feast server, running any of this on Kubernetes (stage 09 covers Kubernetes).
