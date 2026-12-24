"""The engine's tree dies with its launcher, and a closed launch keeps nothing of the operating system.

The core creates the engine inside a job object of its own (`invisible_core.process.EngineJob`, KILL_ON_JOB_CLOSE), so the whole
tree, late children included, is in the job by construction and the package binds nothing to a job of its own. It used to: every
session object made a `JobObjectGuard` that was never closed, one handle of the client kept per launch, and after each launch it
read the environment of every process of the machine to find the tree the core had already put in a job.

Windows is where the job exists.
"""
from __future__ import annotations

import gc
import subprocess
import sys
import textwrap
import threading

import pytest

pytestmark = [pytest.mark.e2e,
              pytest.mark.skipif(sys.platform != "win32", reason="the job object is Windows; Linux has no equivalent here")]


def _launch(firefox_binary, seed):
    from invisible_selenium import webdriver

    driver = webdriver.Firefox(seed=seed, binary_path=firefox_binary, headless=True, humanize=False)
    try:
        driver.get("data:text/html,<p>one launch</p>")
        engine = driver._engine_browser
    finally:
        driver.quit()
    # The launch's own job is released by the reaper, after the grace given to the sender of the shutdown pings.
    assert engine.wait_reaped(timeout=30), "the reaper of the launch did not finish within 30 s"


_CLIENT = textwrap.dedent("""
    import sys, time
    from invisible_selenium import webdriver

    driver = webdriver.Firefox(seed=7103, binary_path=sys.argv[1], headless=True, humanize=False)
    driver.get("data:text/html,<p>a page, so a content process exists</p>")
    print("TOKEN", driver._session_token.value, flush=True)
    time.sleep(300)
""")


def test_when_the_client_is_killed_no_engine_process_is_left(firefox_binary, tmp_path):
    import psutil
    from invisible_core.process import SessionToken, find_processes, terminate

    script = tmp_path / "client.py"
    script.write_text(_CLIENT, encoding="utf-8")
    client = subprocess.Popen([sys.executable, str(script), firefox_binary],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    lines = []

    def read():
        for raw in iter(client.stdout.readline, b""):
            lines.append(raw.decode("utf-8", "replace").strip())
            if lines[-1].startswith("TOKEN "):
                return

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    reader.join(240)
    token = SessionToken(next((x.split()[1] for x in lines if x.startswith("TOKEN ")), ""))
    try:
        assert token, "the client never launched: %r" % lines
        tree = find_processes(token)
        assert len(tree) >= 2, "the engine's tree was not there to be killed"
        client.kill()                         # TerminateProcess: no teardown runs
        _, alive = psutil.wait_procs(tree, timeout=30)
        assert not alive, "survivors of the killed client: %s" % [(p.pid, p.name()) for p in alive]
    finally:
        client.kill()
        if token:
            terminate(find_processes(token))


def test_a_closed_launch_leaves_no_job_handle(firefox_binary):
    # The launch's own job is closed when its tree is released. Any other job made for a launch and never closed stays a handle of
    # this process, one more per launch for as long as it lives. Counted after a first launch, so what a process makes once is not.
    from _handles_nt import handles

    def jobs() -> int:
        gc.collect()
        return sum(1 for h in handles() if h.split(" ", 1)[0] == "Job")

    _launch(firefox_binary, 7104)
    before = jobs()
    _launch(firefox_binary, 7105)
    _launch(firefox_binary, 7106)
    after = jobs()
    assert after == before, "%d job handles of closed launches are still held (%d before, %d after)" % (after - before, before, after)
