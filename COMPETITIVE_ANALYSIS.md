# Landscape
Focused upstream documentation review, November 2026. Installation and security
properties below are upstream descriptions, not independent test results.

| Project | Entry point, isolation and extension model | Workflow distinction |
| --- | --- | --- |
| [Airlock](https://github.com/besoeasy/airlock) | Installer script, rootless Podman, working tree mounted into a throwaway shell or persistent devbox. Runtime selection via menu or project file. | Suits interactive development against an existing checkout. |
| [Pilldrops](https://github.com/pilldrops-oss/pilldrops) | Self-hosted sandbox engine, server API and language SDKs. | Infrastructure for submitting sandbox jobs. Operators provision a service. |
| [runmyrepo](https://github.com/ashisht1812/runmyrepo) | Windows installer or desktop source build. Manifest-driven stack detection, environment setup and prerequisite checks. Its security guidance asks users to trust projects they run. | Closest match on discovery and setup UX. |
| [Capsule](https://github.com/oisinmcgrath/capsule) | Shell wizard generates a DevPod devcontainer for an agent and editor, with optional device integration. | Optimizes for ongoing agent work and configurable development environments. |
| [Podman](https://github.com/containers/podman) | Distribution packages, OCI runtimes, daemonless rootless container lifecycle and CLI. | Supplies enforcement. The caller chooses images, commands, privileges and cleanup. |
| [Dev Container Spec](https://github.com/devcontainers/spec) | Declarative development environment consumed by implementing tools, with Features and lifecycle commands. | Project configuration can request executable setup. It needs review before use here. |
| [gVisor](https://github.com/google/gvisor) | Install runsc and configure a compatible container engine. Its application kernel implements Linux interfaces. | Candidate stronger boundary, with compatibility and integration costs. |
| [Firecracker](https://github.com/firecracker-microvm/firecracker) | KVM microVM monitor with API, guest kernel, root filesystem and jailer. | Guest-kernel separation requires a different image and boot lifecycle. |

QUARANTINE combines an unattended static snapshot, a digest-bound permission
review and a measured, disposable offline run. An adapter can propose a command,
but the backend owns every Podman argument.

**Naming collision.** [zahash/quarantine](https://github.com/zahash/quarantine)
already ships a sandbox CLI with the same executable name. Use this name only
in development pending a new name or resolution. No public release is authorized.
