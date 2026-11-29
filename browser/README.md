# Try Locally · developer installation

Build the CLI with `python3 -I build.py` at the repository root. Keep this
checkout in a trusted location. The generated native manifest points at its
bridge.py and the bridge locates the built CLI relative to itself.

Prepare an unpacked development bundle in a new directory.

```sh
python3 -I browser/prepare.py /tmp/quarantine-extension
```

For Chromium, open chrome://extensions, enable Developer mode, and load the
generated chromium directory. Register its native host manifest at the following
per-user location (use google-chrome in place of chromium for Google Chrome).

```sh
install -Dm600 /tmp/quarantine-extension/chromium-host.json ~/.config/chromium/NativeMessagingHosts/io.quarantine.review.json
```

For Firefox, use about:debugging → This Firefox → Load Temporary Add-on and
select firefox/manifest.json. Register its native host separately.

```sh
install -Dm600 /tmp/quarantine-extension/firefox-host.json ~/.mozilla/native-messaging-hosts/io.quarantine.review.json
```

Visit a public GitHub owner/repository page. Click **TRY LOCALLY**. An
extension-owned page shows the real native CLI plan and any blockers. **Review
and start in terminal** requests a Ptyxis window for that immutable commit. Read
the CLI review and approve there. The terminal reports the session ID and preview
command. The browser has no approval, stop, destroy, shell or Podman operation.

Missing bridge/CLI, private repos, connection failures and unsupported plans
surface in the review page. A CLI command remains available. Firefox temporary
extensions expire on restart. To remove, delete the specific native manifest and
remove the unpacked extension. Nothing is registered by the build or test suite.

Run `node tests/browser.mjs` from the repository root for the Chromium smoke
test. It constructs an isolated profile and a synthetic GitHub document, sends a
browser-level mouse click, and checks the native review of the authorized Azure
sample. The suite leaves personal browser profiles untouched.

The live-page variant, `node tests/browser.mjs --live-page`, passed using the
actual Azure-Samples/python-docs-hello-world page. It allows the page and GitHub
static assets for the browser navigation. The native host independently acquires
the snapshot from GitHub. Neither smoke test clicks terminal approval.
