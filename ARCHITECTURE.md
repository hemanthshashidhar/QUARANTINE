# Architecture
The installed artifact is a Python isolated-mode zipapp. It uses standard library
modules and invokes /usr/bin/podman with explicit argv, a minimal environment and
a fixed working directory.

- source.py reads local directory descriptors without following links, or resolves
  GitHub refs and downloads bounded archives over anonymous direct HTTPS. It
  limits acquisition to 30 seconds, 2048 entries, 2 MiB per file and 16 MiB total.
  The snapshot hashes selected path/byte pairs and stays in memory through review.
- plan.py compiles a version 1 JSON plan. Python and Node adapters collect manifest
  evidence, startup argv, blockers and requested permissions. Policy is host-owned.
  A curated Flask adapter binds each required wheel's digest and download location.
- __main__.py handles CLI review. Noninteractive approval identifies the complete
  canonical JSON plan. Capsule import freshly compiles a plan and compares it.
- cache.py verifies curated wheel bytes on every read. backend.py serializes control
  operations with flock, prepares private snapshots, and creates rootless containers
  by exact pinned image. The trusted in-container guard checks effective controls
  before offline preparation and application execution.
- Session records and source live under a private state directory. Atomic record
  replacement tracks preparing, starting, running and failed. ps reconciles records
  with observed Podman state. Planned/review exist before resource creation. Cleanup
  checks session ID, label and exact container ID before removal and verifies absence.
- preview.py creates a foreground random loopback listener. Each GET is reissued
  by a fixed Python or Node helper via podman exec into the application's network
  namespace. Browser input cannot select a command, address or port. Cookies,
  authorization and arbitrary response headers never traverse the gateway.
- tests/azure_sample.py drives the shipped CLI against the authorized commit.
  tests/lifecycle.py drives controlled positive and negative backend paths.

A VM backend, general dependency resolver, write-capable HTTP forwarding and
MCP remain planned components.

The development browser extension now implements the native review path in
browser/. The CLI remains independently installable. Chromium's content script,
service worker, extension-owned review page and framed native host have passed a
disposable-profile browser test. Firefox packaging uses a background script and
fixed extension ID. On Fedora, terminal handoff calls Ptyxis with separate argv.
