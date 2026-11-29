"""Bounded source acquisition. Data stays in memory until policy approval."""
import gzip
import hashlib
import io
import json
import os
import re
import signal
import stat
import tarfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

LIMIT = 16 * 1024 * 1024
FILE_LIMIT = 2 * 1024 * 1024
COUNT = 2048
SKIP = {"node_modules", "__pycache__", "target", "venv"}
NAME = re.compile(r"[A-Za-z0-9_.@+ -]{1,120}")
REPO = re.compile(r"(?:https://github\.com/)?([A-Za-z0-9-]{1,39})/([A-Za-z0-9_.-]{1,100})/?")
MANIFESTS = {"package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock",
             "pyproject.toml", "requirements.txt", "Pipfile", "poetry.lock", "uv.lock",
             "Dockerfile", "quarantine.toml", "compose.yaml", ".nvmrc"}
EXTENSIONS = {".py", ".js", ".mjs", ".cjs", ".ts", ".html", ".css", ".whl"}


class Error(ValueError):
    pass


@dataclass
class Snapshot:
    origin: str
    commit: str | None
    files: dict[str, bytes]

    def digest(self):
        h = hashlib.sha256()
        for path, data in sorted(self.files.items()):
            h.update(path.encode() + b'\0' + hashlib.sha256(data).digest())
        return h.hexdigest()


@contextmanager
def deadline(seconds):
    def expired(*_):
        raise TimeoutError("Source acquisition exceeded its time limit")
    previous = signal.signal(signal.SIGALRM, expired)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


def checked(name):
    if not NAME.fullmatch(name) or name in {".", ".."}:
        raise Error("Unsafe source path component")
    return name


def ignored(name):
    return (name.startswith(".") and name != ".nvmrc") or name in SKIP


def wanted(name):
    return name in MANIFESTS or Path(name).suffix in EXTENSIONS


def local(root):
    files = {}
    entries = total = 0
    def visit(fd, prefix):
        nonlocal entries, total
        with os.scandir(fd) as scan:
            for item in scan:
                entries += 1
                if entries > COUNT or len(prefix) > 24:
                    raise Error("Source tree exceeds entry or depth limit")
                name = item.name
                if ignored(name):
                    continue
                path = "/".join((*prefix, checked(name)))
                info = item.stat(follow_symlinks=False)
                flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
                if stat.S_ISDIR(info.st_mode):
                    child = os.open(name, flags | os.O_DIRECTORY, dir_fd=fd)
                    try:
                        visit(child, (*prefix, name))
                    finally:
                        os.close(child)
                elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise Error("Links and special files are unsupported")
                elif wanted(name):
                    with os.fdopen(os.open(name, flags, dir_fd=fd), "rb") as f:
                        actual = os.fstat(f.fileno())
                        if not stat.S_ISREG(actual.st_mode) or actual.st_nlink != 1:
                            raise Error("Source file changed during acquisition")
                        data = f.read(FILE_LIMIT + 1)
                    total += len(data)
                    if len(data) > FILE_LIMIT or total > LIMIT:
                        raise Error("Source exceeds byte limit")
                    files[path] = data
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        visit(fd, ())
    finally:
        os.close(fd)
    return Snapshot("local", None, files)


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise Error("Unexpected redirect during source acquisition")


def fetch(url, limit):
    with build_opener(ProxyHandler({}), Direct()).open(url, timeout=8) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise Error("Download exceeds byte limit")
    return data


def unpack(data):
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as f:
        raw = f.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise Error("Expanded archive exceeds byte limit")
    files = {}
    seen = set()
    root = None
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tar:
        for i, obj in enumerate(tar):
            parts = [checked(n) for n in obj.name.split("/")]
            if root is None:
                root = parts[0]
            if i >= COUNT or len(parts) > 25 or parts[0] != root or obj.name in seen:
                raise Error("Invalid archive structure")
            seen.add(obj.name)
            if not (obj.isdir() or obj.type in (tarfile.REGTYPE, tarfile.AREGTYPE)) or obj.sparse:
                raise Error("Archive contains link or special entry")
            if obj.isdir() or any(ignored(n) for n in parts[1:]):
                continue
            if len(parts) < 2 or obj.size > FILE_LIMIT:
                raise Error("Invalid archive file")
            if wanted(parts[-1]):
                files["/".join(parts[1:])] = tar.extractfile(obj).read()
    return files


def acquire(locator, ref=None):
    with deadline(30):
        if Path(locator).is_dir() and not locator.startswith("https://"):
            if ref:
                raise Error("--ref is for GitHub sources")
            return local(locator)
        match = REPO.fullmatch(locator)
        if not match or match[2] in {".", ".."}:
            raise Error("Specify a local project directory or public GitHub owner/repo")
        repo = "/".join(match.groups())
        ref = ref or "HEAD"
        if not re.fullmatch(r"[A-Za-z0-9_./-]{1,200}", ref) or ".." in ref or ref.startswith("/"):
            raise Error("Invalid Git reference")
        url = f"https://api.github.com/repos/{repo}/commits/{quote(ref, safe='')}"
        meta = json.loads(fetch(url, FILE_LIMIT))
        sha = meta.get("sha") if isinstance(meta, dict) else None
        if not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{40}", sha):
            raise Error("GitHub did not return an immutable commit")
        data = fetch(f"https://codeload.github.com/{repo}/tar.gz/{sha}", LIMIT)
        return Snapshot(repo, sha, unpack(data))
