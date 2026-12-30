"""Self-check for quality_facets.py. No Marquez, no Great Expectations: the facets are plain dictionaries."""

import json

import pandas as pd

import quality_facets as qf


def frame():
    return pd.DataFrame({"hr": [0, 1, 2, 3], "cnt": [5, 7, None, 2], "name": ["a", "b", "c", "d"]})


def test_metrics_cover_numeric_columns_only():
    out = qf.quality_metrics(frame())
    assert out["rowCount"] == 4
    assert set(out["columnMetrics"]) == {"hr", "cnt"}
    cnt = out["columnMetrics"]["cnt"]
    assert (cnt["nullCount"], cnt["count"], cnt["min"], cnt["max"]) == (1, 3, 2.0, 7.0)


def test_assertions_mark_failed_rules():
    rules = ["expect_column_values_to_be_between:hr", "expect_column_values_to_not_be_null:cnt"]
    out = qf.assertions(rules, failed=["expect_column_values_to_not_be_null:cnt"])
    assert out["assertions"] == [
        {"assertion": "expect_column_values_to_be_between", "column": "hr", "success": True},
        {"assertion": "expect_column_values_to_not_be_null", "column": "cnt", "success": False},
    ]


def test_drift_facet_lists_columns_over_threshold():
    out = qf.drift_facet({"temp": 0.9, "hum": 0.01})
    assert out["drifted"] == ["temp"] and out["psi"]["hum"] == 0.01


def test_every_facet_names_its_producer_and_schema():
    for out in [qf.quality_metrics(frame()), qf.assertions([], []), qf.drift_facet({}), qf.schema_facet(frame())]:
        assert out["_producer"] and out["_schemaURL"].startswith("http")


def test_event_is_json_and_points_at_the_dataset():
    event = qf.run_event([qf.dataset(qf.CLEAN, input_facets={"dataQualityMetrics": qf.quality_metrics(frame())})])
    json.dumps(event)  # must serialise
    assert event["job"]["name"] == qf.JOB
    assert event["inputs"][0]["namespace"] == "file" and event["inputs"][0]["name"] == str(qf.CLEAN)


def test_send_posts_to_the_lineage_endpoint(monkeypatch):
    seen = {}

    class Response:
        status = 201

    def fake_urlopen(request, timeout):
        seen["url"], seen["body"] = request.full_url, json.loads(request.data)
        return Response()

    monkeypatch.setattr(qf.urllib.request, "urlopen", fake_urlopen)
    assert qf.send({"eventType": "COMPLETE"}, "http://x:1") == 201
    assert seen == {"url": "http://x:1/api/v1/lineage", "body": {"eventType": "COMPLETE"}}
