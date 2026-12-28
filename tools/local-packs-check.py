#!/usr/bin/env python3
"""local-packs-check.py - opt-in checker for the local knowledge packs table.

Reads the table `pbaw-local/local-packs.md` (rule: .claude/rules/local-knowledge-packs.md)
and checks every row:

  - the table parses: header is `file | brand | for agents or teams | load | reason`,
    every row has 5 cells, brand and agents are not empty, load is `on-brand` or `always`
  - the file is a relative path, has no `..`, stays inside the workspace, is not under
    `.pbaw/`, and exists
  - every agent or team named is installed (agents from `.pbaw/runtime-manifest.json`,
    the team of each agent from its installed SKILL.md `metadata.team`)
  - no row targets a legal, HR, compliance or privacy agent: an agent whose team is
    legal-team or hr-team (compliance and privacy seats are in legal-team), or whose
    `metadata.category` starts with `legal` or `people` (the General Counsel and the
    CHRO sit in executive-team). A team row fails if any member is such an agent.

It prints each pack's size (bytes and words). It only reads; it never changes a file.

Usage (from the workspace root):
    python .pbaw/tools/local-packs-check.py [--root DIR] [--table FILE]

Exit codes: 0 all rows pass (or no table: nothing to check); 1 at least one row
fails; 2 cannot run (no manifest, unreadable table, bad arguments).
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

HEADER = ["file", "brand", "for agents or teams", "load", "reason"]
LOADS = {"on-brand", "always"}
SENSITIVE_TEAMS = {"legal-team", "hr-team"}
SENSITIVE_CATEGORY_PREFIXES = ("legal", "people")


def default_root():
    here = Path(__file__).resolve()
    if len(here.parents) > 2 and (here.parents[2] / ".pbaw" / "runtime-manifest.json").is_file():
        return here.parents[2]  # installed at <root>/.pbaw/tools/
    return Path.cwd()


def frontmatter_field(text, key):
    parts = text.split("---", 2)
    block = parts[1] if len(parts) > 2 else ""
    m = re.search(r"^\s+" + key + r":\s*(\S+)\s*$", block, re.M)
    return m.group(1) if m else None


def load_installed(root):
    """Return {slug: (team, category)} for every agent the manifest lists and the install holds."""
    manifest = root / ".pbaw" / "runtime-manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    agents = {}
    for e in data["entries"]:
        if e.get("resource_class") != "agent":
            continue
        skill = root / ".pbaw" / e["path"]
        if not skill.is_file():
            continue  # listed but not installed: treated as not installed
        text = skill.read_text(encoding="utf-8")
        agents[Path(e["path"]).parent.name] = (frontmatter_field(text, "team"),
                                               frontmatter_field(text, "category"))
    return agents


def is_sensitive(team, category):
    return team in SENSITIVE_TEAMS or (category or "").startswith(SENSITIVE_CATEGORY_PREFIXES)


def parse_table(text):
    """Return (rows, errors). rows: list of (line_no, cells)."""
    lines = [(i, l.strip()) for i, l in enumerate(text.splitlines(), 1) if l.strip().startswith("|")]
    if not lines:
        return [], [(0, "TABLE_MISSING", "no table lines starting with '|'")]
    cells = lambda l: [c.strip() for c in l.strip().strip("|").split("|")]
    errors = []
    head_no, head = lines[0]
    if [c.lower() for c in cells(head)] != HEADER:
        errors.append((head_no, "TABLE_HEADER", "header must be: " + " | ".join(HEADER)))
    body = lines[1:]
    if body and re.fullmatch(r"\|?[\s:\-|]+\|?", body[0][1]):
        body = body[1:]  # separator row
    rows = []
    for no, l in body:
        c = cells(l)
        if len(c) != len(HEADER):
            errors.append((no, "TABLE_ROW_SHAPE", "row has %d cells, needs %d" % (len(c), len(HEADER))))
        else:
            rows.append((no, c))
    return rows, errors


def check_path(root, raw):
    """Return (problem_code, message) or (None, resolved_path)."""
    p = raw.strip().strip("`").strip()
    if not p:
        return "PATH_EMPTY", "file cell is empty"
    if os.path.isabs(p) or re.match(r"^([A-Za-z]:|[\\/])", p):
        return "PATH_ABSOLUTE", "path must be relative to the workspace root: %s" % p
    parts = re.split(r"[\\/]+", p)
    if ".." in parts:
        return "PATH_DOTDOT", "path must not contain '..': %s" % p
    rroot = root.resolve()
    full = (rroot / p).resolve()
    if full != rroot and rroot not in full.parents:
        return "PATH_OUTSIDE", "path resolves outside the workspace: %s" % p
    pbaw = (rroot / ".pbaw").resolve()
    if parts[0].lower() == ".pbaw" or full == pbaw or pbaw in full.parents:
        return "PATH_PBAW", "path must not be under .pbaw: %s" % p
    if not full.is_file():
        return "FILE_MISSING", "file not found: %s" % p
    return None, full


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check the local knowledge packs table (read only).")
    ap.add_argument("--root", type=Path, default=None, help="workspace root (default: the folder holding .pbaw)")
    ap.add_argument("--table", type=Path, default=None, help="table file (default: <root>/pbaw-local/local-packs.md)")
    args = ap.parse_args(argv)
    root = (args.root or default_root()).resolve()
    table = args.table or (root / "pbaw-local" / "local-packs.md")

    if not table.exists():
        if args.table:
            print("local-packs-check: table not found: %s" % table, file=sys.stderr)
            return 2
        print("local-packs-check: no table at %s - nothing to check" % table)
        return 0
    try:
        agents = load_installed(root)
        text = table.read_text(encoding="utf-8")
    except (OSError, ValueError, KeyError) as exc:
        print("local-packs-check: cannot run: %s" % exc, file=sys.stderr)
        return 2
    if not agents:
        print("local-packs-check: cannot run: no installed agents found under %s" % (root / ".pbaw"), file=sys.stderr)
        return 2
    teams = {}
    for slug, (team, _cat) in agents.items():
        teams.setdefault(team, []).append(slug)

    rows, failures = parse_table(text)
    print("local-packs-check: %s (%d rows, %d installed agents)" % (table, len(rows), len(agents)))
    for no, (f, brand, who, load, _reason) in rows:
        row_fail = []
        if not brand:
            row_fail.append(("BRAND_EMPTY", "brand cell is empty"))
        if load not in LOADS:
            row_fail.append(("LOAD_VALUE", "load must be on-brand or always, got %r" % load))
        names = [n.strip().strip("`") for n in who.split(",") if n.strip().strip("`")]
        if not names:
            row_fail.append(("AGENTS_EMPTY", "no agent or team named"))
        for n in names:
            if n in agents:
                members = [n]
            elif n in teams:
                members = teams[n]
            else:
                row_fail.append(("AGENT_UNKNOWN", "not an installed agent or team: %s" % n))
                continue
            bad = sorted(m for m in members if is_sensitive(*agents[m]))
            if bad:
                row_fail.append(("AGENT_SENSITIVE", "%s targets a legal, HR, compliance or privacy agent: %s"
                                 % (n, ", ".join(bad))))
        code, res = check_path(root, f)
        if code:
            row_fail.append((code, res))
        if row_fail:
            for c, msg in row_fail:
                print("  line %d  FAIL %s: %s" % (no, c, msg))
            failures.extend((no, c, msg) for c, msg in row_fail)
        else:
            body = res.read_bytes()
            words = len(body.decode("utf-8", errors="replace").split())
            print("  line %d  OK   %s  %d bytes, %d words  (%s, %s)" % (no, f.strip("`"), len(body), words, load, ", ".join(names)))
    for no, c, msg in [x for x in failures if x[1].startswith("TABLE_")]:
        print("  line %d  FAIL %s: %s" % (no, c, msg))
    print("local-packs-check: %s - %d failure(s)" % ("FAIL" if failures else "PASS", len(failures)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
