# Decisions
Use an isolated Python zipapp. Fedora already provides Python and Podman, and the
CLI can be built without downloading dependencies or running a package installer.
Prefer an offline dependency-free first runtime. Every additional build capability
needs its own policy and tests. Local project files enter an immutable-by-construction
private snapshot before review. GitHub acquisition uses anonymous HTTPS archives.
Keep orchestration local, with a private directory per session and no management server.

The Azure sample declares only Flask and exports a WSGI object. The curated adapter
uses a fixed wheel set for the pinned CPython/Alpine platform. Trusted acquisition
fetches verified bytes; the untrusted build and runtime remain offline. Capsule
replay binds those bytes. Cache pruning is limited to known wheel digests; engine
images may be shared with unrelated workflows and are never pruned automatically.

A read-only application-level HTTP relay via podman exec permits previews with
network=none. It deliberately trades full browser compatibility for an explicit,
testable boundary. Non-HTTP protocols need a separate design.
