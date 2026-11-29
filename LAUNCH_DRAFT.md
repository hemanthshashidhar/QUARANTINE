Show HN: QUARANTINE — try a GitHub project in a disposable local environment

I wanted to answer “what does this repo actually do?” without installing its
dependencies on my laptop. QUARANTINE resolves a public repo to a commit, shows
the proposed command and permissions, and starts supported apps in rootless Podman.

The first public test was Azure's Flask hello-world sample. Its seven wheels
were installed offline inside the container. I could read the HTTP response,
inspect logs and memory usage, then destroy the session. The README links the
plan and measurements. The kernel is shared, and runtime support is intentionally
narrow. I'd like feedback on the permission review and reproducible examples
of small Python or Node applications to test next.
