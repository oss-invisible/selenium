"""The judge and the runner of the upstream suite (official_suite/): what is red, what is green, and what the downloaded tests are given."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "official_suite"))
import judge  # noqa: E402
import rules  # noqa: E402
import run  # noqa: E402

pytestmark = pytest.mark.unit

GROUPS = {"F203a": {"open": "no", "message": "-"}, "F203-3x": {"open": "no", "message": "Clock"}, "F203z": {"open": "yes", "message": "-"}}
STOCK = {("linux", "m::a"): "passed", ("linux", "m::b"): "passed"}


def ours(a=("passed", ""), b=("passed", "")):
    return {("ours", "linux"): {"m::a": a, "m::b": b}}


def reds(differences, results, stock=STOCK, **flags):
    return judge.judge(stock, differences, GROUPS, results, [], **flags)


def test_same_as_stock_is_green():
    assert reds({}, ours()) == []


def test_a_difference_is_red_unless_it_is_listed():
    failed = ours(b=("failed", "boom"))
    assert len(reds({}, failed)) == 1
    assert reds({("linux", "m::b"): "F203a"}, failed) == []


def test_a_listed_test_that_passes_is_red():
    assert "remove its line" in reds({("linux", "m::b"): "F203a"}, ours())[0]


def test_a_refused_feature_has_to_be_named():
    listed = {("linux", "m::b"): "F203-3x"}
    assert reds(listed, ours(b=("failed", "Clock is not served"))) == []
    assert "does not name" in reds(listed, ours(b=("failed", "assert 1 == 2")))[0]


def test_a_test_that_did_not_run_and_an_unknown_one_are_red():
    results = {("ours", "linux"): {"m::a": ("passed", ""), "m::c": ("passed", "")}}
    assert [r.split(": ")[1] for r in reds({}, results)] == ["did not run on this package", "ran and is not in stock.tsv"]


def test_an_open_group_is_red_only_in_a_release():
    listed = {("linux", "m::b"): "F203z"}
    failed = ours(b=("failed", "x"))
    assert reds(listed, failed) == []
    assert "still open" in reds(listed, failed, release=True)[0]


def test_fresh_stock_has_to_be_stock_tsv():
    results = ours()
    results[("stock", "linux")] = {"m::a": ("passed", ""), "m::b": ("failed", "")}
    assert "stock gave failed" in reds({}, results, fresh_stock=True)[0]


def test_the_lists_only_shorten():
    assert judge.shortened(STOCK, STOCK, {("linux", "m::a"): "F203a"}, {}) == []
    assert len(judge.shortened(STOCK, {}, {}, {("linux", "m::a"): "F203a"})) == 3


def test_the_lists_of_this_tree_hold_together():
    stock = judge.read_stock((judge.HERE / "stock.tsv").read_text(encoding="utf-8"))
    differences = judge.read_differences((judge.HERE / "differences.tsv").read_text(encoding="utf-8"))
    groups = {row["group"]: row for row in judge.table((judge.HERE / "groups.tsv").read_text(encoding="utf-8"))}
    assert len(stock) > 2000 and differences
    assert not set(differences) - set(stock)
    assert set(differences.values()) <= set(groups)
    assert all(row["open"] in ("yes", "no") and row["source"] and row["reason"] for row in groups.values())


def test_every_file_is_in_one_part():
    names = [f"test/a/{i}_tests.py" for i in range(30)]
    parts = run.split(names, 4, dict({n: 1 for n in names}, **{names[0]: 500}))
    assert sorted(n for part in parts for n in part) == sorted(names)
    assert parts[0] == [names[0]]


def test_the_name_is_that_of_junit():
    assert run.test_name("test/a/b_tests.py::TestX::test_b[firefox]") == "test.a.b_tests.TestX::test_b[firefox]"


def test_a_killed_process_loses_no_test(tmp_path):
    # A stand-in for pytest: it starts the tests it was not told to skip, and dies in the second.
    fake = tmp_path / "fake.py"
    fake.write_text(
        "import json, os\n"
        "skip = os.environ['OFFICIAL_SKIP']\n"
        "done = json.load(open(skip)) if os.path.exists(skip) else []\n"
        "log = open(os.environ['OFFICIAL_LOG'], 'a')\n"
        "for n in ['t.py::a', 't.py::b', 't.py::c']:\n"
        "    if n in done: continue\n"
        "    log.write(json.dumps({'start': n}) + '\\n'); log.flush()\n"
        "    if n == 't.py::b': os._exit(1)\n"
        "    log.write(json.dumps({'end': n, 'outcome': 'passed', 'message': ''}) + '\\n'); log.flush()\n"
        "log.write(json.dumps({'done': True}) + '\\n')\n")
    results, why = run.run_file("t.py", [sys.executable, str(fake)], tmp_path, {**os.environ}, tmp_path)
    assert why is None
    assert {name: value[0] for name, value in results.items()} == {"t::a": "passed", "t::b": "failed", "t::c": "passed"}


def test_the_downloaded_tests_get_no_token_of_the_job():
    assert run.without_tokens({"GITHUB_TOKEN": "a", "GH_TOKEN": "b", "Github_Token": "c", "PATH": "p"}) == {"PATH": "p"}


def test_a_file_that_cannot_be_imported_gives_every_test_an_error(tmp_path):
    fake = tmp_path / "fake.py"
    fake.write_text(
        "import json, os\n"
        "log = open(os.environ['OFFICIAL_LOG'], 'a')\n"
        "log.write(json.dumps({'collect_error': 'a/b_tests.py', 'message': 'E ModuleNotFoundError: no module x'}) + '\\n')\n")
    expected = ["a.b_tests::test_a", "a.b_tests.TestX::test_b", "a.b_tests_more::test_c"]
    results, why = run.run_file("a/b_tests.py", [sys.executable, str(fake)], tmp_path, {**os.environ}, tmp_path, expected)
    assert why is None
    assert sorted(results) == ["a.b_tests.TestX::test_b", "a.b_tests::test_a"]
    assert {value[0] for value in results.values()} == {"error"} and "no module x" in results["a.b_tests::test_a"][1]
    # A file stock.tsv knows nothing of is broken: nothing would be judged.
    assert run.run_file("a/b_tests.py", [sys.executable, str(fake)], tmp_path, {**os.environ}, tmp_path)[1]


@pytest.mark.parametrize("source, rule", [
    ("from selenium.webdriver.common._bidi.script import Script", "internal-module"),
    ("from selenium.webdriver.common.driver_finder import DriverFinder", "driver-process"),
    ("assert 'geckodriver' in path", "driver-process"),
    ("@mark(reason='https://github.com/mozilla/geckodriver/issues/1')\ndef test_a(): pass", None),
    ("# geckodriver does this\nfrom selenium.webdriver.common.by import By", None),
    ("from selenium import webdriver\nwebdriver.Remote(options=None)", "remote-client"),
    ("from selenium.webdriver.remote.server import Server", "remote-client"),
    ("from selenium.webdriver.remote.webelement import WebElement", None),
    ("from selenium.webdriver.common.bidi.browser import Browser", None),
])
def test_a_rule_reads_the_source_of_a_file(source, rule):
    assert rules.excluded(source) == rule
    assert rule is None or rule in rules.RULES


HAND = {"m::t": ("p::stock", "p::ours")}
PROVEN = {(system, test): "passed" for system in ("linux", "windows") for test in ("m::t", "p::stock", "p::ours")}


def closer(outcome="failed", proof="passed"):
    tests = {"m::t": (outcome, "x"), "p::stock": ("passed", ""), "p::ours": (proof, "")}
    return {("ours", system): dict(tests) for system in ("linux", "windows")}


@pytest.mark.parametrize("outcome", ["passed", "failed"])
def test_a_test_closer_than_a_hand_is_not_compared_with_stock(outcome):
    assert judge.judge(PROVEN, {}, {}, closer(outcome), [], hand=HAND) == []


@pytest.mark.parametrize("results, differences", [
    (closer(proof="failed"), {}),
    (closer(outcome="error"), {}),
    (closer(), {("linux", "m::t"): "F203-behaviour"}),
])
def test_a_test_closer_than_a_hand_needs_its_proofs(results, differences):
    groups = {"F203-behaviour": {"open": "yes", "message": "-"}}
    assert judge.judge(PROVEN, differences, groups, results, [], hand=HAND)


def test_the_proofs_of_the_class_are_tests_of_the_file_and_of_stock():
    text = (judge.HERE / "proofs" / "hand_proof_tests.py").read_text(encoding="utf-8")
    stock = judge.read_stock((judge.HERE / "stock.tsv").read_text(encoding="utf-8"))
    for test, proofs in judge.HAND.items():
        assert len(proofs) == 2 and ("linux", test) in stock
        for proof in proofs:
            assert f"def {proof.split('::')[1].split('[')[0]}(" in text and stock[("linux", proof)] == "passed"


def test_a_test_that_names_a_host_outside_the_laboratory_is_found():
    source = '''
PAC = "http://pac.url:1"
def test_a(driver):
    driver.get("https://self-signed.badssl.com/")
    driver.network.add(["https://example.com/**"])
def test_b(port):
    """http://docs.example.org is not read."""
    get(f"http://localhost:{port}/"), get("http://127.0.0.1:1/"), get("http://[::1]/"), get("data:text/html,x")
    get(PAC)
class TestC:
    def test_d(self):
        url = "ws://other.org/x"
        get("https://no-such-domain.test/"), get("http://a.invalid/"), get("http://b.example/"), get("http://c.localhost/")
def helper():
    get("http://example.org/")
'''
    assert rules.outside_tests(source) == {"test_a": ["example.com", "self-signed.badssl.com"], "TestC.test_d": ["other.org"]}


def test_a_test_outside_the_laboratory_runs_on_neither_side(tmp_path):
    (tmp_path / "test_x.py").write_text("def test_in(): pass\ndef test_out():\n    'http://a.example.org'\n    x = 'http://real.example.org/'\n")
    env = dict(os.environ, PYTHONPATH=str(judge.HERE))
    command = [sys.executable, "-m", "pytest", "test_x.py", "-p", "plugin_log", "-p", "no:cacheprovider", "-c", os.devnull,
               "--rootdir", "."]
    env["OFFICIAL_OUTSIDE"] = '["test_out"]'
    results, why = run.run_file("test_x.py", command, tmp_path, env, tmp_path)
    assert why is None and [name.split("::")[1] for name in results] == ["test_in"]


def test_our_own_tests_are_copied_and_listed():
    assert all((judge.HERE / name).is_file() and f"proofs/{Path(name).name}" in judge.LISTS for name in run.PROOFS)


@pytest.mark.parametrize("proof, red", [("passed", False), ("failed", True)])
def test_a_test_that_races_on_stock_needs_its_proof_and_still_counts_here(proof, red):
    stock = {(system, test): "passed" for system in ("linux", "windows") for test in ("m::t", "p::late")}
    results = {(side, system): {"m::t": ("passed", ""), "p::late": ("passed", "")}
               for side in ("ours", "stock") for system in ("linux", "windows")}
    for system in ("linux", "windows"):
        results[("stock", system)] = {"m::t": ("failed", "no button yet"), "p::late": (proof, "")}
    assert bool(judge.judge(stock, {}, {}, results, [], fresh_stock=True, hand={}, races={"m::t": "p::late"})) is red
    results[("ours", "linux")]["p::late"] = ("failed", "this package does not race")
    assert not any("p::late: failed" in line for line in judge.judge(stock, {}, {}, results, [], fresh_stock=False, hand={},
                                                                    races={"m::t": "p::late"}))
    results[("ours", "linux")]["m::t"] = ("failed", "boom")
    assert any("not listed" in line for line in judge.judge(stock, {}, {}, results, [], fresh_stock=True, hand={},
                                                           races={"m::t": "p::late"}))


_REFUSED = ("AssertionError: Exception raised when continuing request in handler callback assert 1 == 0 +  where 1 = "
            "len([WebDriverException('no such request: Blocked request with id 56-55f88a7c-9940-4684-8c7b-fbd10aee99cf not found')])")


@pytest.mark.parametrize("message,red", [
    (_REFUSED, False),
    (_REFUSED.replace("1 == 0", "2 == 0"), True),
    (_REFUSED.replace("no such request", "invalid argument"), True),
    (_REFUSED.replace("Exception raised when continuing request in handler callback", "Request not continued"), True),
    ("AssertionError: Request not continued", True),
])
def test_stock_may_lose_a_race_with_its_one_failure_and_no_other(message, red):
    test = next(iter(judge.STOCK_ERROR_RACE))
    stock = {(system, test): "passed" for system in ("linux", "windows")}
    results = {(side, system): {test: ("passed", "")} for side in ("ours", "stock") for system in ("linux", "windows")}
    results[("stock", "windows")] = {test: ("failed", " ".join(message.split())[:300])}
    assert bool(judge.judge(stock, {}, {}, results, [], fresh_stock=True, hand={}, races={})) is red
    results[("stock", "windows")] = {test: ("passed", "")}
    results[("ours", "windows")] = {test: ("failed", " ".join(_REFUSED.split()))}
    assert any("not listed" in line for line in judge.judge(stock, {}, {}, results, [], fresh_stock=True, hand={}, races={}))


def test_the_races_and_their_proofs_are_in_stock():
    stock = judge.read_stock((judge.HERE / "stock.tsv").read_text(encoding="utf-8"))
    text = (judge.HERE / "proofs" / "race_proof_tests.py").read_text(encoding="utf-8")
    for test, proof in judge.STOCK_RACE.items():
        assert ("linux", test) in stock and stock[("linux", proof)] == "passed"
        assert f"def {proof.split('::')[1].split('[')[0]}(" in text


def test_a_failed_test_keeps_its_message_when_its_teardown_fails_too():
    import plugin_log

    for when, message in (("call", "driver.script is not supported"), ("teardown", "the session has been quit")):
        report = type("Report", (), {"nodeid": "t.py::a", "failed": True, "skipped": False, "when": when,
                                     "longrepr": ("t.py", 1, message)})()
        plugin_log.pytest_runtest_logreport(report)
    assert plugin_log._seen.pop("t.py::a") == ("error", "driver.script is not supported")

def test_the_bench_launches_our_side_at_scale_one():
    script = """
import sys, types
# The two helpers the bench takes from the stock client, which is not installed here.
for name in ("selenium.webdriver.common.utils", "selenium.webdriver.remote.server"):
    sys.modules[name] = types.ModuleType(name)
from invisible_selenium.webdriver.firefox.webdriver import WebDriver
def fake(self, options=None, **kwargs):
    print(kwargs["pin"])
WebDriver.__init__ = fake
sys.path.insert(0, sys.argv[1])
import plugin_ours
from selenium import webdriver
webdriver.Firefox()
webdriver.Firefox(pin={"screen.dpr": 1.5})
"""
    bench = Path(__file__).resolve().parents[1] / "official_suite"
    done = subprocess.run([sys.executable, "-c", script, str(bench)], capture_output=True, text=True, timeout=60)
    assert done.stdout.split("\n")[:2] == [str({"screen.dpr": 1.0}), str({"screen.dpr": 1.5})], done.stderr

ENGINE_GROUP = {"open": "yes", "class": "engine", "message": "assert 1 == 2", "source": "the engine", "fixed_by": "firefox-78"}


def fixed_by(group, engine):
    return judge.judge(STOCK, {("linux", "m::a"): "G"}, {"G": group}, ours(a=("failed", "assert 1 == 2")), [], release=True,
                       engine=engine, hand={}, races={})


def test_a_difference_a_newer_engine_ends_does_not_stop_a_release():
    assert [r for r in fixed_by(ENGINE_GROUP, 77) if "linux" in r] == []


def test_on_the_engine_that_ends_it_the_line_is_red():
    assert any("fixed by firefox-78" in r for r in fixed_by(ENGINE_GROUP, 78))


@pytest.mark.parametrize("change", [{"class": "1"}, {"message": "-"}, {"message": "."}, {"source": ""}, {"fixed_by": "78"}])
def test_fixed_by_said_where_it_cannot_be_is_red_and_excuses_nothing(change):
    reds = fixed_by({**ENGINE_GROUP, **change}, 77)
    assert any("fixed_by takes" in r for r in reds) and any("still open" in r for r in reds)


def test_the_scroll_test_has_either_outcome_and_no_other_test_has_it():
    scroll = "test.selenium.webdriver.common.interactions_tests::test_can_scroll_from_viewport_with_offset_by_amount[firefox]"
    other = "test.selenium.webdriver.common.interactions_tests::test_can_scroll_from_viewport_by_amount[firefox]"
    proofs = judge.HAND[scroll]
    tests = [scroll, other, *proofs]
    stock = {(system, test): "passed" for system in judge.SYSTEMS for test in tests}
    results = {("ours", system): {test: ("passed", "") for test in tests} for system in judge.SYSTEMS}
    for system in judge.SYSTEMS:
        results[("ours", system)][scroll] = ("failed", "assert False")
    assert judge.judge(stock, {}, {}, results, [], hand=judge.HAND) == []
    results[("ours", "linux")][other] = ("failed", "assert False")
    assert judge.judge(stock, {}, {}, results, [], hand=judge.HAND) == [f"linux {other}: failed, stock passed, not listed: assert False"]
