"""Build the self-contained CLI using only the Python standard library."""
import zipapp
from pathlib import Path

root = Path(__file__).resolve().parent
zipapp.create_archive(root/"src", root/"quarantine", interpreter="/usr/bin/python3 -I",
                      filter=lambda p: p.suffix == ".py")
