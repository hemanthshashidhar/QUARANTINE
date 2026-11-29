"""Maintainer tool to generate the curated Python 3.13 Alpine x86-64 wheel set."""
import json
import pprint
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

versions = {"Flask": "3.1.3", "Werkzeug": "3.1.6", "Jinja2": "3.1.6", "click": "8.3.1",
            "itsdangerous": "2.2.0", "blinker": "1.9.0", "MarkupSafe": "3.0.3"}
wheels = []
for package, version in versions.items():
    with urlopen(f"https://pypi.org/pypi/{package}/{version}/json", timeout=12) as res:
        meta = json.load(res)
    selected = [f for f in meta["urls"] if f["filename"].endswith("py3-none-any.whl") or
                ("cp313-cp313-musllinux" in f["filename"] and f["filename"].endswith("x86_64.whl"))]
    assert len(selected) == 1, (package, [f["filename"] for f in selected])
    f = selected[0]
    assert urlsplit(f["url"]).hostname == "files.pythonhosted.org" and not f["yanked"]
    wheels.append({k: f[k] for k in ("filename", "url", "size")} | {"sha256": f["digests"]["sha256"]})
Path("src/flask_wheels.py").write_text('"""Reviewed Flask wheel set for the pinned Alpine CPython image."""\nWHEELS = '
                                       + pprint.pformat(wheels, width=110, sort_dicts=False) + "\n")
