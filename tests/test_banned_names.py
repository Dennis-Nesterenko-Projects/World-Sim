"""Banned-name regression test (scrub lane 1).

The pattern list below is a DIAGNOSTIC list only: it names what the
2026-11-05 full scrub removes, so the test can fail on any survivor.
It never spawns, generates, or fixtures a name. The list lives here
so the gate travels with the code; the census that produced it is
filed in the goal hidden_files (scrub-census-2026-11-05.md).

Scope is lane 1 only: world_sim/ code, tests/, runners/ scripts, plus the 5 tracked .py files outside those directories (see _scan_files).
Vaults (lane 2) and docs (lane 3) are out of scope here. The scan
excludes .git explicitly (history is immutable by panel ruling) and
__pycache__/*.pyc (compiled cache regenerates, never hand-edited).
This file itself is excluded: it contains the diagnostic list.
"""

import pathlib
import re

# 61 case-sensitive patterns: 57 census patterns + Borderton +
# Unified University + Assembly Labourers + Selma Vance (census miss).
BANNED_PATTERNS = [
    "Aurelia", "aurelia",
    "Meridian", "meridian",
    "Valdris", "valdris", "VALDRIS",
    "Central Province", "central_province",
    "Northfield", "northfield",
    "Southport", "southport",
    "Ironbridge", "ironbridge",
    "Lakeside", "lakeside",
    "Harrowfield", "harrowfield",
    "Ironworks", "ironworks",
    "Northgate", "northgate",
    "Lakeshore", "lakeshore",
    "Harbourview", "harbourview",
    "Greenfield", "greenfield",
    "Aldenmark", "aldenmark",
    "Eastmarch", "eastmarch",
    "Clearwater", "clearwater",
    "Elena Voss", "Marcus Thorne", "Ada Lindqvist", "Hugo Reyes",
    "Mara Okonkwo", "Jonas Berg", "Tomas Keller", "Priya Nair",
    "Samuel Ortiz", "Ingrid Halvorsen", "Kenji Tanaka",
    "Lucia Fernandez", "Amara Haddad", "Ruth Adler", "Helena Marsh",
    "Nora Whitfield", "Dario Fontaine",
    "Industrial Bloc", "Agrarian League", "Fiscal Conservatives",
    "Labour Alliance", "Green Accord",
    "Borderton", "Unified University", "Assembly Labourers",
    "Selma Vance",
]

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _scan_files():
    files = []
    for path in sorted((ROOT / "world_sim").rglob("*.py")):
        if "__pycache__" not in path.parts:
            files.append(path)
    for path in sorted((ROOT / "tests").rglob("*.py")):
        if "__pycache__" not in path.parts and path.name != "test_banned_names.py":
            files.append(path)
    files.extend(sorted((ROOT / "runners").rglob("*.py")))
    # Tracked .py outside the three dirs above (pre-existing blind spot,
    # same 5 files on parent b385cee1): scanned explicitly so the gate
    # covers the whole tracked tree, not just the three directories.
    for rel in (
        "evidence/production/trio-production-evidence/run_acceptance.py",
        "evidence/production/trio-production-evidence/run_calibration.py",
        "evidence/production/trio-production-evidence/run_diagnostic.py",
        "scratch/f6-closing.py",
        "tools/ingest_earth_seed.py",
    ):
        files.append(ROOT / rel)
    return files


def test_no_banned_name_in_lane1_scope():
    assert len(BANNED_PATTERNS) == 61
    hits = []
    for path in _scan_files():
        text = path.read_text(encoding="utf-8")
        for pat in BANNED_PATTERNS:
            for m in re.finditer(re.escape(pat), text):
                line = text.count("\n", 0, m.start()) + 1
                hits.append(f"{path.relative_to(ROOT)}:{line}: {pat!r}")
    assert not hits, "banned old-world names survive in lane-1 scope:\n" + "\n".join(hits[:50])


def test_generated_names_contain_no_banned_pattern():
    from world_sim.country_registry import FIRST_ENTRY, generate_second_entry
    from world_sim.neutral_gen import CHARACTERS, FACTIONS, GEOGRAPHY, PLACES

    names = []
    names.extend(GEOGRAPHY[i][2] for i in range(len(GEOGRAPHY)))
    names.extend(PLACES[i][2] for i in range(len(PLACES)))
    names.extend(f[1] for f in FACTIONS)
    names.extend(c[1] for c in CHARACTERS)
    names.append(FIRST_ENTRY.state_name)
    second = generate_second_entry()
    names.extend(second.towns)
    names.append(second.state_name)
    for name in names:
        for pat in BANNED_PATTERNS:
            assert pat not in name, f"generated name {name!r} contains banned {pat!r}"


def test_no_banned_name_in_git_tree_list():
    # The gate applies to the HEAD tree only (.git excluded); this
    # asserts the worktree files the gate covers are the ones scanned.
    import subprocess

    out = subprocess.run(
        ["git", "ls-files", "world_sim", "tests", "runners",
         "evidence/production/trio-production-evidence/run_acceptance.py",
         "evidence/production/trio-production-evidence/run_calibration.py",
         "evidence/production/trio-production-evidence/run_diagnostic.py",
         "scratch/f6-closing.py",
         "tools/ingest_earth_seed.py"],
        cwd=ROOT, capture_output=True, text=True, check=True).stdout
    listed = {ROOT / line for line in out.splitlines() if line}
    scanned = set(_scan_files())
    missing = sorted(str(p.relative_to(ROOT)) for p in listed - scanned
                     if p.suffix == ".py" and p.name != "test_banned_names.py")
    assert not missing, f"tracked .py files not covered by the scan: {missing}"
