"""Compile repository evidence to an offline execution plan."""
import hashlib
import json
import re
import tomllib
from dataclasses import asdict, dataclass

from source import Error, MANIFESTS
from flask_wheels import WHEELS

# Major version shipped by the pinned Node image below.
NODE_MAJOR = 22
IMAGES = {
    "Python": "docker.io/library/python@sha256:9ef1a599f863231c3d91e941389bfdc4a2d6070557243d54df1a4e57015b960e",
    "Node.js": "docker.io/library/node@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a",
}


@dataclass(frozen=True)
class Policy:
    network: str = "none"
    build_network: str = "none"
    filesystem: str = "read-only managed snapshot"
    scratch_mib: int = 16
    memory_mib: int = 256
    cpus: int = 1
    pids: int = 64
    seconds: int = 300
    host_credentials: bool = False
    host_devices: bool = False


def identity(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def compile_plan(snapshot, port=None, policy=None):
    policy = policy or Policy()
    files = snapshot.files
    manifests = sorted(MANIFESTS.intersection(files))
    python = any(p.endswith(".py") for p in files) or "pyproject.toml" in files
    node = "package.json" in files
    language = "Node.js" if node else "Python" if python else "unknown"
    blockers = []
    if node and python:
        blockers.append("Mixed runtimes require manual review")
    if port is not None and not 1024 <= port <= 65535:
        raise Error("Preview port must be between 1024 and 65535")
    command = []
    lifecycle = []
    requirement = None
    dependency = False
    install = "none"
    build = []
    artifacts = []
    evidence = "no supported entry point"
    if node:
        pkg = json.loads(files["package.json"])
        if not isinstance(pkg, dict):
            raise Error("Invalid package.json object")
        scripts = pkg.get("scripts", {})
        engines = pkg.get("engines", {})
        if not isinstance(scripts, dict) or not isinstance(engines, dict):
            raise Error("Invalid scripts or engines in package.json")
        lifecycle = sorted(set(scripts) & {"preinstall", "install", "postinstall", "prepare"})
        requirement = engines.get("node")
        dependency = any(pkg.get(k) for k in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"))
        match = re.fullmatch(r"node (?:\./)?([A-Za-z0-9_/-]+\.(?:js|cjs|mjs))", str(scripts.get("start", "")))
        if match and match[1] in files:
            command = ["/usr/local/bin/node", "/app/" + match[1]]
            evidence = "explicit package.json start script"
        elif not scripts.get("start") and "index.js" in files:
            command = ["/usr/local/bin/node", "/app/index.js"]
            evidence = "inferred from index.js"
        if any(k in scripts for k in ("prestart", "poststart", "build")):
            blockers.append("Build or start lifecycle hooks need a build adapter")
    elif python:
        metadata = tomllib.loads(files.get("pyproject.toml", b"").decode())
        project = metadata.get("project", {})
        if not isinstance(project, dict):
            raise Error("Invalid pyproject project table")
        requirement = project.get("requires-python")
        dependency = bool(files.get("requirements.txt", b"").strip() or
                          any(k in files for k in ("Pipfile", "pyproject.toml", "uv.lock", "poetry.lock")))
        candidates = [p for p in ("main.py", "app.py", "__main__.py", "manage.py") if p in files]
        if len(candidates) == 1:
            command = ["/usr/local/bin/python3", "-B", "/app/" + candidates[0]]
            evidence = "inferred from " + candidates[0]
        elif candidates:
            blockers.append("Ambiguous Python entry points: " + ", ".join(candidates))
    if language == "Python" and dependency and set(manifests).isdisjoint(
            {"Pipfile", "pyproject.toml", "uv.lock", "poetry.lock"}):
        requirements = [line.strip() for line in files.get("requirements.txt", b"").splitlines()
                        if line.strip() and not line.lstrip().startswith(b"#")]
        vendored = any(re.fullmatch(r"wheels/[A-Za-z0-9_.+-]+\.whl", name) for name in files)
        wheel_dir = None
        if requirements and vendored and all(re.fullmatch(rb"[A-Za-z0-9_.-]+==[A-Za-z0-9_.+-]+", r)
                                            for r in requirements):
            install = "vendored wheels into disposable scratch"
            wheel_dir = "/app/wheels"
        elif [r.lower() for r in requirements] in ([b"flask"], [b"flask==3.1.3"]):
            artifacts = WHEELS
            wheel_dir = "/app/.quarantine-wheels"
            install = "verified Flask wheels into disposable scratch"
            app = files.get("app.py", b"")
            if (re.search(rb"(?m)^from flask import Flask\s*$", app)
                    and re.search(rb"(?m)^app\s*=\s*Flask\(", app)):
                port = port or 8000
                command = ["/usr/local/bin/python3", "-B", "-m", "flask", "--app", "app:app",
                           "run", "--no-debugger", "--no-reload", "--host=127.0.0.1", f"--port={port}"]
                evidence = "inferred Flask WSGI object app:app"
        if wheel_dir:
            build = [["/usr/local/bin/python3", "-I", "-m", "pip", "--isolated", "install",
                      "--no-index", "--find-links=" + wheel_dir, "--only-binary=:all:", "--no-cache-dir",
                      "--no-compile", "--disable-pip-version-check", "--target=/tmp/site",
                      "-r", "/app/requirements.txt"]]
    if node and "node" in engines:
        minimum = re.fullmatch(r">= *(0|[1-9][0-9]{0,3})", requirement.strip()) if isinstance(requirement, str) else None
        if minimum is None:
            blockers.append("Unsupported Node version constraint (supported form: >=18)")
        elif int(minimum[1]) > NODE_MAJOR:
            blockers.append(f"Required Node major exceeds pinned Node {NODE_MAJOR}")
    elif requirement:
        blockers.append("Declared runtime version constraint needs validation")
    if dependency and not build:
        blockers.append("Dependency preparation requires a supported build policy")
    if not command:
        blockers.append("No supported startup command")
    text = b"\n".join(data for name, data in files.items() if not name.endswith(".whl"))
    frameworks = [name for name in ("fastapi", "flask", "django", "streamlit", "express", "next", "vite")
                  if re.search(rb"\b" + name.encode() + rb"\b", text, re.I)]
    env = sorted(set(m.decode() for m in re.findall(
        rb"""(?:os\.environ\[["']|process\.env\.)([A-Z][A-Z0-9_]{0,80})""", text)))
    missing = set(env) - {"PATH", "HOME", "PORT"}
    if missing:
        blockers.append("Application references unavailable environment names")
    return dict(version=1, source=snapshot.origin, commit=snapshot.commit,
                snapshot=snapshot.digest(), files=len(files), runtime=language, framework_hints=frameworks,
                manifests=manifests, runtime_requirement=requirement, lifecycle_scripts=lifecycle,
                image=IMAGES.get(language), install=install, build=build, artifacts=artifacts, startup=command,
                detection=evidence, env_names=env, requested={"dependency_install": dependency, "preview_port": port},
                policy=asdict(policy), preview_port=port, health="HTTP GET /" if port else "process state only",
                cleanup="remove container, snapshot and session record; retain base image",
                limitation="Rootless containers share the host kernel", blockers=blockers)
