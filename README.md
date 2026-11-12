# World-Sim

World-Sim is a very detailed civilisation simulator. Deterministic code drives
hard data (money, weather, populations). A bounded, validated seam exists for
fuzzy reactions; no model is wired in — rule-based handlers only. The
dashboard is the primary interface; Obsidian is secondary, a way to map
connections between governments, towns, enterprises, groups, and characters.

Two Earths: Earth-Real is built from real-world data; Earth-Generated is
generated to look like Earth from the same data's distributions. There is no
third mode. Default technology start is **1995** (landlines, early cell,
early internet, satellites already existing), progressing forward. A year is
360 days. Standard evidence run: seed `20261024`, one labelled day-22
coal-seam event, no god-mode.

Groups, cultures, factions, institutions, and businesses form
algorithmically from events, shared conditions, and unmet demand — then grow,
split, merge, or dissolve. Nothing is a preset list, and no invented person,
place, faction, or group name is hardcoded anywhere: names enter only through
seeded generation from primitives or Earth-Real dataset records.

In-sim voting is allowed where a regime provides for it, modelled on the
real world; policy also moves through faction influence. There is no in-sim
rollback or branch-restore; project history lives in git, and forward-only
checkpoint/resume exists for continuation after a system loss.

## Status (as of 2026-11-11, HEAD 77d7bb7e)

- **53 gated merges** on master. Foundations 7 of 7 complete. Step 0 7 of 8.
- Suite: **1669 collected, 1640 passed, 0 failed, 29 deselected**.
- 360-day timing gate (D20) passing on the canonical chain. A 3-year Earth
  run (1,080 days) is queued once the current build wave lands.
- The gaps log holds **2800 headings** — every identified gap is queued for
  building, in the owner's order. It lives in the project workspace, not
  this repo.

## Layout

- `world_sim/` — the simulator package (one module per system, plus
  `world_sim/core/` for the shared backbone and `world_sim/agents/` for
  rule-based agent handlers).
- `runners/` — evidence runs per system (`run_*.py`); each writes a vault
  under `evidence/` with `figures.json`, reports, and checkpoints.
- `tests/` — pytest suite. Python 3.12.3, pytest 9.2.0, pydantic 2.14.1.
  The full suite runs on the primary machine, one suite per machine, under
  the suite lock — never two gates on the same commit.
- `evidence/` — run vaults (figures, manifests, reports).
- `scratch/` — probe and scratch scripts; not part of the live chain.
- `Docs/` — Obsidian vault notes (secondary interface).
- `scripts/`, `tools/` — machine and workflow helpers.

## Verification (gates, merge protocol)

Every code lane passes verifier + re-gate + red team, serially, each on its
own worktree, before merging. Reproduction must be 12/12 exact at 1e-9
against the baseline figures; the canonical D20 ratio must be ≤ 3.0; the
banned-name scan must return 0 hits. The gate ledger lives in the project
workspace (`verifier-ledger.md`).

- One verifier per code version. A PASS never transfers across a rebase or
  a commit.
- Merges are `--no-ff` with a count bump. The main agent merges verified
  work only; a failed gate is fixed or the item is requeued, never waived.
- Never lower a threshold to force activity. Zero activity is a finding,
  not a tuning prompt.

## Standing rules

- Emergence over presets. No hardcoded names, no preset sector counts or
  faction names.
- A gap identified is a gap queued, in the owner's order.
- Law/prison is one minor part of the sim; lead with population, economy,
  settlements, and the system being built.
- Decisions are made by the SE panel or the relevant panel; the owner gets
  plain-language reporting and may overrule any panel decision.

## Documentation

The living reference docs (architecture, verification and merge protocol,
org structure and delegation, decision log, ground-truth list, gaps log,
build queue) live in the project workspace alongside this repo, not in it.
