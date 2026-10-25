"""Versioned, file-backed snapshots for recoverable Vespera worlds."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict


CHECKPOINT_SCHEMA_VERSION = 1


class CheckpointStore:
    """Stores complete committed-world snapshots as inspectable JSON files."""

    def __init__(self, directory: str) -> None:
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def path_for(self, checkpoint_id: str) -> Path:
        if not checkpoint_id or any(char in checkpoint_id for char in "\\/:*?\"<>|"):
            raise ValueError("Checkpoint IDs must be non-empty filename-safe strings.")
        return self.directory / f"{checkpoint_id}.json"

    def save(self, checkpoint_id: str, payload: Dict[str, Any]) -> Path:
        path = self.path_for(checkpoint_id)
        document = {
            "schema_version": CHECKPOINT_SCHEMA_VERSION,
            "checkpoint_id": checkpoint_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            **payload,
        }
        path.write_text(json.dumps(document, indent=2, sort_keys=True), encoding="utf-8")
        return path

    def load(self, checkpoint_id: str) -> Dict[str, Any]:
        path = self.path_for(checkpoint_id)
        if not path.exists():
            raise KeyError(f"Checkpoint '{checkpoint_id}' does not exist.")
        document = json.loads(path.read_text(encoding="utf-8"))
        if document.get("schema_version") != CHECKPOINT_SCHEMA_VERSION:
            raise ValueError(f"Unsupported checkpoint schema {document.get('schema_version')}.")
        return document

    def list_ids(self) -> list[str]:
        return sorted(path.stem for path in self.directory.glob("*.json"))
