# Contributing
Build with `python3 -I build.py` and run `python3 -m unittest discover -s tests -v`.
The separate `python3 -I tests/lifecycle.py` suite requires Fedora with the
rootless backend described in the README and both pinned images cached.
It creates and removes labeled test containers and a temporary state directory.

The Python and Node branches of src/plan.py are the current adapter examples.
Start with a fixture and static evidence. Return argv, required inputs and blockers.
Keep shell commands and Podman flags out of repository configuration. New access
requires a policy decision, an enforcement mechanism and a live failure-path test.
See THREAT_MODEL.md before modifying acquisition, approval, previews or cleanup.
