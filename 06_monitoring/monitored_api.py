"""Stage 06, part 1: the stage 04 API plus metrics that Prometheus can scrape. Fill the TODOs in order.

Check:  pytest 06_monitoring -x
Run:    uvicorn monitored_api:app --app-dir 06_monitoring --host 0.0.0.0     (from the repo root)

This adds a middleware and a /metrics route to the app from 04_serving/serve.py. Stage 04 itself is
left as it was.
"""

import sys
import time
from pathlib import Path

from fastapi import Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

sys.path.insert(0, str(Path(__file__).parents[1] / "04_serving"))
from serve import app  # noqa: E402

# TODO 1: the two metrics. Names and labels matter: the dashboards and alerts use them.
#
#   REQUESTS = Counter("api_requests_total", <help text>, ["path", "status"])
#   LATENCY  = Histogram("api_request_seconds", <help text>, ["path"],
#                        buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.2, 0.5, 1, 2.5))
#
# A counter only goes up (count requests, errors). A histogram counts how many values fell in each
# bucket, which is what lets Prometheus work out a p95 later.
REQUESTS = Counter("api_requests_total", "Requests by route and status", ["path", "status"])
LATENCY = Histogram(
    "api_request_seconds",
    "Request time in seconds",
    ["path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.2, 0.5, 1, 2.5),
)


@app.middleware("http")
async def record(request: Request, call_next):
    """Time every request and count it.

    1. Note the start time with time.perf_counter().
    2. `response = await call_next(request)`. If that raises, count the request with status "500"
       and re-raise (an unhandled error is a server error).
    3. The label `path` is the route pattern, `request.scope["route"].path` (it exists after the
       call when the URL matched a route), else the text "unmatched". Never use the raw URL: a
       scanner hitting random URLs would create endless label values and swamp Prometheus.
    4. Count with REQUESTS.labels(path, str(response.status_code)).inc() and record the seconds
       with LATENCY.labels(path).observe(...). Return the response.
    """
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        # unhandled error = server error; count it, then let it propagate
        route = request.scope.get("route")
        REQUESTS.labels(route.path if route else "unmatched", "500").inc()
        raise
    route = request.scope.get("route")
    path = route.path if route else "unmatched"
    REQUESTS.labels(path, str(response.status_code)).inc()
    LATENCY.labels(path).observe(time.perf_counter() - start)
    return response


# Given: what Prometheus scrapes. It reads this text every few seconds.
@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
