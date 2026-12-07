![QUARANTINE](assets/mark.svg)  

# Try anything. Install nothing.

Review an unfamiliar GitHub project, try a supported application in a disposable
local environment, and see exactly what ran. QUARANTINE itself needs Python and
rootless Podman. Application dependencies stay inside the container.

**See a real run.** The Azure Python sample returned `HTTP 200 Hello, World!`
through a loopback preview with the container network disabled. The session was
destroyed and its wheel cache was explicitly pruned.
[Real terminal recording](evidence/terminal.cast) · [Recorded CLI transcript](evidence/azure-sample.cast) · [Plan, logs, metrics and timings](evidence/azure-sample.json)

![Recorded Flask trial in a real terminal](evidence/terminal.gif)

## First run on Fedora

From this checkout, build the standalone Python zipapp. Python 3.11+ suffices
for inspection. Running applications also requires local rootless Podman with
enforcing SELinux, seccomp and delegated cgroup v2 CPU, memory and PID controls.

```sh
python3 -I build.py
./quarantine inspect fixtures/python-cli
./quarantine doctor
podman pull docker.io/library/python@sha256:9ef1a599f863231c3d91e941389bfdc4a2d6070557243d54df1a4e57015b960e
./quarantine try fixtures/python-cli
```

Review the plan and type `y`. The CLI prints the session ID. Run
`./quarantine logs SESSION` to see the greeting and `./quarantine destroy SESSION`
to remove the container and its private source snapshot. To install the same
artifact for your account, run `install -Dm755 quarantine ~/.local/bin/quarantine`
with ~/.local/bin on PATH. The working executable name collides with an existing
sandbox CLI. Check the destination before installing.

### Try a public Flask application

```sh
./quarantine try Azure-Samples/python-docs-hello-world --ref 88e10137a9c852d02b3ca4b0a5cac46c419b55d9
./quarantine preview SESSION
```

Open the printed loopback URL. Ctrl-C closes the foreground preview. In a second
terminal use `stats`, `logs` or `destroy`. A CLI with no terminal requires the
exact `review_id` from `plan --json` via `try --approve REVIEW_ID`.

## Compatibility

| Source evidence | Execution support |
| --- | --- |
| Python main.py, app.py or __main__.py | Single conventional entry point. Standard library or pinned requirements with compatible vendored wheels in wheels/. |
| Flask in requirements.txt and app = Flask(...) in app.py | Curated seven-wheel set for CPython 3.13, Alpine x86-64. Automatic loopback port 8000. |
| Node package.json | Direct node script or conventional index.js, without project dependencies or build hooks. Minimum-major engines.node constraints such as >=18 are checked against the pinned Node 22 image. Supply --port for HTTP. |
| FastAPI, Django, Streamlit, Express, Vite, Next | Static framework hints. Dependency and build workflows outside the supported adapters are blocked. |

A public Node notes server passed homepage and /api/info checks with offline execution. Its write and data-file routes are outside the verified scope. [Run evidence](evidence/public-node.json)

For Node, cache the second pinned image explicitly.

```sh
podman pull docker.io/library/node@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a
./quarantine try fixtures/node-web --port 8000
```

Acquisition accepts local directories or public GitHub owner/repo and HTTPS URLs,
with optional --ref. It copies selected source extensions and manifests, including
HTML and CSS. Hidden paths (except .nvmrc), Git metadata, arbitrary asset formats
and node_modules are excluded. Links and special files are rejected. Private
repos, GUI applications, external databases, user secrets, public ports, arbitrary
dependency downloads, and repository Dockerfiles are unsupported.

## Permission review

The review binds the source digest, commit, exact image, startup argv, build steps,
wheel hashes, port and limits. A repository cannot supply authorization. Curated
wheel downloads use fixed PyPI artifact URLs with verified sizes and SHA-256.
Pip runs as UID 65534 with --no-index inside the guarded container. Build and
runtime share its bounded scratch and both have networking disabled. Four
retained sessions per state directory, 256 MiB RAM, one CPU, 64 PIDs and a
five-minute lifetime are the defaults. Adjust RAM and lifetime with --memory and
--seconds. Session images are pre-cached explicitly to avoid an implicit pull.

The source mount is a dedicated read-only copy. The launcher verifies effective
cgroup values, capabilities, loopback-only networking, read-only mounts, seccomp,
SELinux and no-new-privileges before handing control to project code. Rootless
containers share your kernel. A separate disposable VM provides a stronger
boundary for hostile software. The foreground preview supports small read-only
HTTP responses, strips credentials and response cookies, and applies a sandboxed
content policy. Use a separate browser profile when testing unfamiliar web content.
[Threat model](THREAT_MODEL.md)

## CLI reference

| Command | Result |
| --- | --- |
| doctor | Check enforcement prerequisites on the actual host. |
| inspect, plan | Analyze source bytes and review a versioned plan. Add --json for evidence and review ID. |
| try | Reacquire source, verify approval, prepare dependencies and start the guarded process. |
| ps, logs, stats, watch | Observed state, bounded logs, Podman counters and a refreshing terminal inspector. |
| preview | Serve the approved local HTTP port through a foreground, loopback-only GET relay. |
| stop, destroy | Stop an owned container or remove it and its private storage. |
| cleanup --dry-run | List retained sessions, including failures and interrupted preparations. |
| export SESSION | Write the approved declarative plan to stdout. |
| plan or try SOURCE --capsule FILE | Recompile against current policy and require an exact match. Execution needs fresh approval. |
| cache list, cache prune [--dry-run] | Account for or remove QUARANTINE's curated wheels. Shared Podman images are retained. |

Export with `./quarantine export SESSION > capsule.json`. Exported local plans
contain hashes and require an independently supplied matching source directory.
Podman metrics vary by backend. QUARANTINE does not attribute network requests or
trace every file access.

## GitHub button

The development extension adds **TRY LOCALLY** on GitHub repository pages. Its
native bridge opens a read-only review. Starting an app requires approval in a
separate local terminal. The Chromium interaction was tested in a fresh headless
profile. See [development installation and verification](browser/README.md).

## Measurements

On Fedora 44, x86-64, rootless Podman 5.8.9, the pinned Azure sample took **15.484 s**
from approved try invocation to HTTP-ready with an empty wheel cache and **13.983 s**
with the wheels cached. Both used a locally cached base image. Starting the
foreground preview and verifying its response took **1.215 s**. Destruction of the
replayed session took **3.257 s**. A live sample reported **26.91 MB RAM**, one PID
and **0 B** of runtime network I/O. Measurements are single runs.
[Machine-readable evidence](evidence/azure-sample.json)

## Internals, development and removal

Static acquisition → adapter evidence → policy review → isolated preparation →
observed process → owned cleanup. See [architecture](ARCHITECTURE.md),
[decisions](DECISIONS.md), [status](STATUS.md), [roadmap](ROADMAP.md) and
[contribution instructions](CONTRIBUTING.md).

To uninstall, destroy your listed sessions, prune the wheel cache and remove the
specific CLI file you installed. Session records live under
`$XDG_STATE_HOME/quarantine` (default ~/.local/state/quarantine). Remove the
empty private state directory if desired. Base images remain available to Podman.
Exported plans are user-owned files.

Development build under the [MIT license](LICENSE). See the
[security reporting policy](SECURITY.md) and [competitive analysis](COMPETITIVE_ANALYSIS.md).
