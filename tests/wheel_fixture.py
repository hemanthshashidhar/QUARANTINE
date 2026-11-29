"""Generate a tiny, dependency-free, deterministic wheel for offline build tests."""
import zipfile
from pathlib import Path


def fixture(root):
    wheel_dir = root/"wheels"
    wheel_dir.mkdir()
    dist = "sample_greeting-1.0.dist-info/"
    contents = {
        "sample_greeting.py": b'MESSAGE = "Hello from the disposable environment"\n',
        dist+"METADATA": b"Metadata-Version: 2.1\nName: sample-greeting\nVersion: 1.0\n",
        dist+"WHEEL": b"Wheel-Version: 1.0\nGenerator: fixture\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
    }
    contents[dist+"RECORD"] = "".join(k+",,\n" for k in [*contents, dist+"RECORD"]).encode()
    with zipfile.ZipFile(wheel_dir/"sample_greeting-1.0-py3-none-any.whl", "w") as wheel:
        for name, body in contents.items():
            wheel.writestr(zipfile.ZipInfo(name), body)
    (root/"requirements.txt").write_text("sample-greeting==1.0\n")
    (root/"main.py").write_text("from sample_greeting import MESSAGE\nprint(MESSAGE, flush=True)\nimport time\ntime.sleep(40)\n")


if __name__ == "__main__":
    import sys
    fixture(Path(sys.argv[1]))
