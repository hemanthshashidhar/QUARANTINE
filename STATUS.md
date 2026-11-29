# Session handoff
M0–M2 implemented and verified on Fedora. M3 completed for controlled Python/Node
web fixtures and one authorized public Flask repository. M4 live inspector, cache, metrics and
capsule replay verified. Working name collides with an existing sandbox CLI.

## Verified public workflow
Azure-Samples/python-docs-hello-world at 88e10137a9c852d02b3ca4b0a5cac46c419b55d9.
Fetched anonymously, detected Flask app:app, acquired seven pinned wheels,
installed them with offline pip inside the guarded rootless environment.
Response HTTP 200, exact body Hello, World! Live logs included successful
installation and GET /. Live sample 26.91 MB / 268.4 MB, 1 PID, 75.03% CPU
as reported by Podman, 0 B network I/O. Cold-wheel try 15.484 s, warm replay
13.983 s, preview plus GET 1.215 s, replay destruction 3.257 s. Both base
images were already present. Both sessions destroyed and verified absent.
All seven wheel files pruned. See evidence/azure-sample.json for raw results.

## Tests and host
- 19 static/native/regression tests passed; Python compileall and tabnanny passed.
- Real rootless suite passed: Python CLI, Python HTTP, Node HTTP, offline wheel
  installation, read-only mounts, synthetic host file and environment canaries,
  changed approval, cgroups, timeout, startup and pip failures and cleanup.
- GitHub acquisition also resolved octocat/Hello-World to
  7fd1a60b01f91b314f59955a4e4d4e80d8edf11d and reported an unsupported runtime.
- Fedora Workstation 44 x86-64; kernel 7.3.4-200.fc44, Podman 5.8.9/crun,
  systemd cgroup v2, delegated cpu/io/memory/pids, SELinux enforcing, seccomp.
  Kernel CPU info reports AMD A4-9125, two CPUs and 15.66 GB RAM. The reported
  CPU differs from the originally described Intel system. Python 3.14.10 and
  Node 22.23.1 available. Cargo, rustc, make, ruff, black and asciinema absent.
- Built with python3 -I build.py; baseline median of 10 subprocesses was 332 ms
  for --help and 323 ms for a local inspect on this machine.
- Recent files: src/{source,plan,backend,preview,cache,flask_wheels,__main__}.py,
  tests/, fixtures/, build.py, evidence/, README and project memory documents.

## Limitations and continuation
Offline-only build/runtime. Curated Flask or vendored wheels, limited Node
entry points, read-only preview with JavaScript disabled. No general resolver,
VM or MCP. Browser integration status follows. The authorized public Node trial is recorded below. No release or publication.
## Subsequent browser milestone
The CLI/public Flask milestone is committed locally as 84fee29. A disposable
headless Chromium profile passed the TRY LOCALLY interaction, extension-owned
review tab, registered native bridge and actual static Flask plan. Native schema,
message size and fixed terminal argv are covered by regression tests. Firefox
bundle generated. Desktop Ptyxis handoff with a human approval and the Firefox
click path still need interactive acceptance testing. Install instructions:
browser/README.md. No personal browser or agent configuration was changed.
The real PTY recording and GIF are in evidence/terminal.*. Build-time updates
now identify actual acquisition, creation and readiness. The watch command reads
live counters and recent logs.
Current milestone: M5 development integration. Next exact task: verify the
Ptyxis terminal handoff in a graphical test session, followed by Firefox.
A second Chromium run on the live authorized GitHub page passed the real button
click and native read-only review. The Intel GPU description also differs from
lspci output: this host exposes AMD Stoney integrated graphics. No GPU device
was passed through. The 619,496-byte curated wheel cache was verified and pruned.

Final full rootless suite including live inspector passed. Bounded synthetic
workloads observed process creation denied at the PID limit, an OOM kill inside
the memory cgroup, and increased CPU throttling under the one-CPU quota. The
timeout fixture allowed ten seconds to avoid racing readiness on a loaded laptop.


## Public Node trial
Bitshank-2338/devweekends-nodejs-fundamentals commit f3852cfe2150210acc4fb39b9212e03cb7c21754 passed.
The planner checks a simple minimum Node major against the pinned image; unsupported ranges remain blocked.
Both the homepage (2394 bytes) and /api/info returned HTTP 200 through the preview. The server reported
v22.23.5, matching the pinned image metadata. Approved start took 5.452 s and destruction took 3.543 s.
No session remained in the private test state. Only the read-only homepage and info route were tested;
the snapshot excludes the app's JSON and text data files. No install or build step was needed.
20 unit/regression tests passed. Reproduce with python3 -I tests/public_node.py after building the CLI.
Changed files: src/plan.py, tests/test_core.py, tests/public_node.py, evidence/public-node.json, README and STATUS.
Next milestone task remains graphical Ptyxis approval and Firefox handoff verification.
