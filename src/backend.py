"""Rootless Podman lifecycle. No host shell or repository-derived Podman flags."""
import contextlib
import fcntl
import json
import os
import re
import secrets
import shlex
import shutil
import subprocess
import time
from pathlib import Path

from source import Error, deadline
from cache import acquire_wheel

LABEL = "io.quarantine.session"
SID = re.compile(r"q-[0-9a-f]{24}")
# Trusted entry point runs before the application, from a fixed working directory.
# Fail closed when effective controls differ from the reviewed offline policy.
GUARD = r'''
set -eu
deny() { echo "isolation verification failed: $1" >&2; exit 125; }
test "$(id -u)" = 65534 || deny uid
test "$(cat /sys/fs/cgroup/memory.max)" = "$Q_MEMORY" || deny memory
test "$(cat /sys/fs/cgroup/memory.swap.max)" = 0 || deny swap
test "$(cat /sys/fs/cgroup/pids.max)" = "$Q_PIDS" || deny pids
awk -v n="$Q_CPU" '$1 != "max" && $1 == n*$2 {ok=1} END{exit !ok}' /sys/fs/cgroup/cpu.max || deny cpu
test "$(ls /sys/class/net)" = lo || deny network
grep -Eq '^NoNewPrivs:[[:space:]]+1$' /proc/self/status || deny nnp
grep -Eq '^Seccomp:[[:space:]]+2$' /proc/self/status || deny seccomp
grep -Eq '^Cap(Bnd):[[:space:]]+0+$' /proc/self/status || deny capabilities
grep -q ':container_t:' /proc/self/attr/current || deny selinux
awk '$5=="/" && $6~/^ro,/ {root=1} $5=="/app" && $6~/^ro,/ {app=1} END{exit !(root && app)}' /proc/self/mountinfo || deny mounts
test -z "$(ls -A /run/secrets 2>/dev/null)" || deny secrets
# INSERT_OFFLINE_BUILD
cd /app
: > /tmp/.quarantine-ready
exec /usr/bin/env -i PATH=/usr/local/bin:/usr/bin:/bin HOME=/tmp PYTHONPATH=/tmp/site PORT="$Q_PORT" "$@"
'''


def pod_env():
    env = {k: os.environ[k] for k in ("HOME", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS") if k in os.environ}
    env["PATH"] = "/usr/bin:/bin"
    return env


def pod(*args, timeout=20, check=True, data=None):
    p = subprocess.run(["/usr/bin/podman", "--remote=false", *args], input=data, capture_output=True,
                       env=pod_env(), cwd="/", timeout=timeout)
    if check and p.returncode:
        raise Error(p.stderr[:1500].decode(errors="replace").strip() or "Podman command failed")
    return p


def capabilities():
    info = json.loads(pod("info", "--format", "{{json .Host}}").stdout)
    sec = info["security"]
    if not (sec["rootless"] and sec["seccompEnabled"] and sec["selinuxEnabled"]
            and Path("/sys/fs/selinux/enforce").read_text().strip() == "1"
            and info["cgroupVersion"] == "v2"
            and {"cpu", "memory", "pids"}.issubset(info["cgroupControllers"])):
        raise Error("Requires rootless Podman, enforcing SELinux, seccomp and delegated v2 cpu/memory/pids")
    return {"rootless": True, "seccomp": True, "selinux_enforcing": True,
            "controllers": info["cgroupControllers"], "kernel": info["kernel"], "arch": info["arch"]}


def root():
    path = Path(os.environ.get("XDG_STATE_HOME", Path.home()/".local/state")) / "quarantine"
    if not path.is_absolute():
        raise Error("State directory must be absolute")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    s = path.lstat()
    if path.is_symlink() or s.st_uid != os.getuid() or s.st_mode & 0o077:
        raise Error("Session storage requires a private directory owned by this user")
    return path


@contextlib.contextmanager
def lock():
    with (root()/".lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def folder(sid):
    if not SID.fullmatch(sid):
        raise Error("Invalid session identifier")
    path = root()/sid
    if path.is_symlink() or not path.is_dir():
        raise Error("Unknown session")
    return path


def record(path, state):
    tmp = path/"state.tmp"
    tmp.write_text(json.dumps(state))
    tmp.replace(path/"state.json")


def container(sid):
    exists = pod("container", "exists", sid, check=False)
    if exists.returncode == 1:
        return None
    if exists.returncode:
        raise Error("Cannot verify container existence")
    c = json.loads(pod("container", "inspect", sid).stdout)[0]
    if c["Config"]["Labels"].get(LABEL) != sid or c["Name"].lstrip("/") != sid:
        raise Error("Container ownership mismatch")
    return c


def start(snapshot, plan, progress=lambda message: None):
    if plan["blockers"] or not plan["startup"]:
        raise Error("Only supported, reviewed plans may start")
    caps = capabilities()
    progress("Rootless Podman, SELinux, seccomp and cgroup delegation verified")
    if plan["artifacts"] and caps["arch"] != "amd64":
        raise Error("Curated Flask wheels currently require x86-64")
    if pod("image", "exists", plan["image"], check=False).returncode:
        raise Error("Cache the reviewed base image first with: podman pull " + plan["image"])
    if len(sessions()) >= 4:
        raise Error("Four sessions retained. Destroy a session first")
    sid = "q-" + secrets.token_hex(12)
    path = root()/sid
    path.mkdir(mode=0o700)
    state = {"id": sid, "phase": "preparing", "plan": plan, "created": time.time()}
    record(path, state)
    try:
        app = path/"app"
        app.mkdir()
        for name, data in snapshot.files.items():
            target = app/name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o444)
        if plan["artifacts"]:
            progress("Acquiring and verifying the reviewed wheels")
            wheel_dir = app/".quarantine-wheels"
            wheel_dir.mkdir()
            with deadline(60):
                for artifact in plan["artifacts"]:
                    data = acquire_wheel(root(), artifact)
                    wheel = wheel_dir/artifact["filename"]
                    wheel.write_bytes(data)
                    wheel.chmod(0o444)
        for parent, _, _ in os.walk(app):
            Path(parent).chmod(0o755)
        policy = plan["policy"]
        mib = str(policy["memory_mib"]) + "m"
        build = " && ".join(shlex.join(step) for step in plan["build"])
        guard = GUARD.replace("# INSERT_OFFLINE_BUILD", build)
        args = ["create", "--pull=never", "--name", sid, "--label", LABEL + "=" + sid,
                "--network=none", "--pid=private", "--ipc=private", "--uts=private",
                "--user", "65534:65534", "--cap-drop=all", "--security-opt=no-new-privileges",
                "--security-opt=mask=/run/secrets", "--http-proxy=false", "--unsetenv-all",
                "--image-volume=ignore", "--read-only", "--read-only-tmpfs=false",
                "--tmpfs", f"/tmp:rw,nosuid,nodev,noexec,size={policy['scratch_mib']}m,mode=1777",
                "--shm-size=4m", "--memory", mib, "--memory-swap", mib, "--cpus", str(policy["cpus"]),
                "--pids-limit", str(policy["pids"]), "--timeout", str(policy["seconds"]),
                "--log-driver=k8s-file", "--log-opt=max-size=256kb", "--stop-timeout=2",
                "--volume", str(app) + ":/app:ro,Z", "--workdir=/", "--entrypoint=/bin/sh",
                "--env", "Q_MEMORY=" + str(policy["memory_mib"]*1024*1024),
                "--env", "Q_CPU=" + str(policy["cpus"]), "--env", "Q_PIDS=" + str(policy["pids"]),
                "--env", "Q_PORT=" + str(plan["preview_port"] or 8000),
                plan["image"], "-c", guard, "guard", *plan["startup"]]
        state["phase"] = "starting"
        record(path, state)
        progress("Creating read-only environment with networking disabled")
        pod(*args)
        c = container(sid)
        if not c or any(m["Destination"] != "/app" or m.get("RW") for m in c["Mounts"]
                        if m["Type"] != "tmpfs"):
            raise Error("Unexpected container mounts")
        progress("Starting the isolation guard" + (" and offline installation" if plan["build"] else ""))
        pod("start", c["Id"])
        # A guard exit is observable even for terminal apps that finish immediately.
        for _ in range(50):
            c = container(sid)
            if not c["State"]["Running"]:
                if c["State"]["ExitCode"]:
                    raise Error("Process failed: " + logs(sid))
                if plan["preview_port"]:
                    raise Error("Web process exited before readiness")
                break
            if plan["preview_port"]:
                if healthy(c["Id"], plan["preview_port"]):
                    break
            else:
                # Verify the trusted guard has handed control to the application.
                check = pod("exec", c["Id"], "/bin/sh", "-c", "test -f /tmp/.quarantine-ready", check=False)
                if check.returncode == 0:
                    break
            time.sleep(.1)
        else:
            raise Error("Startup verification timed out")
        c = container(sid)
        if not c or (not c["State"]["Running"] and c["State"]["ExitCode"]):
            raise Error("Process exited during startup: " + logs(sid))
        state["phase"] = "running" if c["State"]["Running"] else "stopped"
        record(path, state)
        progress("HTTP readiness check passed" if plan["preview_port"] else "Process state verified")
    except BaseException as exc:
        state["phase"] = "failed"
        record(path, state)
        owned = container(sid)
        if owned and owned["State"]["Running"]:
            pod("stop", owned["Id"])
        if isinstance(exc, Exception):
            raise Error(f"{exc} (recover with quarantine destroy {sid})") from exc
        raise
    return state


def healthy(cid, port):
    # wget runs in the offline namespace and discards the response body.
    return pod("exec", cid, "/bin/busybox", "wget", "-T", "1", "-O", "/dev/null",
               f"http://127.0.0.1:{port}/", check=False, timeout=4).returncode == 0


def sessions():
    return sorted(p.name for p in root().iterdir() if SID.fullmatch(p.name))


def status(sid):
    path = folder(sid)
    state = json.loads((path/"state.json").read_text()) if (path/"state.json").exists() else {}
    c = container(sid)
    phase = state.get("phase", "interrupted")
    if phase == "running" and c and not c["State"]["Running"]:
        phase = "stopped" if c["State"]["ExitCode"] == 0 or state.get("stop_requested") else "failed"
    return dict(id=sid, phase=phase, observed=c["State"]["Status"] if c else "absent",
                exit_code=c["State"]["ExitCode"] if c and not c["State"]["Running"] else None)


def logs(sid):
    folder(sid)
    c = container(sid)
    if not c:
        raise Error("No container logs available")
    p = pod("logs", "--tail=100", c["Id"])
    return (p.stdout + p.stderr)[-65536:].decode(errors="replace")


def destroy(sid):
    path = folder(sid)
    c = container(sid)
    if c:
        pod("rm", "--force", c["Id"])
    if container(sid):
        raise Error("Container still present; retaining state for recovery")
    shutil.rmtree(path)
    if path.exists():
        raise Error("Session storage still present")
