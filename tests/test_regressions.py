import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from backend import destroy
from cache import acquire_wheel, inventory
from flask_wheels import WHEELS
from plan import compile_plan
from source import Error, Snapshot


class Regressions(unittest.TestCase):
    def test_flask_plan(self):
        files = {"app.py": b"from flask import Flask\napp = Flask(__name__)\n", "requirements.txt": b"Flask\n"}
        p = compile_plan(Snapshot("local", None, files))
        self.assertEqual(p["preview_port"], 8000)
        self.assertEqual(p["artifacts"], WHEELS)
        self.assertEqual(p["policy"]["build_network"], "none")
        self.assertEqual(p["policy"]["network"], "none")
        files["requirements.txt"] = b"Flask\n--extra-index-url https://example.invalid/"
        self.assertTrue(compile_plan(Snapshot("local", None, files))["blockers"])

    def test_capsule_must_match(self):
        with tempfile.TemporaryDirectory() as work:
            args = [str(ROOT/"quarantine"), "plan", str(ROOT/"fixtures/python-cli"), "--json"]
            plan = json.loads(subprocess.check_output(args))["plan"]
            plan["policy"]["network"] = "host"
            capsule = Path(work)/"plan.json"
            capsule.write_text(json.dumps(plan))
            p = subprocess.run([*args, "--capsule", str(capsule)], capture_output=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn(b"differs", p.stderr)

    def test_bad_cache_data(self):
        with tempfile.TemporaryDirectory() as work, patch("cache.fetch", return_value=b"synthetic"):
            with self.assertRaises(Error):
                acquire_wheel(Path(work), WHEELS[0])
            self.assertFalse(inventory(Path(work))["cached"])
            unrelated = Path(work)/"wheels-v1/unrelated"
            unrelated.write_text("canary")
            inventory(Path(work), prune=True)
            self.assertTrue(unrelated.exists())

    def test_failed_cleanup_retains_record(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"session"
            path.mkdir()
            with patch("backend.folder", return_value=path), patch("backend.container", return_value={"Id": "owned"}):
                with patch("backend.pod", side_effect=Error("unavailable")), self.assertRaises(Error):
                    destroy("session")
                self.assertTrue(path.exists())
