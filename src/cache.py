"""Private content-addressed cache for the curated dependency wheel set."""
import hashlib
import os
import tempfile
from pathlib import Path

from flask_wheels import WHEELS
from source import Error, fetch


def cache_path(state):
    directory = state/"wheels-v1"
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or directory.stat().st_mode & 0o077:
        raise Error("Wheel cache must be a private directory")
    return directory


def verified(data, artifact):
    return len(data) == artifact["size"] and hashlib.sha256(data).hexdigest() == artifact["sha256"]


def acquire_wheel(state, artifact):
    directory = cache_path(state)
    path = directory/artifact["sha256"]
    if path.exists():
        with path.open("rb") as f:
            data = f.read(artifact["size"]+1)
        if verified(data, artifact):
            return data
        raise Error("Cached wheel failed verification. Use quarantine cache prune to remove it")
    data = fetch(artifact["url"], artifact["size"])
    if not verified(data, artifact):
        raise Error("Dependency artifact failed integrity check")
    with tempfile.NamedTemporaryFile(dir=directory, prefix=".download-", delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
    return data


def inventory(state, prune=False):
    directory = cache_path(state)
    entries = []
    for artifact in WHEELS:
        path = directory/artifact["sha256"]
        if path.is_file() and not path.is_symlink():
            entries.append({"wheel": artifact["filename"], "bytes": path.stat().st_size})
            if prune:
                path.unlink()
    return {"removed" if prune else "cached": entries, "bytes": sum(r["bytes"] for r in entries),
            "base_images": "managed by Podman; retained"}
