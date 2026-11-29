"""Controlled resource, ownership and failure-path integration cases."""
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path


def verify(run, cli):
    with tempfile.TemporaryDirectory(prefix="quarantine-canary-") as work:
        parent = Path(work)
        repo = parent/"repo"
        repo.mkdir()
        secret = parent/"canary.txt"
        secret.write_text("SYNTHETIC TEST DATA")
        os.environ["QUARANTINE_SYNTHETIC_CANARY"] = "SYNTHETIC TEST DATA"
        script = repo/"main.py"
        script.write_text(f"""import os, socket
from pathlib import Path
assert not Path({str(secret)!r}).exists()
assert "QUARANTINE_SYNTHETIC_CANARY" not in os.environ
assert set(os.listdir("/sys/class/net")) == {{"lo"}}
assert Path("/sys/fs/cgroup/pids.max").read_text().strip() == "64"
assert Path("/sys/fs/cgroup/memory.max").read_text().strip() == str(64*1024*1024)
assert not os.access("/app", os.W_OK)
assert not os.access("/", os.W_OK)
assert not os.path.exists("/var/run/docker.sock")
assert not os.path.exists("/run/podman/podman.sock")
print("isolation probes passed", flush=True)
import time
time.sleep(30)
""")
        args = [str(repo), "--memory", "64", "--seconds", "4"]
        review = run("plan", *args)["review_id"]
        assert "error" in run("try", str(repo), "--approve", review, ok=False)
        sid = run("try", *args, "--approve", review)["id"]
        try:
            assert "isolation probes passed" in run("logs", sid)
            until = time.monotonic()+12
            while time.monotonic() < until:
                status = run("ps")[0]
                if status["observed"] == "exited":
                    break
                time.sleep(.2)
            assert status["observed"] == "exited", status
        finally:
            run("destroy", sid)
        assert secret.read_text() == "SYNTHETIC TEST DATA"
        print("canary, changed approval, cgroup and timeout checks passed", flush=True)

        script.write_text("raise RuntimeError('controlled startup failure')\n")
        for missing_wheel in (False, True):
            if missing_wheel:
                (repo/"wheels").mkdir()
                (repo/"wheels"/"dummy.whl").write_bytes(b"fixture")
                (repo/"requirements.txt").write_text("missing-fixture==1.0")
            review = run("plan", str(repo))["review_id"]
            result = run("try", str(repo), "--approve", review, ok=False)
            assert "error" in result
            state, = run("ps")
            assert state["phase"] == "failed", state
            assert state["exit_code"], state
            run("destroy", state["id"])
        print("startup failure and offline install failure recovered", flush=True)
