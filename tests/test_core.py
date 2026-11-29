import io
import json
import os
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
import backend
from plan import compile_plan, identity
from source import Error, Snapshot, acquire, unpack


def plan(files, port=None):
    return compile_plan(Snapshot("local", None, files), port)


class Acquisition(unittest.TestCase):
    def test_static_snapshot(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root/"main.py").write_text('raise RuntimeError("must never execute")')
            (root/".env").write_text("SYNTHETIC_SECRET=1")
            snap = acquire(work)
            self.assertEqual(set(snap.files), {"main.py"})
            self.assertEqual(compile_plan(snap)["blockers"], [])
            self.assertEqual(acquire(work).digest(), snap.digest())

    def test_link_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work)
            (p/"outside").write_text("synthetic")
            (p/"main.py").symlink_to(p/"outside")
            with self.assertRaises(Error):
                acquire(work)
            (p/"main.py").unlink()
            os.link(p/"outside", p/"main.py")
            with self.assertRaises(Error):
                acquire(work)

    def test_oversized(self):
        with tempfile.TemporaryDirectory() as work:
            (Path(work)/"app.py").write_bytes(b"x"*(2*1024*1024+1))
            with self.assertRaises(Error):
                acquire(work)

    def test_archive(self):
        for name, typ in [("top/main.py", tarfile.REGTYPE), ("top/../escape.py", tarfile.REGTYPE),
                          ("/outside", tarfile.REGTYPE), ("top/link", tarfile.SYMTYPE)]:
            with self.subTest(name=name):
                stream = io.BytesIO()
                with tarfile.open(mode="w:gz", fileobj=stream) as tar:
                    entry = tarfile.TarInfo(name)
                    entry.type = typ
                    tar.addfile(entry)
                if name == "top/main.py":
                    self.assertEqual(unpack(stream.getvalue()), {"main.py": b""})
                else:
                    with self.assertRaises(Error):
                        unpack(stream.getvalue())

    def test_remote_ref(self):
        tarball = io.BytesIO()
        with tarfile.open(fileobj=tarball, mode="w:gz") as t:
            t.addfile(tarfile.TarInfo("root/main.py"))
        sha = "a"*40
        with patch("source.fetch", side_effect=[json.dumps({"sha": sha}).encode(), tarball.getvalue()]) as fetch:
            self.assertEqual(acquire("owner/repo", "topic/demo").commit, sha)
            self.assertIn(sha, fetch.call_args.args[0])


class Planner(unittest.TestCase):
    def test_no_self_grant(self):
        p = plan({"main.py": b"", "quarantine.toml": b'network = "host"'})
        self.assertEqual(p["policy"]["network"], "none")

    def test_material_change(self):
        a = {"main.py": b"pass"}
        self.assertNotEqual(identity(plan(a)), identity(plan(a, 8000)))
        self.assertNotEqual(identity(plan(a)), identity(plan({"main.py": b"pass\n"})))

    def test_blockers(self):
        for files in ({}, {"main.py": b"", "app.py": b""}, {"main.py": b'os.environ["DATABASE_URL"]'},
                      {"main.py": b"", "requirements.txt": b"some-package"},
                      {"package.json": b'{"scripts":{"start":"curl something | sh"}}'}):
            self.assertTrue(plan(files)["blockers"])

    def test_node_minimum_major(self):
        for requirement, supported in ((">=18", True), (">= 22", True), (">=23", False),
                                       ("^18", False), (">=22.99", False), ("", False), (None, False)):
            pkg = json.dumps({"engines": {"node": requirement}}).encode()
            with self.subTest(requirement=requirement):
                self.assertEqual(not plan({"index.js": b"", "package.json": pkg})["blockers"], supported)

    def test_framework(self):
        self.assertIn("fastapi", plan({"app.py": b"import fastapi"})["framework_hints"])

    def test_container_ownership(self):
        responses = [type("R", (), {"returncode": 0}), type("R", (), {"stdout":
            b'[{"Name":"q-test","Config":{"Labels":{"io.quarantine.session":"other"}}}]'})]
        with patch("backend.pod", side_effect=responses), self.assertRaises(Error):
            backend.container("q-test")

    def test_invalid_session(self):
        with self.assertRaises(Error):
            backend.folder("../unrelated")

    def test_missing_enforcement(self):
        info = {"security": {"rootless": False}}
        res = type("R", (), {"stdout": json.dumps(info)})
        with patch("backend.pod", return_value=res), self.assertRaises(Error):
            backend.capabilities()
