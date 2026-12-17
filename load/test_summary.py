from load.summarize import summarize


def test_percentiles_and_errors():
    rows = [
        {"elapsed": str(i), "timeStamp": str(1000 + i), "success": "true"}
        for i in range(1, 101)
    ]
    rows[-1]["success"] = "false"
    result = summarize(rows)
    assert result["samples"] == 100
    assert result["p90_ms"] == 90
    assert result["p95_ms"] == 95
    assert result["p99_ms"] == 99
    assert result["error_pct"] == 1.0
