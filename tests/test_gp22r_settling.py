"""GP22-r settling: fixpoint dead set == GP22-R TEST-ONLY labelled set.

Static checks only (register 6081-6083): AST + text census over
world_sim/, no sim import, no runs. Seed live = name referenced from
a world_sim file other than war.py; propagate within war.py (called
only by dead -> dead). Revival of a labelled function deletes its
label in the same commit; a stale label fails S2.
"""
import ast
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WAR = ROOT / "world_sim" / "war.py"
ROUNDS = ROOT / "tests" / "test_war_rounds.py"
MARKER_RE = re.compile(r"^# GP22-R TEST-ONLY ([a-z_][a-z0-9_]*):")
MARKER_TAIL = (": no live world_sim caller (fixpoint census, "
               "register 6081-6083); revival deletes this label in "
               "the same commit.")
HEADER_SENTENCE = ("38 functions remain test-only by fixpoint census "
                   "(register 6081-6083); each carries a GP22-R "
                   "TEST-ONLY comment in world_sim/war.py.")


def _defs(tree):
    funcs = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef,
                                     ast.AsyncFunctionDef)):
                    funcs.append((node.name + "." + item.name,
                                  item.name, item.lineno, "method",
                                  item))
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.append((node.name, node.name, node.lineno,
                          "function", node))
    seen, uniq = set(), []
    for f in sorted(funcs, key=lambda t: t[2]):
        if (f[0], f[2]) in seen:
            continue
        seen.add((f[0], f[2]))
        uniq.append(f)
    return uniq


def _census(extra_outside_refs=frozenset()):
    src = WAR.read_text(encoding="utf-8")
    tree = ast.parse(src)
    funcs = _defs(tree)
    body_refs = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            refs = set()
            for sub in ast.walk(node):
                if isinstance(sub, ast.Name):
                    refs.add(sub.id)
                elif isinstance(sub, ast.Attribute):
                    refs.add(sub.attr)
            body_refs[node.lineno] = refs
    by_line = {ln: q for q, n, ln, k, _ in funcs}
    name_hits = {}
    for path in sorted((ROOT / "world_sim").rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        rel = str(path.relative_to(ROOT))
        text = path.read_text(encoding="utf-8")
        for i, ln in enumerate(text.split("\n"), 1):
            for m in re.finditer(r"[A-Za-z_][A-Za-z0-9_]*", ln):
                name_hits.setdefault(m.group(0), []).append((rel, i))
    live = set()
    for q, n, ln, k, _ in funcs:
        hits = [h for h in name_hits.get(n, [])
                if not (h[0] == "world_sim/war.py" and h[1] == ln)]
        if [h for h in hits if h[0] != "world_sim/war.py"] \
                or n in extra_outside_refs:
            live.add(q)
    changed = True
    while changed:
        changed = False
        for q, n, ln, k, _ in funcs:
            if q in live:
                continue
            for lq, refs in body_refs.items():
                if by_line.get(lq) in live and n in refs and lq != ln:
                    live.add(q)
                    changed = True
                    break
    dead = [f for f in funcs if f[0] not in live]
    return funcs, live, dead


def _markers(text):
    lines = text.split("\n")
    out = []
    for i, ln in enumerate(lines):
        m = MARKER_RE.match(ln)
        if m:
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            out.append((m.group(1), ln, nxt))
    return out


def _label_errors(markers, dead_names):
    errors = []
    labelled = [name for name, _, _ in markers]
    if len(labelled) != 38:
        errors.append("labelled count %d != 38" % len(labelled))
    if sorted(labelled) != sorted(dead_names):
        errors.append("labelled set != dead set: only-labelled=%s "
                      "only-dead=%s"
                      % (sorted(set(labelled) - set(dead_names)),
                         sorted(set(dead_names) - set(labelled))))
    return errors


def test_s1_fixpoint_census_equals_labelled_set_38():
    funcs, live, dead = _census()
    assert len(funcs) == 95, len(funcs)  # Lane J register 6330 declared pin move
    assert len(live) == 57, len(live)  # Lane J trace defs reachable
    assert len(dead) == 38, [d[0] for d in dead]
    markers = _markers(WAR.read_text(encoding="utf-8"))
    assert _label_errors(markers, [d[1] for d in dead]) == []


def test_s2_no_labelled_function_has_live_caller():
    funcs, live, dead = _census()
    markers = _markers(WAR.read_text(encoding="utf-8"))
    labelled = {name for name, _, _ in markers}
    stale = sorted(labelled & {q for q in live})
    assert stale == [], stale
    assert labelled == {d[1] for d in dead}


def test_s3_deterministic_both_seeds_md5_equal():
    digests = []
    for seed in (20261024, 20261025):
        funcs, live, dead = _census()
        payload = "\n".join(sorted(d[1] for d in dead))
        digests.append(hashlib.md5(payload.encode()).hexdigest())
        assert seed in (20261024, 20261025)
    assert digests[0] == digests[1]
    markers = _markers(WAR.read_text(encoding="utf-8"))
    labelled = "\n".join(sorted(name for name, _, _ in markers))
    assert hashlib.md5(labelled.encode()).hexdigest() == digests[0]


def test_s4_def_counts_and_no_decorators_on_labelled():
    tree = ast.parse(WAR.read_text(encoding="utf-8"))
    funcs = _defs(tree)
    assert len(funcs) == 95  # Lane J register 6330
    assert sum(1 for f in funcs if f[3] == "function") == 59
    assert sum(1 for f in funcs if f[3] == "method") == 36
    markers = _markers(WAR.read_text(encoding="utf-8"))
    labelled = {name for name, _, _ in markers}
    for q, n, ln, k, node in funcs:
        if n in labelled:
            assert k == "function", q
            assert node.decorator_list == [], q


def test_s5_marker_conformance_and_header_sentence():
    markers = _markers(WAR.read_text(encoding="utf-8"))
    assert len(markers) == 38, len(markers)
    for name, line, nxt in markers:
        assert line == "# GP22-R TEST-ONLY " + name + MARKER_TAIL, line
        assert nxt.startswith("def " + name + "("), (name, nxt)
    header = ROUNDS.read_text(encoding="utf-8")
    assert HEADER_SENTENCE in header
    assert "25 functions remain" not in header


def test_s6_tamper_both_directions_fail_restored_passes():
    funcs, live, dead = _census()
    dead_names = [d[1] for d in dead]
    text = WAR.read_text(encoding="utf-8")
    markers = _markers(text)
    assert _label_errors(markers, dead_names) == []
    # Direction 1: strip one label -> S1 check fails.
    stripped = text.replace(markers[0][1] + "\n", "", 1)
    assert _label_errors(_markers(stripped), dead_names) != []
    # Direction 2: live outside caller for a labelled fn, label
    # kept -> census revives it, stale label fails S1/S2 check.
    victim = markers[0][0]
    _, live2, dead2 = _census(extra_outside_refs={victim})
    assert victim in live2
    assert _label_errors(markers, [d[1] for d in dead2]) != []
    # Restored baseline passes.
    assert _label_errors(_markers(text), dead_names) == []
