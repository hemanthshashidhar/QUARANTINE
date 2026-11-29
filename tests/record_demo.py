"""Record a real PTY session for the authorized public Flask example."""
import fcntl
import json
import os
import pty
import re
import select
import struct
import subprocess
import tempfile
import termios
import time
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
SHA = "88e10137a9c852d02b3ca4b0a5cac46c419b55d9"


def record(private):
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 42, 116, 0, 0))
    env = {k: os.environ[k] for k in ("HOME", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS") if k in os.environ}
    env.update(PATH=str(ROOT)+":/usr/bin:/bin", TERM="dumb", HISTFILE="/dev/null", PS1="trial $ ",
               XDG_STATE_HOME=private)
    shell = subprocess.Popen(["/bin/bash", "--noprofile", "--norc", "-i"], stdin=slave, stdout=slave,
                             stderr=slave, cwd=ROOT, env=env, start_new_session=True)
    os.close(slave)
    start = time.monotonic()
    events = []
    def until(pattern, timeout=90):
        deadline = time.monotonic()+timeout
        collected = b""
        while not re.search(pattern, collected):
            if time.monotonic() > deadline or not select.select([master], [], [], 2)[0]:
                if time.monotonic() > deadline or shell.poll() is not None:
                    raise RuntimeError("Recording timed out: "+repr(collected[-400:]))
                continue
            data = os.read(master, 8192)
            events.append([round(time.monotonic()-start, 4), "o", data.decode(errors="replace")])
            collected += data
        return collected
    def line(cmd):
        os.write(master, cmd.encode()+b"\n")
    prompt = rb"trial \$ $"
    try:
        until(prompt)
        line("quarantine try Azure-Samples/python-docs-hello-world --ref "+SHA)
        until(rb"\[y/N\] $")
        line("y")
        out = until(prompt)
        sid = re.search(rb"Session (q-[0-9a-f]{24}) +running", out)[1].decode()
        line("quarantine preview "+sid+" &")
        endpoint = re.search(rb"http://127\.0\.0\.1:[0-9]+/", until(rb"http://127\.0\.0\.1:[0-9]+/"))[0].decode()
        with urlopen(endpoint, timeout=6) as response:
            assert response.status == 200 and response.read() == b"Hello, World!"
        line("curl --silent --show-error --include "+endpoint)
        assert b"Hello, World!" in until(prompt)
        for cmd in ("logs "+sid, "stats "+sid, "destroy "+sid, "ps"):
            line("quarantine "+cmd)
            until(prompt)
        line("exit")
        shell.wait(timeout=5)
    finally:
        shell.kill()
        shell.wait()
        os.close(master)
        rows = json.loads(subprocess.check_output([ROOT/"quarantine", "ps", "--json"], env=env))
        for row in rows:
            subprocess.run([ROOT/"quarantine", "destroy", row["id"]], env=env, check=True)
    header = {"version":2, "width":116, "height":42, "title":"QUARANTINE · public Flask trial",
              "env":{"TERM":"dumb"}}
    (ROOT/"evidence/terminal.cast").write_text("\n".join(json.dumps(x) for x in [header,*events])+"\n")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="quarantine-recording-") as private:
        record(private)
