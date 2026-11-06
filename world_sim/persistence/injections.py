"""Ingest explicit user-forced events authored as small Markdown files."""
from __future__ import annotations
from pathlib import Path
from typing import List
from world_sim.core.events import StateMutation


def load_injections(directory: str) -> List[dict]:
    """Read frontmatter-only injection notes; invalid notes fail loudly and remain untouched."""
    records = []
    for path in sorted(Path(directory).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        if not text.startswith("---\n"):
            continue
        try:
            block = text.split("---", 2)[1]
            fields = dict(line.split(":", 1) for line in block.splitlines() if ":" in line)
            records.append({"path": path, **{key.strip(): value.strip() for key, value in fields.items()}})
        except (IndexError, ValueError) as exc:
            raise ValueError(f"Invalid injection note: {path.name}") from exc
    return records
