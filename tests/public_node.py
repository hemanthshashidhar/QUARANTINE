"""Opt-in trial of the reviewed public Node notes server through the shipped CLI."""
import json
import os
import select
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lifecycle import CLI, ROOT, run

SOURCE = "Bitshank-2338/devweekends-nodejs-fundamentals"
COMMIT = "f3852cfe2150210acc4fb39b9212e03cb7c21754"


def exercise():
    args = [SOURCE, "--ref", COMMIT, "--port", "3000"]
    review = run("plan", *args)
    plan = review["plan"]
    assert plan["commit"] == COMMIT and not plan["blockers"]
    assert plan["startup"] == ["/usr/local/bin/node", "/app/src/server.js"]
    assert not plan["build"] and not plan["artifacts"]
    assert plan["policy"]["network"] == plan["policy"]["build_network"] == "none"
    began = time.monotonic()
    state = run("try", *args, "--approve", review["review_id"])
    ready = round(time.monotonic() - began, 3)
    sid = state["id"]
    with subprocess.Popen([CLI, "preview", sid], stdout=subprocess.PIPE, text=True) as preview:
        try:
            assert select.select([preview.stdout], [], [], 15)[0], "Preview did not start"
            url = preview.stdout.readline().strip()
            assert url.startswith("http://127.0.0.1:")
            client = build_opener(ProxyHandler({}))
            with client.open(url, timeout=10) as response:
                html = response.read()
                assert response.status == 200 and b"<html" in html.lower()
                homepage = {"status": response.status, "bytes": len(html)}
            with client.open(url+"api/info", timeout=10) as response:
                info = json.load(response)
                assert response.status == 200 and info["project"] == "Node.js Fundamentals"
                assert info["nodeVersion"].startswith("v22.")
        finally:
            preview.terminate()
    logs = run("logs", sid)
    metrics = run("stats", sid)
    began = time.monotonic()
    run("destroy", sid)
    cleanup = round(time.monotonic() - began, 3)
    assert not run("ps")
    return dict(source=SOURCE, commit=COMMIT, review_id=review["review_id"], session=sid,
                homepage=homepage, api_info=info, logs=logs, metrics=metrics,
                startup_seconds=ready, destroy_seconds=cleanup, retained_sessions=[])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="quarantine-node-trial-") as private:
        os.environ["XDG_STATE_HOME"] = private
        try:
            evidence = exercise()
            (ROOT/"evidence/public-node.json").write_text(json.dumps(evidence, indent=2)+"\n")
            print(json.dumps(evidence, indent=2))
        finally:
            for state in run("ps"):
                run("destroy", state["id"])
