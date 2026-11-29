"""QUARANTINE command line."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
import tarfile
import time

import backend as b
from cache import inventory
from plan import Policy, compile_plan, identity
from preview import serve
from source import Error, acquire


def safe(value):
    return "".join(c if 32 <= ord(c) <= 126 or c == "\n" else ascii(c)[1:-1] for c in str(value))


def review(p):
    rows = [
        ("Source", p["source"] + "  " + (p["commit"] or p["snapshot"][:16])),
        ("Runtime", p["runtime"] + "  /  " + p["detection"]),
        ("Start", " ".join(p["startup"]) or "undetermined"),
        ("Runtime image", p["image"] or "unavailable"),
        ("Build", p["install"]),
        ("Artifact acquisition", f"{len(p['artifacts'])} digest-pinned PyPI wheels" if p["artifacts"] else "none"),
        ("Build / runtime network", "denied / denied"),
        ("Host files and credentials", "denied"),
        ("Writable storage", "16 MiB scratch + 4 MiB shared memory"),
        ("Budget", "{memory_mib} MiB RAM   {cpus} CPU   {pids} PIDs   {seconds} seconds".format(**p["policy"])),
        ("Preview", f"read-only HTTP relay to port {p['preview_port']}" if p["preview_port"] else "disabled"),
        ("Observability", p["health"]),
        ("Review ID", identity(p)),
    ]
    lines = ["QUARANTINE    /    PERMISSION REVIEW", ""]
    lines.extend(f"  {key:<27} {value}" for key, value in rows)
    if p["artifacts"]:
        lines.extend("  wheel  " + artifact["filename"] for artifact in p["artifacts"])
    lines.extend(["", "  " + p["limitation"]])
    lines.extend("  BLOCKED   " + msg for msg in p["blockers"])
    return "\n".join(lines)


def format_stats(rows):
    return "\n".join(f"CPU {r.get('cpu_percent', '?')}    RAM {r.get('mem_usage', '?')}    "
                     f"PIDs {r.get('pids', '?')}    Network {r.get('net_io', '?')}" for r in rows)


def main():
    parser = argparse.ArgumentParser(prog="quarantine", description="TRY ANYTHING. INSTALL NOTHING.")
    commands = parser.add_subparsers(dest="cmd", required=True)
    for name in ("inspect", "plan", "try", "doctor", "ps", "logs", "stats", "stop", "destroy", "export", "preview", "cleanup", "cache", "watch"):
        sub = commands.add_parser(name)
        if name not in ("preview", "watch"):
            sub.add_argument("--json", action="store_true")
        if name in {"inspect", "plan", "try"}:
            sub.add_argument("source")
            sub.add_argument("--ref", help="public GitHub branch, tag or commit")
            sub.add_argument("--capsule", metavar="FILE", help="require exact match with a saved plan")
            sub.add_argument("--memory", type=int, default=256, metavar="MiB")
            sub.add_argument("--seconds", type=int, default=300, metavar="SECONDS")
            sub.add_argument("--port", type=int, help="review a read-only HTTP preview")
        if name == "try":
            sub.add_argument("--approve", metavar="REVIEW_ID", help="approve this exact reviewed plan")
        if name in {"logs", "stats", "stop", "destroy", "export", "preview", "watch"}:
            sub.add_argument("session")
        if name == "cache":
            sub.add_argument("action", choices=["list", "prune"])
            sub.add_argument("--dry-run", action="store_true")
        if name == "cleanup":
            sub.add_argument("--dry-run", action="store_true", required=True)
    args = parser.parse_args()
    try:
        cmd = args.cmd
        if cmd in {"plan", "inspect", "try"}:
            capsule = None
            if args.capsule:
                with Path(args.capsule).open("rb") as f:
                    raw = f.read(65537)
                if len(raw) > 65536:
                    raise Error("Capsule exceeds size limit")
                capsule = json.loads(raw)
                if not isinstance(capsule, dict) or not isinstance(capsule.get("policy"), dict):
                    raise Error("Expected an exported version 1 plan")
                if not args.ref:
                    args.ref = capsule.get("commit")
                args.port = capsule.get("preview_port")
                args.memory = capsule["policy"].get("memory_mib")
                args.seconds = capsule["policy"].get("seconds")
                if (args.ref is not None and not isinstance(args.ref, str) or
                    args.port is not None and type(args.port) is not int or
                    type(args.memory) is not int or type(args.seconds) is not int):
                    raise Error("Invalid capsule field types")
            snap = acquire(args.source, args.ref)
            if not 64 <= args.memory <= 512 or not 2 <= args.seconds <= 600:
                raise Error("Use 64–512 MiB and a lifetime between 2 and 600 seconds")
            plan = compile_plan(snap, args.port, Policy(memory_mib=args.memory, seconds=args.seconds))
            if capsule is not None and identity(capsule) != identity(plan):
                raise Error("Capsule differs from the freshly compiled plan and local policy")
            out = dict(plan=plan, review_id=identity(plan))
            if cmd == "try":
                if plan["blockers"]:
                    raise Error("; ".join(plan["blockers"]))
                if args.approve is None and sys.stdin.isatty() and not args.json:
                    print(safe(review(plan)))
                    if input("\nStart this environment? [y/N] ").lower() != "y":
                        raise Error("Approval declined")
                elif args.approve != identity(plan):
                    raise Error("Review the plan, then pass --approve with its exact review ID")
                with b.lock():
                    def progress(message):
                        if not args.json:
                            print("  · " + message, file=sys.stderr, flush=True)
                    state = b.start(snap, plan, progress)
                    out = b.status(state["id"])
                if not args.json:
                    print(f"Session {out['id']}   {out['observed']}\n  quarantine logs {out['id']}\n  quarantine destroy {out['id']}")
                    if plan["preview_port"]:
                        print(f"  quarantine preview {out['id']}")
                    return 0
            elif not args.json:
                print(safe(review(plan)))
                if cmd == "inspect":
                    print("  Manifests:", ", ".join(plan["manifests"]) or "none")
                    print("  Framework hints:", ", ".join(plan["framework_hints"]) or "none")
                return 0
        elif cmd == "cache":
            with b.lock():
                out = inventory(b.root(), args.action == "prune" and not args.dry_run)
        elif cmd == "doctor":
            out = b.capabilities()
        elif cmd == "watch":
            while True:
                with b.lock():
                    state = b.status(args.session)
                    c = b.container(args.session)
                    if not c or state["observed"] != "running":
                        print(f"{args.session}   {state['observed']}")
                        return 0
                    rows = json.loads(b.pod("stats", "--no-stream", "--format=json", c["Id"]).stdout)
                    recent = b.logs(args.session).splitlines()[-5:]
                interactive = sys.stdout.isatty() and os.environ.get("TERM") != "dumb"
                if interactive:
                    print("\033[2J\033[H", end="")
                print("QUARANTINE    /    " + args.session)
                print(format_stats(rows))
                print("\nRecent application output")
                for line in recent:
                    print("  | " + safe(line))
                if not interactive:
                    return 0
                time.sleep(1)
        elif cmd == "preview":
            serve(args.session)
            return 0
        elif cmd in {"ps", "cleanup"}:
            with b.lock():
                out = [b.status(sid) for sid in b.sessions()]
        else:
            sid = args.session
            with b.lock():
                path = b.folder(sid)
                if cmd == "logs":
                    out = b.logs(sid)
                elif cmd == "export":
                    out = json.loads((path/"state.json").read_text())["plan"]
                elif cmd == "destroy":
                    b.destroy(sid)
                    out = {"destroyed": sid}
                else:
                    c = b.container(sid)
                    if not c:
                        raise Error("Container is absent")
                    if cmd == "stop":
                        state = json.loads((path/"state.json").read_text())
                        state["stop_requested"] = True
                        b.record(path, state)
                        b.pod("stop", c["Id"])
                        out = b.status(sid)
                    else:
                        out = json.loads(b.pod("stats", "--no-stream", "--format=json", c["Id"]).stdout)
        if not args.json and cmd in ("ps", "cleanup"):
            if out:
                print("SESSION                       RECORDED     OBSERVED     EXIT")
                for row in out:
                    print(f"{row['id']:<29} {row['phase']:<12} {row['observed']:<12} {row['exit_code']}")
            else:
                print("No retained sessions.")
            return 0
        if not args.json and cmd == "stats":
            print(safe(format_stats(out)))
            return 0
        print(safe(out) if isinstance(out, str) and not args.json else json.dumps(out, indent=2))
        return 0
    except (Error, OSError, ValueError, RecursionError, EOFError, tarfile.TarError, subprocess.SubprocessError) as e:
        msg = safe(str(e)).replace("\n", " ")
        print(json.dumps({"error": msg}) if getattr(args, "json", False) else "quarantine: " + msg, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted. Use quarantine ps to inspect retained sessions.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
