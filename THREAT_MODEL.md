# Boundaries
Treat source, archive metadata, configuration, process output and browser content
as hostile. Trust the local user, installed CLI, kernel, Podman configuration,
OCI runtime, and selected official image. Rootless containers share the host kernel.
Other processes running as the same host user can alter plans, state or the CLI.
Use a disposable Linux VM for deliberately hostile samples.

## Data crossing each boundary
GitHub acquisition uses fixed API/codeload hosts, no credentials, no redirects
and no git subprocesses. Local and remote input has path, count, size and time
limits. No host import, readme evaluation, submodule or external filter runs.
Files matching the snapshot allowlist may still contain secrets deliberately
checked into source. Review the selected local directory before approving a run.

Build and runtime are offline, share disposable scratch, and run as non-root.
The trusted artifact downloader may contact fixed files.pythonhosted.org URLs
after review. Pinned checksums protect against bytes changing during transport.
The official pinned images, OS packages and curated wheels remain supply-chain
dependencies. Integrity checks do not establish that a dependency is benign.
The image cache and container runtime configuration are trusted administrator inputs.

Rootless Podman sets cgroups, namespaces, seccomp, SELinux type, read-only root,
read-only snapshot, capability drop and no-new-privileges. The guard inspects
kernel-reported values before starting pip or application code. A writable 16 MiB
scratch mount, 4 MiB shared memory, bounded container logs and timeout constrain
individual sessions. Kernel, OCI, runtime and browser vulnerabilities remain
possible. Podman metadata, the shared image store and transient acquisition
buffers do not have a global disk quota. Quotas apply per state directory.

Only the preview needs a listener. It binds a kernel-assigned 127.0.0.1 port,
checks Host, Origin and Fetch Metadata, accepts GET, forwards no credentials,
limits response size and time, and sets CSP sandbox and nosniff. Native local
processes can read a running preview. The preview exposes no management operations.
Browser JavaScript, form submission, WebSockets and streaming are unsupported.
Terminal and JSON escaping limit control-character injection. Logs can still lie.

Failure records are recoverable by exact session ID. Concurrent lifecycle writes
share one lock. Destroy fails closed on ownership mismatch or backend errors.
Explicitly interrupting the CLI can leave a labeled container or snapshot until
destroy. The conmon-enforced runtime timeout outlives the CLI.

The optional browser integration registers a native host for a fixed extension
identity. Content scripts request review from top-level GitHub repository pages
after trusted clicks. Background code derives the repo from the sender URL.
Native messages are length bounded and schema checked. Only a public plan or a
terminal review of a specific commit is available. The terminal receives fixed
argv and demands ordinary interactive approval. Extension pages render repository
data using textContent. An existing malicious same-user native process remains
outside this boundary.
