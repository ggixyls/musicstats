"""Generate reproducible native JMeter plans; no plugins required."""
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).parent


def prop(parent, name, value, kind="stringProp"):
    ET.SubElement(parent, kind, {"name": name}).text = str(value).lower() if isinstance(value, bool) else str(value)


def element(tree, tag, name, gui, test=None):
    e = ET.SubElement(tree, tag, {
        "guiclass": gui, "testclass": test or tag,
        "testname": name, "enabled": "true",
    })
    return e, ET.SubElement(tree, "hashTree")


def assertion(tree, label, field, expected, *, substring=False):
    a, _ = element(tree, "ResponseAssertion", label, "AssertionGui")
    c = ET.SubElement(a, "collectionProp", name="Asserion.test_strings")
    prop(c, "expected", expected)
    prop(a, "Assertion.test_field", field)
    prop(a, "Assertion.assume_success", False, "boolProp")
    prop(a, "Assertion.test_type", 16 if substring else 8, "intProp")


def sampler(tree, name, method, path, status, content, payload=None):
    s, st = element(tree, "HTTPSamplerProxy", name, "HttpTestSampleGui")
    args = ET.SubElement(s, "elementProp", name="HTTPsampler.Arguments", elementType="Arguments", guiclass="HTTPArgumentsPanel", testclass="Arguments")
    coll = ET.SubElement(args, "collectionProp", name="Arguments.arguments")
    if payload is not None:
        arg = ET.SubElement(coll, "elementProp", name="", elementType="HTTPArgument")
        prop(arg, "HTTPArgument.always_encode", False, "boolProp")
        prop(arg, "Argument.value", payload)
        prop(arg, "Argument.metadata", "=")
        prop(s, "HTTPSampler.postBodyRaw", True, "boolProp")
        headers, _ = element(st, "HeaderManager", "JSON", "HeaderPanel")
        hc = ET.SubElement(headers, "collectionProp", name="HeaderManager.headers")
        header = ET.SubElement(hc, "elementProp", name="", elementType="Header")
        prop(header, "Header.name", "Content-Type")
        prop(header, "Header.value", "application/json")
    prop(s, "HTTPSampler.domain", "${__P(host,192.168.64.3)}")
    prop(s, "HTTPSampler.port", "${__P(port,8000)}")
    prop(s, "HTTPSampler.protocol", "http")
    prop(s, "HTTPSampler.path", path)
    prop(s, "HTTPSampler.method", method)
    prop(s, "HTTPSampler.follow_redirects", False, "boolProp")
    prop(s, "HTTPSampler.use_keepalive", True, "boolProp")
    prop(s, "HTTPSampler.connect_timeout", "5000")
    prop(s, "HTTPSampler.response_timeout", "5000")
    assertion(st, "HTTP status", "Assertion.response_code", str(status))
    assertion(st, "Response content", "Assertion.response_data", content, substring=True)


def build(filename, cache_only=False):
    root = ET.Element("jmeterTestPlan", version="1.2", properties="5.0", jmeter="5.6.3")
    top = ET.SubElement(root, "hashTree")
    plan, tree = element(top, "TestPlan", "MusicStats cache comparison" if cache_only else "MusicStats stepped load", "TestPlanGui")
    prop(plan, "TestPlan.functional_mode", False, "boolProp")
    prop(plan, "TestPlan.serialize_threadgroups", True, "boolProp")
    args = ET.SubElement(plan, "elementProp", name="TestPlan.user_defined_variables", elementType="Arguments")
    ET.SubElement(args, "collectionProp", name="Arguments.arguments")
    for step, threads in enumerate([5, 10, 20] if not cache_only else [10], 1):
        name = f"Step {step} ({threads} users)"
        g, gt = element(tree, "ThreadGroup", name, "ThreadGroupGui")
        prop(g, "ThreadGroup.on_sample_error", "continue")
        loop = ET.SubElement(g, "elementProp", name="ThreadGroup.main_controller", elementType="LoopController", guiclass="LoopControlPanel", testclass="LoopController", testname="Loop Controller", enabled="true")
        prop(loop, "LoopController.continue_forever", True, "boolProp")
        prop(loop, "LoopController.loops", "-1")
        prop(g, "ThreadGroup.num_threads", str(threads))
        prop(g, "ThreadGroup.ramp_time", "2")
        prop(g, "ThreadGroup.scheduler", True, "boolProp")
        prop(g, "ThreadGroup.duration", "${__P(step_seconds,20)}")
        prop(g, "ThreadGroup.delay", "0")
        timer, _ = element(gt, "ConstantTimer", "Think time", "ConstantTimerGui")
        prop(timer, "ConstantTimer.delay", "200" if not cache_only else "50")
        prefix = f"S{step} {threads}u"
        if not cache_only:
            sampler(gt, prefix + " GET tracks", "GET", "/tracks", 200, '"title"')
            sampler(gt, prefix + " POST listening", "POST", "/listenings", 201, '"saved"',
                    '{"user_id":${__P(user_id,1)},"track_id":${__P(track_id,1)}}')
        sampler(gt, prefix + " GET statistics", "GET",
                "/statistics/${__P(user_id,1)}?use_cache=" + ("${__P(use_cache,true)}" if cache_only else "true"),
                200, '"total_listenings"')
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(ROOT / filename, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    build("musicstats.jmx")
    build("cache-comparison.jmx", True)
