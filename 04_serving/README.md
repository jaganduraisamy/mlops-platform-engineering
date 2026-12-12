# 04: Serving

A registered model helps nobody until something answers requests with it. This stage puts the stage 03 champion behind an HTTP API, packs it in a container, and loads it with traffic to see what breaks first.

## Online vs batch

| | Online | Batch |
|---|---|---|
| Who asks | an app, one request at a time | a scheduled job, a whole file |
| Answer needed in | milliseconds | minutes or hours |
| Here | `POST /predict` | `batch_predict` (TODO 6) |
| Cost shape | always-on server, sized for peak traffic | pay while the job runs |

Use online only when someone is waiting for the answer. Demand forecasts for tomorrow can be computed by a nightly batch job, which is simpler and cheaper to run. Both use the same model.

## The API

[FastAPI](https://fastapi.tiangolo.com) turns Python functions into HTTP routes, and [uvicorn](https://www.uvicorn.org) is the server that runs it.

| Route | Purpose |
|---|---|
| `GET /health` | is the process up (given) |
| `GET /model` | which version is answering (given) |
| `POST /predict` | one hour in, a prediction and the model version out |
| `POST /reload` | load the model again without restarting |

Three habits worth keeping:

- **Validate the input.** The `Hour` class rejects `hr=25` with a 422 before the model sees it. This is stage 02 at the API door.
- **Return the model version** with every prediction. When a number looks wrong, you need to know which model said it.
- **Load the model once, at startup**, not on every request. Loading takes far longer than predicting.

## Version upgrades

The alias `champion` moved in stage 03. Serving has to follow. Two ways:

| Way | How | Trade-off |
|---|---|---|
| Reload in place | replace the model files, call `/reload` | no restart, but the running copy changes under live traffic, and nothing records which image runs where |
| New container | build an image with the new model, start it, then stop the old one | slower, but each version is a separate, identical, testable thing, and rollback is starting the old image |

The second is how it is done on Kubernetes, with rolling updates (stage 09) and canaries (stage 10). `/reload` here shows the idea and its limit.

## Docker

An image is the code, the model, and pinned dependencies in one unit that runs the same everywhere. Read the `Dockerfile`:

- **Layers are cached.** Dependencies are installed before the code is copied, so editing `serve.py` does not reinstall packages.
- **The image is small on purpose.** It has no MLflow: serving needs scikit-learn and FastAPI, not the tracking system. That is why `serve.py` imports the registry only inside `export_champion`, and why the image has its own `requirements-image.txt`.
- **The model is copied in, not fetched.** The registry stores absolute paths on your laptop, so a container cannot reach it. `export` copies the champion into `04_serving/model/`, and the image carries that copy. In a real setup the container would download from a shared registry or bucket.
- **Match scikit-learn versions.** A model saved with one version may not load with another. Both requirements files pin `scikit-learn==1.9.1`.
- **The model file is a pickle.** Loading one from an untrusted source can run code, the point from stage 03. Here you made it yourself.

## Load testing with k6

[k6](https://k6.io) sends many requests at once and reports the result. `load_test.js` ramps to 50 simulated users and sets two **thresholds**: under 1% errors, and 95% of requests under 200 ms.

- **p95 latency** is the time that 95% of requests beat. The average hides the slow ones that users notice.
- A threshold turns a measurement into a pass or fail, so it can gate a pipeline later (stage 05).
- Watch what changes when you start the server with more workers, or with fewer CPUs. This is how you choose CPU requests and replicas for Kubernetes.

## Exercise

Run from the repo root with the venv active.

1. Install (adds FastAPI and uvicorn):

```bash
pip install -r 04_serving/requirements.txt
```

2. Fill the TODOs in `serve.py`, in order. Check as you go:

```bash
pytest 04_serving -x
```

3. Export the champion from the registry (needs `mlflow.db` from stage 03):

```bash
python 04_serving/serve.py export
```

4. Batch: score a file.

```bash
python 04_serving/serve.py batch data/hour.csv predictions.csv
```

5. Online: start the server, then try it. Open http://127.0.0.1:8000/docs for an interactive page.

```bash
uvicorn serve:app --app-dir 04_serving
```

```bash
curl -s localhost:8000/model
```

```bash
curl -s -X POST localhost:8000/predict -H 'Content-Type: application/json' -d '{"season":2,"yr":1,"mnth":6,"hr":8,"holiday":0,"weekday":2,"workingday":1,"weathersit":1,"temp":0.6,"atemp":0.58,"hum":0.5,"windspeed":0.2}'
```

Send the same body with `"hr":25` and look at the error. Stop the server with Ctrl+C.

6. Container: build and run, then repeat the curl from step 5 against port 8000.

```bash
docker build -t bike-api:1 04_serving
```

```bash
docker run --rm -p 8000:8000 bike-api:1
```

7. Load test, with the container running. In another terminal:

```bash
k6 run 04_serving/load_test.js
```

Write down p95 and the error rate. Then stop the container and start it with `--cpus 0.5` added to `docker run`, and test again.

8. Upgrade: run `python 03_registry/registry.py` again (new versions, `champion` moves), `export` again, build `bike-api:2`, and start it on port 8001 next to version 1 (`-p 8001:8000`). Ask each for `/model`.

## Answer these before moving on

1. When would you choose batch over online for this model?
2. Why does every prediction carry the model version?
3. Why is the model loaded at startup and not inside `/predict`?
4. What is the difference between `/reload` and starting a new container with the new model? Which is easier to roll back?
5. What did p95 do when you cut the CPU, and what would you set as CPU request and replica count for a target of 100 requests per second?

## Not here

Rolling and canary releases on Kubernetes (stages 09 and 10), autoscaling, authentication, GPU serving, KServe (stage 12), monitoring the live API (stage 06).
