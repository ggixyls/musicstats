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


def test_jmeter_checks_status_and_json_fragments():
    from pathlib import Path
    from xml.etree import ElementTree as ET

    samples = {
        "tracks": ("200", '[{"id":1,"title":"Dreams"}]'),
        "listening": ("201", '{"id":7,"status":"saved"}'),
        "statistics": ("200", '{"user_id":1,"total_listenings":20000}'),
    }
    for filename, count in (("musicstats.jmx", 9), ("cache-comparison.jmx", 1)):
        root = ET.parse(Path(__file__).with_name(filename))
        checked = 0
        for tree in root.iter("hashTree"):
            for sampler, children in zip(tree, list(tree)[1:]):
                if sampler.tag != "HTTPSamplerProxy":
                    continue
                status, body = samples[sampler.get("testname").split()[-1]]
                checks = {}
                for check in children.findall("ResponseAssertion"):
                    field = check.findtext("stringProp[@name='Assertion.test_field']")
                    mode = check.findtext("intProp[@name='Assertion.test_type']")
                    token = check.findtext("collectionProp/stringProp")
                    checks[field] = (mode, token)
                assert checks["Assertion.response_code"] == ("8", status)
                mode, fragment = checks["Assertion.response_data"]
                assert mode == "16" and fragment and fragment in body
                assert fragment not in '{"detail":"Not Found"}'
                checked += 1
        assert checked == count
