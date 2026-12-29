# 06: Monitoring

A model that is live is not a model that is fine. The code does not change, but the world does: traffic grows, a sensor drifts, customers behave differently. Monitoring is how you find out before your users do. This stage watches the API from stage 04 and the data it sees.

## Two kinds of problems

| | Question | Examples | Tool here |
|---|---|---|---|
| **Service health** | Is the API up, fast and answering? | errors, latency, no traffic | Prometheus, Grafana |
| **Model health** | Are the answers still good? | data drift, model drift | `drift.py` |

A service can be perfectly healthy while the model is quietly wrong. You need both.

## Service health: metrics

[Prometheus](https://prometheus.io) works by **scraping**: every few seconds it asks the API for `/metrics`, a page of plain text numbers, and stores them with the time. [Grafana](https://grafana.com) draws charts from that store. Two metric types cover most needs:

- A **counter** only goes up: requests, errors. You chart its **rate** (`rate(...[1m])` is "per second over the last minute").
- A **histogram** counts how many values fell in each bucket, such as requests under 10 ms, 25 ms, 50 ms. From the buckets Prometheus computes percentiles like p95, as in the k6 test of stage 04.

A **label** (`path`, `status`) splits one metric into series. Keep labels to a small fixed set. A label like the raw URL or a user id creates endless series and overloads Prometheus. This is called high cardinality, and `monitored_api.py` avoids it.

## Model health: drift

You only know a prediction was right when the true answer arrives, often much later. Until then you watch proxies.

- **Data drift:** the inputs in production no longer look like the training data. If `temp` was between 0 and 1 in training and a faulty sensor now sends values around 0.9, the model sees a world it never learned. No error is raised. `drift.py` measures this with the **Population Stability Index (PSI)**: split the training values into bins, see how the share per bin changed. Below 0.1 is stable, above 0.25 is a real shift.
- **Model drift:** the errors themselves grow. This needs the true answer. Here it is the real rental count, which a production system would join in later. `mae_by_month` shows it.
- Drift is a **signal, not proof**: a shifted input might be a real change (a heat wave) the model should follow, or a broken sensor it should not. A person looks, then decides: fix the sensor, or retrain (stage 05).

[Evidently](https://www.evidentlyai.com) is the common library that does these checks and draws reports. Its current release does not install with this project's pandas 3, so you build the core idea by hand. The ideas, PSI and error over time, are the same ones it reports.

## SLOs, error budgets and alerts

- **SLI** (indicator): a measurement, such as the share of `/predict` requests that succeed.
- **SLO** (objective): the target for it, such as 99.5% over 30 days.
- **Error budget:** what the SLO allows to go wrong: 0.5% of 30 days is 216 minutes. Spend it on risky releases, and when it is gone, slow down and fix reliability first.
- **Burn rate:** how fast the budget is spent. A rate of 1 uses it up exactly at the end of the 30 days. A rate of 14.4 uses it up in 2 days, which is worth waking someone for.

Alert on what a user feels (errors, slowness), not on every cause (CPU at 80%). Each alert has a **severity**: a `page` wakes someone, a `ticket` waits for working hours. Every alert needs a **runbook** entry: what it means and what to do. An alert nobody knows how to act on is noise.

[Pyrra](https://github.com/pyrra-dev/pyrra) turns an SLO written in a few lines of YAML into the Prometheus rules for burn-rate alerts, and shows the budget on a page. [OpenTelemetry](https://opentelemetry.io) is the vendor-neutral standard for producing metrics, **traces** (the path of one request through several services) and logs. With a single API there is little to trace, so both come back when stage 09 has several services on Kubernetes.

## Exercise

Run from the repo root with the venv active. The stage 04 model must be exported (`04_serving/model/` exists) and Docker must be running.

1. Install (adds `prometheus-client`):

```bash
pip install -r 06_monitoring/requirements.txt
```

2. Fill TODOs 1 and 2 in `monitored_api.py`, and TODOs 3 to 6 in `drift.py`. Check as you go:

```bash
pytest 06_monitoring -x
```

3. Start the API with metrics (terminal 1). `--host 0.0.0.0` lets Docker reach it, which also exposes it to your local network, so stop it when you are done:

```bash
uvicorn monitored_api:app --app-dir 06_monitoring --host 0.0.0.0
```

Open http://localhost:8000/metrics and read the text. Send one prediction (the `curl` from stage 04) and reload it.

4. Start Prometheus and Grafana (terminal 2). There is no `docker compose` here, so two plain commands:

```bash
docker run -d --name prom -p 9090:9090 \
  -v $PWD/06_monitoring/prometheus.yml:/etc/prometheus/prometheus.yml \
  -v $PWD/06_monitoring/alerts.yml:/etc/prometheus/alerts.yml \
  prom/prometheus
```

```bash
docker run -d --name graf -p 3000:3000 \
  -v $PWD/06_monitoring/grafana-datasource.yml:/etc/grafana/provisioning/datasources/ds.yml \
  -v $PWD/06_monitoring/grafana-dashboards.yml:/etc/grafana/provisioning/dashboards/bike.yml \
  -v $PWD/06_monitoring/grafana-dashboard.json:/var/lib/grafana/dashboards/grafana-dashboard.json \
  grafana/grafana
```

Open http://localhost:9090/targets: `bike-api` must be UP. Grafana is at http://localhost:3000 (user `admin`, password `admin`, it asks you to change it).

The dashboard **Bike model monitoring** loads by itself: http://localhost:3000/d/bike-monitoring. Its model panels need one more process (terminal 3), which turns the drift results into metrics:

```bash
python 06_monitoring/drift_exporter.py
```

> When this setup moves to Docker Compose, the `grafana` service needs the same three mounts as above (data source, dashboard provider, dashboard JSON). The `prometheus` service needs `prometheus.yml` and `alerts.yml`.

5. Make traffic (terminal 2) and watch the charts:

```bash
python 06_monitoring/traffic.py --n 2000
```

In Grafana, **Explore** with the Prometheus source, try these queries, then build a dashboard with one panel for each:

```
sum(rate(api_requests_total[1m]))
sum(rate(api_requests_total{status=~"5.."}[1m])) / sum(rate(api_requests_total[1m]))
histogram_quantile(0.95, sum by (le) (rate(api_request_seconds_bucket[1m])))
```

Then send 20% invalid requests and see the `422` series appear. These are client errors, so they do not count against the error alert:

```bash
python 06_monitoring/traffic.py --n 1000 --bad-share 0.2
```

6. Drift. Run normal traffic, then drift, and compare:

```bash
python 06_monitoring/traffic.py --n 1000
python 06_monitoring/drift.py
python 06_monitoring/traffic.py --n 1000 --shift-temp 0.3
python 06_monitoring/drift.py
```

After the normal run, nothing should be flagged under data drift. Read the error by month and put a number close to it in `BASELINE_MAE` at the top of `drift.py`: a baseline is what you measure while things are fine, and every "worse than baseline" check depends on it. Then, after the shifted run, `temp` and `atemp` must be flagged and the error must rise, most in the colder months (in July the temperature is already near the top of the scale).

Notice what `drift.py` compares: July to December 2012 against July to December 2011, and only columns that can drift. Against January to March, every summer temperature would look "drifted". Comparing against the wrong period is the most common false alarm.

7. Add the third alert, `NoTraffic`, to `alerts.yml` (count `/predict` only, because Prometheus's own scrapes of `/metrics` are requests too), then reload Prometheus (`docker restart prom`) and open http://localhost:9090/alerts. Stop traffic for 5 minutes to see it fire.

8. Fill in `RUNBOOK.md`.

9. Clean up:

```bash
docker rm -f prom graf
```

Stop the API with Ctrl+C.

## Answer these before moving on

1. Why can a service look healthy while the model is wrong?
2. Why does `monitored_api.py` label requests by route pattern and not by the full URL?
3. Is a high PSI on `temp` always a reason to retrain? What would you check first?
4. With a 99.5% SLO over 30 days, how many minutes of errors fit in the budget, and what does a burn rate of 14.4 mean?
5. Which alerts should wake a person, and which should only open a ticket? Which stage 05 step could a drift alert trigger, and what must still protect the live model afterwards?

## Not here

Pyrra and OpenTelemetry running for real, Evidently, log collection, alert routing (Alertmanager, Slack), drift on categorical columns, automatic retraining on drift.
