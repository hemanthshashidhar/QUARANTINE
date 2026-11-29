"""Prepare unpacked extensions and native host manifests in a new directory."""
import base64
import hashlib
import json
import shutil
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
dest = Path(sys.argv[1])
dest.mkdir(parents=True, exist_ok=False)
key = (here/"chromium-public-key.txt").read_text().strip()
chromium_id = hashlib.sha256(base64.b64decode(key)).hexdigest()[:32].translate(
    str.maketrans("0123456789abcdef", "abcdefghijklmnop"))
for browser in ("firefox", "chromium"):
    bundle = dest/browser
    bundle.mkdir()
    for file in ("background.js", "content.js", "review.js", "review.css", "review.html"):
        shutil.copyfile(here/file, bundle/file)
    shutil.copyfile(here.parent/"assets/mark.svg", bundle/"mark.svg")
    manifest = {"manifest_version": 3, "name": "QUARANTINE · Try Locally", "version": "0.1.0",
                "permissions": ["nativeMessaging"], "content_scripts": [
                    {"matches": ["https://github.com/*"], "js": ["content.js"], "run_at": "document_idle"}]}
    host = {"name": "io.quarantine.review", "description": "QUARANTINE local review",
            "path": str(here/"bridge.py"), "type": "stdio"}
    if browser == "firefox":
        ident = "quarantine-review@local.invalid"
        manifest.update(background={"scripts": ["background.js"]}, browser_specific_settings={
            "gecko": {"id": ident, "data_collection_permissions": {"required": ["none"]}}})
        host["allowed_extensions"] = [ident]
    else:
        manifest.update(key=key, background={"service_worker": "background.js"})
        host["allowed_origins"] = ["chrome-extension://" + chromium_id + "/"]
    (bundle/"manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    (dest/(browser+"-host.json")).write_text(json.dumps(host, indent=2)+"\n")
