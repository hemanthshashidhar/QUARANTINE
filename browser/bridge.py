#!/usr/bin/python3 -I
"""One native-messaging request per process. Never accepts commands or approval."""
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parents[1]/"quarantine"
MAX = 2048


def handle(msg):
    if not isinstance(msg, dict) or not isinstance(msg.get("repo"), str):
        raise ValueError("Invalid request")
    repo = msg["repo"]
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100}", repo) or repo.split("/")[1] in {".", ".."}:
        raise ValueError("Invalid GitHub repository")
    url = "https://github.com/" + repo
    if msg.get("op") == "plan" and set(msg) == {"op", "repo"}:
        result = subprocess.run([CLI, "plan", url, "--json"], capture_output=True, cwd="/", timeout=35)
        if result.returncode:
            raise ValueError("Public repository review failed: " + result.stderr[:300].decode(errors="replace"))
        return json.loads(result.stdout)
    if (msg.get("op") == "terminal" and set(msg) == {"op", "repo", "commit"} and
            isinstance(msg["commit"], str) and re.fullmatch("[a-f0-9]{40}", msg["commit"])):
        if not Path("/usr/bin/ptyxis").is_file():
            raise ValueError("Install Ptyxis or use the displayed terminal command")
        terminal = subprocess.Popen(["/usr/bin/ptyxis", "--new-window", "--", CLI, "try", url, "--ref", msg["commit"]],
                         cwd="/", stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            if terminal.wait(timeout=.35):
                raise ValueError("Ptyxis could not open a window. Use the terminal command")
        except subprocess.TimeoutExpired:
            pass
        return {"requested": "terminal-review"}
    raise ValueError("Unsupported native message")


def main():
    try:
        size, = struct.unpack("=I", sys.stdin.buffer.read(4))
        if not 0 < size <= MAX:
            raise ValueError("Invalid native message size")
        raw = sys.stdin.buffer.read(size)
        if len(raw) != size:
            raise ValueError("Incomplete native message")
        result = handle(json.loads(raw))
    except (ValueError, OSError, subprocess.SubprocessError, struct.error, RecursionError) as error:
        result = {"error": str(error)}
    data = json.dumps(result).encode()
    sys.stdout.buffer.write(struct.pack("=I", len(data)) + data)


if __name__ == "__main__":
    main()
