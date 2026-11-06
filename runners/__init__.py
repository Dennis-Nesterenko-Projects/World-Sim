"""Command-line runners for evidence runs.

Each module is a runnable script (``python -m runners.run_<name>``
from the repo root, or ``python runners/run_<name>.py``) and is
importable by the test suite as ``runners.run_<name>``.

Runners resolve their default output vaults through
``world_sim.paths`` (``VAULTS_ROOT`` / ``RUNS_ROOT``). Each runner
bootstraps ``sys.path`` with the repo root before importing
``world_sim`` so direct script execution works from any directory.
"""
