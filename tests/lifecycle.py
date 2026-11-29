"""Run controlled offline fixtures on a real rootless Fedora backend."""
import json
import os
import select
import subprocess
import tempfile
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = str(ROOT/"quarantine")
sys.path.insert(0, str(ROOT/"tests"))
from security_cases import resource_pressure, verify


def run(*args, ok=True):
    p = subprocess.run([CLI, *args, "--json"], capture_output=True, text=True, timeout=45)
    if ok and p.returncode:
        raise RuntimeError(p.stderr)
    return json.loads(p.stdout if not p.returncode else p.stderr)


def lifecycle(fixture, port=False):
    args = [str(ROOT/"fixtures"/fixture)]
    if port:
        args += ["--port", "8000"]
    review = run("plan", *args)
    assert not review["plan"]["blockers"]
    began = time.monotonic()
    state = run("try", *args, "--approve", review["review_id"])
    elapsed = time.monotonic() - began
    sid = state["id"]
    try:
        assert state["observed"] == "running", state
        if port:
            with subprocess.Popen([CLI, "preview", sid], stdout=subprocess.PIPE, text=True) as relay:
                try:
                    assert select.select([relay.stdout], [], [], 10)[0], "relay did not start"
                    url = relay.stdout.readline().strip()
                    with urllib.request.urlopen(url, timeout=8) as res:
                        assert b"containment chamber" in res.read()
                    req = urllib.request.Request(url, headers={"Host": "foreign.example"})
                    try:
                        urllib.request.urlopen(req)
                    except urllib.error.HTTPError as error:
                        assert error.code == 403
                    else:
                        raise AssertionError("unexpected Host accepted")
                finally:
                    relay.terminate()
        else:
            assert "Hello from the disposable" in run("logs", sid)
        inspector = subprocess.check_output([CLI, "watch", sid], text=True, timeout=10)
        assert sid in inspector and "PIDs" in inspector
        assert run("stats", sid)
        assert run("export", sid) == review["plan"]
        assert run("stop", sid)["observed"] == "exited"
    finally:
        then = time.monotonic()
        run("destroy", sid)
    assert not run("ps")
    print(f"{fixture}: preparation and startup {elapsed:.3f}s, destruction {time.monotonic()-then:.3f}s", flush=True)


def test_all():
    with tempfile.TemporaryDirectory(prefix="quarantine-fixture-") as state:
        os.environ["XDG_STATE_HOME"] = state
        try:
            for fixture in ("python-cli", "python-web", "node-web", "offline-wheel"):
                lifecycle(fixture, fixture.endswith("web"))
            verify(run)
            resource_pressure(run)
        finally:
            for retained in run("ps"):
                print(retained, run("logs", retained["id"], ok=False), flush=True)
                run("destroy", retained["id"])


if __name__ == "__main__":
    test_all()
