import json
import struct
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/"browser"))
import bridge


class NativeMessaging(unittest.TestCase):
    def test_only_review_operations(self):
        for message in ({"op":"try","repo":"a/b"}, {"op":"plan","repo":"a/.."},
                        {"op":"plan","repo":"a/b","approve":"yes"}, {"op":"plan","repo":"a/b;id"},
                        {"op":"terminal","repo":"a/b","commit":"HEAD"}, []):
            with self.subTest(message=message), self.assertRaises(ValueError):
                bridge.handle(message)

    def test_terminal_handoff_has_no_approval(self):
        with patch("bridge.subprocess.Popen") as spawn, patch("bridge.Path.is_file", return_value=True):
            spawn.return_value.wait.return_value = 0
            bridge.handle({"op":"terminal","repo":"a/b","commit":"a"*40})
            argv = spawn.call_args.args[0]
            self.assertEqual(argv[1:3], ["--new-window", "--"])
            self.assertEqual(argv[4:], ["try","https://github.com/a/b","--ref","a"*40])

    def test_size_boundary(self):
        p = subprocess.run([root/"browser/bridge.py"], input=struct.pack("=I", 65536), capture_output=True)
        self.assertIn("error", json.loads(p.stdout[4:]))
