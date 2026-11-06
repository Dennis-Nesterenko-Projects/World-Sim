# World-Sim

World-Sim is a very detailed civilisation simulator. Deterministic code drives
hard data (money, weather, populations); cheap LLMs handle fuzzy reactions
through a bounded, validated seam. Obsidian is the interface to the world
itself: governments, towns, enterprises, groups, and characters are tracked
as linked notes, with daily, monthly, quarterly, and yearly reports.

This is NOT a government voting simulation. Policy changes come through
faction influence, never ballots. There is no in-sim rollback or
branch-restore; project history lives in git, and forward-only
checkpoint/resume exists for continuation after a system loss.

## The world

- **Valdris** (Aurelia > Meridian Region), towns Ironbridge, Lakeside,
  Harrowfield, plus a second country, **Aldenmark**, with a customs border,
  trade, and a separate currency whose rate moves on trade flows.
- Default technology start: **1995** (landlines, early cell, early internet,
  satellites already existing), progressing forward.
- Groups, cultures, factions, institutions, and businesses form
  algorithmically from events, shared conditions, and unmet demand — then
  grow, split, merge, or dissolve. Nothing is a preset list.
- Standard evidence run: seed `20261024`, Ironbridge capital, one labelled
  day-22 coal-seam event, no god-mode. A year is 360 days.

## Start here (documentation)

The living reference docs are the front door — read them before building:

- [Documentation index](../../your_files/vespera-docs/index.md) — every
  facet, its status, and its source files
- [Architecture](../../your_files/vespera-docs/architecture.md)
- [Verification, gates, merge protocol](../../your_files/vespera-docs/verification-merge-protocol.md)
- [Org structure and delegation](../../your_files/vespera-docs/org-delegation.md)
- [Decision-log index](../../your_files/vespera-docs/decision-log-index.md)

Design docs, the ground-truth list, the gaps log, and the build queue live
alongside the docs under `~/workspace/your_files/` and the goal workspace.
Markdown is canonical (LLM-readable); each doc also has a PDF twin for
human reading.

## Layout

- `world_sim/` — the simulator package (one module per system, plus
  `world_sim/core/` for the shared backbone and `world_sim/agents/` for
  rule-based agent handlers).
- `run_<system>.py` — evidence runs per system; each writes a `*_Vault/`
  directory with `figures.json`, reports, and checkpoints.
- `tests/` — pytest suite. Full suite: create a venv, install
  `pytest pydantic`, run `python -m pytest -q`.

## Standing rules for contributors

- One code builder at a time on this codebase; analysis may run in parallel.
- Builders never commit; the main agent commits verified work, then merges.
- Every build ships an evidence pack (baseline + new `figures.json`,
  file:line claims, `Decisions.md`) and passes its gates table — see the
  verification doc above. A failed gate is fixed or the item is requeued,
  never waived.
- A gap identified is a gap queued for building, in the owner's order.
- Law/prison is one minor part of the sim; lead with population, economy,
  settlements, and the system being built.
- Planet scale is on hold until the owner lifts it; god-mode work stays
  behind core simulation work.
