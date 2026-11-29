Read this file and STATUS.md first. Work on the next unverified vertical slice.
Use Python 3.11+ standard library. Build with python3 -I build.py. Run the unittest discovery command in CONTRIBUTING.md.
Never import repository modules, evaluate manifest commands on the host, follow
source symlinks, mount the original checkout, or weaken a failed policy check.
Run only controlled fixtures in lifecycle tests. Labels and exact IDs gate cleanup.
Keep terminal output safe to display. Update STATUS, decisions and threat model at
milestone boundaries. Local checkpoints require a real configured Git identity.
Never publish without explicit permission.
