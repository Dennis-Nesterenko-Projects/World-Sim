"""Repository path constants (reorg lane, 2026-11-05).

Single source of truth for repo-root-relative paths. Directory names
here come from the repo layout only; no invented names appear.
"""
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EVIDENCE_ROOT = REPO_ROOT / "evidence"
VAULTS_ROOT = EVIDENCE_ROOT / "vaults"
RUNS_ROOT = EVIDENCE_ROOT / "runs"
PRODUCTION_ROOT = EVIDENCE_ROOT / "production"
LOGS_ROOT = EVIDENCE_ROOT / "logs"
DOCS_OBSIDIAN_VAULT = REPO_ROOT / "Docs" / "obsidian-vault"
