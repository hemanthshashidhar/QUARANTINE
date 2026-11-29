"""Run the explicitly authorized public sample and record actual command output."""
import json
import os
import select
import subprocess
import tempfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = str(ROOT/"quarantine")
SOURCE = "Azure-Samples/python-docs-hello-world"
SHA = "88e10137a9c852d02b3ca4b0a5cac46c419b55d9"
args = [SOURCE, "--ref", SHA]
times = {}
events = []
origin = time.monotonic()


def emit(text):
    events.append([round(time.monotonic()-origin, 4), "o", text.replace("\n", "\r\n")+"\r\n"])


def command(*argv, json_output=True, show=True):
    emit("$ quarantine " + " ".join(argv))
    t = time.monotonic()
    p = subprocess.run([CLI, *argv, *(["--json"] if json_output else [])],
                       capture_output=True, text=True, timeout=120)
    times[" ".join(argv[:2]) if argv[0] == "cache" else argv[0]] = round(time.monotonic()-t, 3)
    if p.returncode:
        raise RuntimeError(p.stderr)
    if show:
        emit(p.stdout.rstrip())
    return json.loads(p.stdout) if json_output else p.stdout


def exercise():
    plan = command("plan", *args, show=False)
    times["plan_initial"] = times["plan"]
    assert plan["plan"]["commit"] == SHA and plan["plan"]["artifacts"]
    assert not plan["plan"]["blockers"] and "flask" in plan["plan"]["framework_hints"]
    command("inspect", *args, json_output=False)
    session = command("try", *args, "--approve", plan["review_id"])
    sid = session["id"]
    try:
        t = time.monotonic()
        emit("$ quarantine preview " + sid)
        with subprocess.Popen([CLI, "preview", sid], stdout=subprocess.PIPE, text=True) as preview:
            try:
                assert select.select([preview.stdout], [], [], 10)[0]
                url = preview.stdout.readline().strip()
                emit(url)
                with urllib.request.urlopen(url, timeout=8) as r:
                    body = r.read(1024).decode()
                    assert r.status == 200 and body == "Hello, World!", (r.status, body)
                    http = {"status": r.status, "body": body}
                    emit(f"HTTP {r.status}\n{body}")
            finally:
                preview.terminate()
        times["preview_and_get"] = round(time.monotonic()-t, 3)
        logs = command("logs", sid)
        stats = command("stats", sid)
        assert "Successfully installed" in logs and "GET / HTTP" in logs and stats
        capsule = Path(os.environ["XDG_STATE_HOME"])/"exported.json"
        capsule.write_text(json.dumps(command("export", sid, show=False)))
        assert command("plan", SOURCE, "--capsule", str(capsule), show=False) == plan
        retained = command("cache", "list", show=False)
        assert len(retained["cached"]) == 7
    finally:
        command("destroy", sid)
    assert command("ps") == []
    cold = times["try"]
    warm = command("try", SOURCE, "--capsule", str(capsule), "--approve", plan["review_id"])
    try:
        assert warm["observed"] == "running"
        warm_time = times["try"]
    finally:
        command("destroy", warm["id"])
    assert command("cache", "prune", "--dry-run", show=False) == retained
    pruned = command("cache", "prune", show=False)
    assert pruned["bytes"] == retained["bytes"]
    assert command("cache", "list", show=False)["bytes"] == 0
    assert command("ps") == []
    times["try_cold_wheels"] = cold
    times["try_warm_wheels"] = warm_time
    return dict(commit=SHA, date=datetime.now(timezone.utc).isoformat(), plan=plan, session=sid,
                http=http, stats=stats, logs=logs, wheel_cache_bytes=retained["bytes"], timings_seconds=times, post_destroy_sessions=[])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="quarantine-public-test-") as private:
        os.environ["XDG_STATE_HOME"] = private
        try:
            result = exercise()
            (ROOT/"evidence/azure-sample.json").write_text(json.dumps(result, indent=2)+"\n")
            header = {"version": 2, "width": 112, "height": 36, "title": "QUARANTINE / Flask offline run"}
            (ROOT/"evidence/azure-sample.cast").write_text("\n".join(json.dumps(x) for x in [header, *events])+"\n")
            print(json.dumps({k: result[k] for k in ("commit", "http", "stats", "timings_seconds")}, indent=2))
        finally:
            for state in command("ps"):
                print(command("logs", state["id"]))
                command("destroy", state["id"])
