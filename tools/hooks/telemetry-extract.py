#!/usr/bin/env python3
"""telemetry-extract.py — Portable Spawn Audit Block receipt reader (T1).

The ONE place that knows the Claude-Code jsonl envelope (design I1 / §5). All
harness-shape field names (`type`, `message.content`, `tool_use`/`tool_result`,
`tool_use_id`, `message.usage`) — and, since 2026-08-02, the async-spawn
`<task-notification>` envelope — live in `iter_receipts_from_jsonl` and its
private helpers. `audit_parse.py` (the portable core) never sees them.

Modes (CLI):
  --from jsonl  --path <file>           extract from one Claude-Code transcript
  --from dir    --path <dir>            fan over *.jsonl ( --recursive for **/ )
  --from text   --path <file>           treat file as plain text (no join)
  --from stdin                          read plain text from stdin (no join)

Flags:
  --context-dir <ctx>                   where writers append (default: ./context)
  --summary                             print machine-readable JSON, NO writes
  --include-assistant-text              accept assistant-role text blocks (default OFF)
  --include-no-block-fallback           reserved escape hatch (default OFF; no-op here)
  --recursive                           dir mode: recurse into subdirs

Output (the write-mode JSON line AND --summary) carries, since 2026-08-29
, a `capture` object — see `capture_rate()`: the
30-day capture rate `covered / registered` over genuine spawns (registered =
identity sentinel OR `[agent-key]` description, windowed by the spawn's
tool_use timestamp, minus spawns whose task-notification status is
failed/killed), the WARN flag against the operator's 90% threshold, and three
named buckets for the uncovered spawns: `no-block-anywhere` (agent-side
non-compliance), `block-in-earlier-message-only` (known loss under rulings
#2/#7) and `extractor-residual` (a loose "Spawn Audit Block" hit exists on a
keyed surface but no receipt was accepted — the number this repair drives to
~0). The same numbers go to stderr as one line (`capture_line()`), which the
refresh echoes into its log verbatim.

Receipt sources are now THREE: `tool_result` (sync spawns), `task-notification`
(async spawns) and `sidecar-keyed` (the PASS 3 backstop, 2026-08-29).

P1 repair (2026-12-23, spec evo-2026-12/features/p1/diag/SPEC.md §4): PASS 3
also reads, in order, stopping at the first hit: the side file's final message
under a no-📋 header rule; earlier completed notification bodies (off-format);
the `SubagentHandback` message; earlier side-file messages; and a file the run
wrote (Write / Edit / shell heredoc), only when the run names that file. A
transcript that is itself a side file finds its helpers' side files beside it
(step 0). Every such receipt carries `backstop: true` and `report_place`; the
write belt keeps one receipt per tool_use_id. Receipts the old copy makes are
unchanged byte for byte. Settings (helper receipts ON by default,
each step switchable, a month floor): see
BACKSTOP_STEPS / `_load_opts`.

Ship fixes (24 Dec 2026, queue row 25, QA findings F1-F5 + handover item 8):
the store and the other logs are appended as bytes, never read back and
rewritten (F1); a quoted shell target with spaces is read whole (F2); a file
counts as named only when its whole name appears (F3); an undated copy of a
report takes the date of its dated copy (undated blob lines); stderr is UTF-8
like stdout (the 0x97 decode error in the refresh's reader thread).

Design contracts honored: D1 (manual run, no hooks), D2 (parse never re-derive),
R3 (does NOT call/modify os-tracker writers — owns its own richer writer),
R4 (separate unbounded .telemetry-dedup), R7 (token reconciliation best-effort),
R8 (line-by-line json.loads in try/except, errors='replace', ensure_ascii=True,
per-writer temp file + os.replace). Fail-open: never raises out of main; exits 0.

ONE exception to fail-open, added 2026-08-02 (Wave A fix 2): WRITE mode takes a
single-writer lock (`<context-dir>/roi/.telemetry-write.lock`, O_EXCL, 30-min
stale takeover). If another live writer holds it this process writes NOTHING and
exits 9 — a second concurrent writer is the condition that permanently lost 85%
of appends under injection, so it must be loud, not degraded-quiet. A parent
that already holds the lock hands it down via $TELEMETRY_WRITE_LOCK.

Stdlib only. Python 3.8+.
"""

from __future__ import annotations

import argparse
import html
import io
import json
import os
import re
import sys
from collections import namedtuple
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Import the PORTABLE core. Hyphenated sibling modules can't be imported, but
# audit_parse.py uses an underscore, so a normal import works once this file's
# directory is on sys.path (it is, when run as a script).
sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_parse import (  # noqa: E402
    extract_blocks,
    parse_block,
    parse_context_injected,
    block_hash,
    normalize_block,
    NEW_HEADER_RE,
    SECTION_RE,
)


def _has_section_line(block_text: str) -> bool:
    """A4: a captured block is a real receipt only if at least one line AFTER
    the header line is a `[section]` line (e.g. `[Pre-Execution Loads]`,
    `[Context Injected]`). A genuine-spawn payload whose PROSE merely name-drops
    the header ("...the 📋 Spawn Audit Block earlier...") has no `[section]`
    line and is rejected here, so it can't inflate counts with an empty-loads
    junk receipt.

    Two 2026-08-29 refinements: (1) the scan starts AFTER the
    header line — the bracketed header form `[Spawn Audit Block]` itself
    matches SECTION_RE and must not self-satisfy the guard (CA M3); (2)
    SECTION_RE tolerates `**[…]**` / `` `[…]` `` wrappers (ruling #6), so a
    bolded section line passes here, in parse_block and in the validator alike.
    Block text always starts at its header line (extract_blocks), so [1:] is
    exactly "after the header"."""
    for line in block_text.split("\n")[1:]:
        if SECTION_RE.match(line.strip()):
            return True
    return False


# --- Off-format records (2026-12-18, owner "Fix it") -------------------------
# 17 of the 88 uncovered spawns measured on 2026-12-18 DID write their record,
# in a layout extract_blocks / A4 do not read: no header line (the message opens
# on `[Pre-Execution Loads]`), a `=== SPAWN AUDIT BLOCK ===` header, or sections
# written inline (`[Outputs] MD: ...`, or the whole record on one line).
# `_canonical_record` rewrites such a record into the canonical layout. Used by
# PASS 3 ONLY, after the standard read found nothing, so no block that is read
# today changes by a byte, and the write-layer belt (one receipt per spawn for
# `sidecar-keyed`) applies. audit_parse and the validator are NOT touched: the
# validator must go on reporting these layouts as wrong.
# Prose safety: the record must OPEN the message (first non-blank line, after an
# optional ``` fence), and at least two different known sections must be there.
_REC_SECTION = (r"\[(Pre-Execution Loads|Context Injected|Outputs|Decision Records|"
                r"Context Records)\]")
_REC_HEADER_RE = re.compile(
    r"^\s*(?:#+\s*)?(?:=+\s*Spawn Audit Block\s*=+|\**\s*\U0001F4CB\s*\**\s*Spawn Audit Block\**)"
    r"\s*:?\s*", re.IGNORECASE)
_REC_LEAD_RE = re.compile(r"^\s*(?:\*\*|`)?\[Pre-Execution Loads\]")
_REC_SPLIT_RE = re.compile(r"[ \t]*(?:\u00b7[ \t]*)?(?:\*\*|`)?" + _REC_SECTION + r"(?:\*\*|`)?[ \t]*:?[ \t]*")


def _canonical_record(text: str):
    """The leading off-format record of `text` in canonical layout, or None."""
    lines = (text or "").split("\n")
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    fenced = i < len(lines) and lines[i].strip().startswith("```")
    if fenced:
        i += 1
    if i >= len(lines):
        return None
    m = _REC_HEADER_RE.match(lines[i])
    if not m and not _REC_LEAD_RE.match(lines[i]):
        return None
    first = lines[i][m.end():] if m else lines[i]
    body, blank = [first], 0
    for line in lines[i + 1:]:
        st = line.strip()
        if fenced and st.startswith("```"):
            break
        is_section = bool(re.match(r"(?:\*\*|`)?" + _REC_SECTION, st))
        if not is_section and (st.startswith("**") or st.startswith("---")):
            break                                  # the agent's reply starts here
        blank = 0 if st else blank + 1
        if blank >= 2:
            break
        body.append(line)
    joined, names = "\n".join(body), set()

    def _own_line(mm):
        names.add(mm.group(1))
        return f"\n[{mm.group(1)}]\n"
    # Split only at a line start or after a separator, so a section name quoted
    # in the middle of a sentence stays where it is.
    out = []
    for line in joined.split("\n"):
        pos, buf = 0, ""
        for mm in _REC_SPLIT_RE.finditer(line):
            before = line[pos:mm.start()].rstrip()
            bullet = pos == 0 and before.strip() in ("-", "*", "+", "\u2022")  # 24 Dec 2026
            if before and not bullet and before[-1] not in ".;\u00b7:" and "\u00b7" not in mm.group(0):
                continue
            buf += ("" if bullet else line[pos:mm.start()]) + _own_line(mm)
            pos = mm.end()
        out.append(buf + line[pos:])
    if len(names) < 2:
        return None
    rec = [ln for ln in "\n".join(out).split("\n") if ln.strip()]
    return "\U0001F4CB Spawn Audit Block\n" + "\n".join(rec) + "\n"


def _ensure_utf8_stdout():
    """Make stdout surrogate-safe. Called only from main() — NEVER at import.

    Doing this at import time would rebind/wrap the stdout of any module that
    imports us (e.g. the validator's --role-aware path), and the wrapper closing
    on teardown breaks the importer's later prints ("I/O operation on closed
    file"). So it is strictly a __main__-time concern.
    """
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass
    # 24 Dec 2026: stderr too. In the console code page an em dash in a stderr
    # line is byte 0x97, and a parent that reads our stderr as UTF-8 (the
    # refresh, text=True under -X utf8) failed in its reader thread.
    try:
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace",
                                      line_buffering=True)
    except Exception:
        pass

# ---------------------------------------------------------------------------
# Harness-shape knowledge — CONFINED TO THIS MODULE (I1)
# ---------------------------------------------------------------------------

# Identity-line sentinel. RELAXED 2026-08-02 (round-3 audit F2, BLOCKER).
#
# The prior shape was `You are \*\*.+?\*\* (?:in|on)\b` — it demanded the literal
# word "in" or "on" immediately after the closing `**`, i.e. it keyed on the
# CONNECTIVE rather than on the identity line. Equally valid spawn prompts using
# any other continuation were invisible to PASS 1 and could therefore never yield
# a receipt, whatever they returned:
#     You are **⚖️ General Counsel** leading the Legal Team…
#     You are **🎙️ CMO** — Chief Marketing Officer, leading the Marketing Team…
#     You are **🛠️ Tech Lead** (Development Team ET; slug `tech-lead`). …
# The audit measured 11 of 32 spawns on 2026-08-02 dropped at this hop.
#
# What identifies an identity line is the SHAPE `You are **{emoji} {Name}**`, so
# that is what we anchor on. Strictness is preserved by bounding the bold span
# rather than by dictating the next word: single line, no nested `**`, ≤80 chars
# (longest real display name measured across 1,347 corpus spawns is 61). Verified
# strictly additive: over the whole transcript tree the relaxed pattern matches
# every prompt the old one matched (0 regressions) and 351 more.
IDENTITY_SENTINEL_RE = re.compile(r"You are \*\*[^*\n]{1,80}\*\*")
# Registration widened 2026-08-29: the sentinel is no
# longer the SOLE registration key — a spawn whose Task description opens with
# `[agent-key]` is genuine even when its prompt has no `You are **…**` line
# (50 such spawns measured in 30 days, 28 distinct real keys). See
# `_spawn_identity`, the ONE function that decides. The key grammar below is
# the BUILDER's `_DISPATCH_TAG_RE` verbatim (build-operator-dashboard.py),
# unified per CA M7 so the extractor's spawn map and the page's dispatch record
# agree on what a keyed spawn is (the old form was `^\[([a-z][a-z0-9-]*)\]`,
# applied to the stripped description; the builder's admits a leading digit,
# `.` and `_`, and leading whitespace). Measured: zero descriptions in the
# corpus open with a bracket word that is not an agent key; an unresolvable
# key is counted-not-priced downstream, which is the honest bound — there is
# deliberately NO "key must resolve" gate here.
AGENT_ID_IN_DESC_RE = re.compile(r"^\s*\[([a-z0-9][a-z0-9._-]*)\]")
# Relaxed in LOCKSTEP with the sentinel and for the same reason — this reads the
# SAME identity line, and leaving it tight would admit spawns PASS 1 could not
# name (43 of the 351 carry no `[agent-key]` description, so they would all key
# as "unknown-agent"). Bounding the bold span also FIXES a latent capture defect
# in the old `.+?`: with no `*` exclusion it could run past an intervening bold
# span to reach a later `** in`, yielding slugs like
# "chief-architect-running-the-third-audit-mode-b-pass-a-convergence-…".
# Measured blast radius on the live corpus: 1 pre-existing slug corrected, 43
# newly-admitted spawns correctly named, 0 slugs degraded.
DISPLAY_NAME_RE = re.compile(r"You are \*\*(?:[^\w\s]*\s*)?([^*\n]{1,80}?)\*\*")

# --- Async/background spawn notifications (round-3 audit F1, BLOCKER) --------
# Background spawns are the DEFAULT spawn mode. Their parent `tool_result` is a
# fixed ~1,068-byte "Async agent launched successfully" stub that contains no
# Audit Block; the agent's real final response arrives later as a USER-ROLE
# PLAIN-STRING message of this shape:
#
#   <task-notification>
#   <task-id>…</task-id>
#   <tool-use-id>toolu_…</tool-use-id>
#   <status>completed</status>
#   <result>📋 Spawn Audit Block …</result>
#   <usage><subagent_tokens>…</subagent_tokens>…</usage>
#   </task-notification>
#
# PASS 2 accepted blocks only from tool_results and gated assistant-text, and a
# user-role string is neither — so well-formed, correctly-keyed blocks were read
# past every day (29 emitted / 1 captured on the audited day). The notification
# is the RIGHT surface to fix this on rather than the subagent sidecar: it is
# ONE authoritative final block (measured: never more than one Audit Block header
# per `<result>` across 1,161 corpus notifications, where sidecars carry up to
# four because they contain everything the agent typed, including blocks quoted
# into fixtures), and it carries the `<tool-use-id>` the spawn-map join needs,
# which the sidecar sweep loses entirely.
#
# 2026-08-29: the SWEEP stays rejected.
# What is admitted is a keyed READ, as a BACKSTOP only — PASS 3 in
# `iter_receipts_from_jsonl`: for a spawn id the transcript registered and for
# which neither (a) nor (c) carried a block, read THAT ONE sidecar (joined by
# meta.json `toolUseId`, the join the sweep lacked), take the FIRST A4-passing
# block of its final assistant message, tag the receipt `sidecar-keyed`. Why it
# is needed: a background result read via `TaskOutput` writes NO
# task-notification — the block then exists only in the sidecar (72 of 100
# no-notification spawns measured 2026-08-29).
TASK_NOTIFICATION_MARKER = "<task-notification>"
NOTIF_TOOL_USE_ID_RE = re.compile(r"<tool-use-id>\s*(toolu_[A-Za-z0-9_-]+)\s*</tool-use-id>")
NOTIF_STATUS_RE = re.compile(r"<status>\s*([A-Za-z_-]+)\s*</status>")
NOTIF_RESULT_RE = re.compile(r"<result>(.*?)</result>", re.S)
# A spawn the harness reports as failed or killed did not deliver a final
# response; anything block-shaped inside such a notification is not a completed
# agent's receipt. (Measured: 0 of the 16 non-`completed` notifications in the
# corpus carry a block at all, so this is a guard against a future shape, not a
# filter doing work today.)
NOTIF_REJECT_STATUSES = frozenset({"failed", "killed"})

RawCandidate = namedtuple(
    "RawCandidate",
    ["text", "source_tag", "tool_use_id", "agent_slug_hint", "usage", "start_line", "is_old", "source", "ts",
     # P1 2026-12-23: set only on receipts the old copy could not make (see
     # BACKSTOP below), so every receipt the old copy makes keeps its bytes.
     "backstop", "report_place", "parent_agent_id"],
    defaults=(False, None, None),
)

# --- P1 repair settings (2026-12-23) ------------------------------------------
# Each point is a setting that can be switched without a rebuild: in `<context-dir>/roi/telemetry-extract-settings.json`
# (absent = defaults) or by the CLI flags of the same meaning, which win.
#   helper_receipts  (default True: a helper
#                    run gets its own seat's hours): runs started by another agent. OFF = a
#                    transcript that is itself a side file behaves exactly as
#                    before; the reports found for its helper runs are only
#                    COUNTED (`helper_held_back`), never written. ON = they get a
#                    receipt carrying `parent_agent_id` (Open Decision 11).
#   backstop_steps   (default all five): the new reading places, each switchable:
#                    header (no-📋 header rule), notification (earlier completed
#                    notification bodies, off-format), hand-back, earlier
#                    (earlier messages of the side file), file. Steps hand-back,
#                    earlier, file and header override the rulings
#                    (#2/#7 final message only, text parts only, no-📋 accepted
#                    loss): the operator affirms the amendment before the swap.
#   backstop_since   (default None): an ISO date; backstop receipts older than it
#                    are not made (the back-fill month limit). Receipts the old
#                    copy makes are never filtered.
BACKSTOP_STEPS = ("header", "notification", "hand-back", "earlier", "file")
SETTINGS_FILE = "telemetry-extract-settings.json"
DEFAULT_OPTS = {"helper_receipts": True, "backstop_steps": BACKSTOP_STEPS, "backstop_since": None}
_OPTS = dict(DEFAULT_OPTS)
REPORT_PLACES = ("reply", "final", "notification", "hand-back", "earlier", "file")


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _iter_jsonl_objects(path: Path):
    """Yield parsed JSON objects, one per line. R8: never abort on a bad line.

    A5: opened with `utf-8-sig` so a UTF-8 BOM on line 1 is consumed by the
    decoder instead of being prepended to the first JSON object (which would make
    line 1's `json.loads` fail and silently drop the first transcript event).
    `utf-8-sig` strips a leading BOM if present and otherwise behaves as utf-8.
    A defensive per-line lstrip of a stray BOM char covers mid-stream BOMs too."""
    try:
        f = path.open("r", encoding="utf-8-sig", errors="replace")
    except Exception:
        return
    with f:
        for raw in f:
            raw = raw.lstrip("﻿").strip()
            if not raw:
                continue
            try:
                yield json.loads(raw)
            except Exception:
                continue  # skip bad line, keep going


def _content_parts(obj):
    """Normalize message.content (list | str) into a list of part-dicts."""
    msg = obj.get("message") or {}
    content = msg.get("content")
    if isinstance(content, list):
        return [p for p in content if isinstance(p, dict)]
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return []


def _role(obj):
    msg = obj.get("message") or {}
    return msg.get("role") or obj.get("type")


def _timestamp_of(obj):
    return obj.get("timestamp") or (obj.get("message") or {}).get("timestamp")


def _usage_of(obj):
    """Best-effort token usage (R7). Returns int total or None.

    INVARIANT (O6 part 2, 2026-08-01): this function is KEPT and stays the
    main-transcript-line usage reader. On real transcripts a tool_result line
    (user role) never carries message.usage — usage lives only on assistant
    lines (the join defect, gate-spec tech-lead.md section 2.1.1) — so for
    spawn candidates it is a null-returning fallback behind the sidecar
    reader below. It remains live (called as the fallback) and is exercised
    by the golden fixtures, which place usage on the tool_result line."""
    usage = (obj.get("message") or {}).get("usage")
    if not isinstance(usage, dict):
        return None
    total = 0
    found = False
    for k in ("input_tokens", "output_tokens", "cache_read_input_tokens",
              "cache_creation_input_tokens"):
        v = usage.get(k)
        if isinstance(v, (int, float)):
            total += int(v)
            found = True
    return total if found else None


# ---------------------------------------------------------------------------
# Sidecar join (O6 part 2, 2026-08-01) — the subagent's OWN usage
# ---------------------------------------------------------------------------
# A spawn's measured tokens are the SUBAGENT's consumption, recorded in the
# session's sidecar pair (`<session>/subagents/agent-*.meta.json` carrying
# toolUseId + sibling `agent-*.jsonl` carrying per-turn message.usage), not
# anywhere in the parent transcript. The component reader is pricing.py in
# this directory — ONE extraction rule, ONE implementation (request-as-
# billing-unit dedup, components preserved separately, <synthetic> excluded).
# Sidecar absent/unreadable -> fields stay null, loudly noted on stderr (O7);
# never fabricated. The append-only store is never rewritten — the sidecar
# fields appear on NEWLY-extracted receipts only.
try:
    import pricing as _pricing  # same-directory, stdlib-only module
except Exception as _pricing_err:  # loud degrade, never silent (O7)
    _pricing = None
    print(f"telemetry-extract: pricing module unavailable ({_pricing_err}); "
          f"sidecar-measured tokens will stay null", file=sys.stderr)

_SIDECAR_MAPS = {}
_SIDECAR_PARENTS = {}


def _sidecar_map_for(subagents_dir: Path) -> dict:
    """{toolUseId: sidecar .jsonl Path} for one session's subagents dir.
    Cached per dir; fail-open (an unreadable meta is skipped). Also caches
    {toolUseId: parentAgentId} for `_sidecar_parents_for` (P1, read from the
    same meta files, so a helper is known by its own meta, not by guesswork)."""
    key = str(subagents_dir)
    if key in _SIDECAR_MAPS:
        return _SIDECAR_MAPS[key]
    m, parents = {}, {}
    try:
        if subagents_dir.is_dir():
            for meta in subagents_dir.glob("agent-*.meta.json"):
                try:
                    mj = json.loads(meta.read_text(encoding="utf-8"))
                    tid = mj.get("toolUseId")
                except Exception:
                    continue
                if tid:
                    m[tid] = meta.with_name(
                        meta.name[:-len(".meta.json")] + ".jsonl")
                    if mj.get("parentAgentId"):
                        parents[tid] = str(mj.get("parentAgentId"))
    except Exception:
        pass
    _SIDECAR_MAPS[key] = m
    _SIDECAR_PARENTS[key] = parents
    return m


def _sidecar_parents_for(subagents_dir: Path) -> dict:
    """{toolUseId: parentAgentId} for the helper runs in one subagents dir."""
    _sidecar_map_for(subagents_dir)
    return _SIDECAR_PARENTS.get(str(subagents_dir), {})


def _subagents_dirs(transcript_path: Path):
    """(old_dir, new_dir) for one transcript. P1 step 0: a transcript that is
    itself a side file (`<session>/subagents/agent-<id>.jsonl`) has its helpers'
    side files BESIDE it, in its own folder; the old rule looked one folder too
    deep (`…/agent-<id>/subagents`, never present). For a main transcript the
    two are the same folder."""
    old = transcript_path.with_suffix("") / "subagents"
    new = transcript_path.parent if transcript_path.parent.name == "subagents" else old
    return old, new


def _sidecar_usage_for(transcript_path: Path, tool_use_id: str, subagents_dir=None):
    """Resolve + read the spawn's sidecar. Returns (payload | None, reason).

    payload = {"measured_tokens": int, "components": {...}, "sidecar": name}
    measured_tokens = deduped input_tokens + output_tokens (the frozen
    drift-freeze v2 definition). components preserves all four token
    components separately (never pre-summed): input_tokens, output_tokens,
    cache_read_input_tokens, cache_write_5m_tokens."""
    if _pricing is None:
        return None, "pricing module unavailable"
    if subagents_dir is None:  # the pre-P1 rule, kept as the default
        subagents_dir = transcript_path.with_suffix("") / "subagents"
    sc =_sidecar_map_for(subagents_dir).get(tool_use_id)
    if sc is None:
        return None, f"no surviving sidecar in {subagents_dir}"
    if not sc.exists():
        return None, f"sidecar meta present but jsonl missing ({sc.name})"
    try:
        turns = _pricing.extract_turns(sc)
    except Exception as e:
        return None, f"sidecar unreadable ({type(e).__name__}: {e})"
    comps = {k: 0 for k in _pricing.COMPONENTS}
    counted = 0
    for t in turns:
        if t.model == _pricing.SYNTHETIC_MODEL:
            continue  # sentinel, not a model; never counted (all-zero anyway)
        for k in _pricing.COMPONENTS:
            comps[k] += t.components[k]
        counted += 1
    return {
        "measured_tokens": comps["input_tokens"] + comps["output_tokens"],
        "components": comps,
        "sidecar": sc.name,
    }, None


def _tool_result_text(part) -> str:
    """Flatten a tool_result's content into a single string."""
    c = part.get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        out = []
        for x in c:
            if isinstance(x, dict) and x.get("type") == "text":
                out.append(x.get("text", ""))
            elif isinstance(x, str):
                out.append(x)
        return "\n".join(out)
    return ""


def _parse_task_notification(text: str):
    """Parse an async-spawn `<task-notification>` string.

    Returns `(tool_use_id, result_body)` for a notification that could carry a
    receipt, or None to skip. Skips (in order): non-notifications; notifications
    whose `<status>` is in NOTIF_REJECT_STATUSES; notifications with no
    `<tool-use-id>` (10 in the corpus — with no join key they could never be
    attributed to a spawn, and an unkeyed receipt degrades dedup exactly the way
    the rejected sidecar sweep did); notifications with no `<result>`.

    The body is `html.unescape`d because the harness HTML-escapes it — 929 of
    1,161 corpus notifications carry `&amp;`/`&lt;`/`&gt;`/`&quot;`, so an
    un-unescaped Audit Block reaches the parser with mangled `Found &amp; fed`
    lines. Unescaping is unconditional (a body with no entities is unchanged),
    which is what the audit's named design specifies; the residual cost is that
    a literal `&amp;` an agent actually typed becomes `&` in the stored block
    text. That is cosmetic — it touches no `[section]` line, count, or ID — and
    it is deterministic, so `block_hash` and therefore dedup stay stable."""
    if TASK_NOTIFICATION_MARKER not in text:
        return None
    st = NOTIF_STATUS_RE.search(text)
    if st and st.group(1).strip().lower() in NOTIF_REJECT_STATUSES:
        return None
    tid_m = NOTIF_TOOL_USE_ID_RE.search(text)
    if not tid_m:
        return None
    res_m = NOTIF_RESULT_RE.search(text)
    if not res_m:
        return None
    return tid_m.group(1), html.unescape(res_m.group(1))


def _slug_from_prompt(prompt: str) -> str:
    """[agent-key] in description-equivalent header, else display-name->slug."""
    # In spawn prompts the agent-key convention lives in the Task description, not
    # the prompt body; but the prompt does carry "You are **{emoji} {Name}**".
    m = DISPLAY_NAME_RE.search(prompt)
    if m:
        name = m.group(1).strip()
        # strip any leading emoji/punctuation tokens
        name = re.sub(r"^[^A-Za-z]+", "", name).strip()
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        if slug:
            return slug
    return "unknown-agent"


def _spawn_identity(part):
    """Genuine-spawn identity of ONE content part, or None.

    Returns (tool_use_id, slug, prompt). Genuine = an Agent/Task tool_use whose
    description opens with `[agent-key]` (the preferred slug source; grammar
    shared with the builder's `_DISPATCH_TAG_RE`) OR whose prompt carries the
    identity sentinel `You are **…**` (slug derived from the display name).
    Neither → None: ad-hoc research spawns stay out (25 measured in 30 days,
    all ad-hoc). This is THE ONE definition of "genuine spawn": PASS 1 and
    `_count_spawns_jsonl` both call it, so the capture-rate numerator and
    denominator can never drift apart (CA M7 / TL M5)."""
    if part.get("type") != "tool_use" or part.get("name") not in ("Agent", "Task"):
        return None
    tid = part.get("id")
    if not tid:
        return None
    inp = part.get("input") or {}
    prompt = inp.get("prompt", "") or ""
    desc = inp.get("description", "") or ""
    dm = AGENT_ID_IN_DESC_RE.match(desc)
    if dm:
        return tid, dm.group(1), prompt
    if IDENTITY_SENTINEL_RE.search(prompt):
        return tid, _slug_from_prompt(prompt), prompt
    return None


def _spawn_map_for(path):
    """PASS 1: {tool_use_id: {slug, prompt, ts}} for one transcript. `ts` is
    the spawning assistant line's timestamp — the capture-rate window key."""
    spawn_map = {}
    for obj in _iter_jsonl_objects(path):
        ts = _timestamp_of(obj)
        for part in _content_parts(obj):
            ident = _spawn_identity(part)
            if ident:
                tid, slug, prompt = ident
                # 23 Dec 2026: the host also writes undated copies of earlier
                # messages ("api-request-blob" lines). A copy must never wipe
                # the date the real spawn line gave.
                if ts is None and tid in spawn_map:
                    continue
                spawn_map[tid] = {"slug": slug, "prompt": prompt, "ts": ts}
    return spawn_map


def _notification_status(text: str):
    """(tool_use_id, lowercased status) of a `<task-notification>` string, or
    None. Read regardless of status — the capture line must know which spawns
    the harness reported failed/killed (excluded from its denominator) even
    though `_parse_task_notification` rightly refuses their bodies."""
    if TASK_NOTIFICATION_MARKER not in text:
        return None
    tid_m = NOTIF_TOOL_USE_ID_RE.search(text)
    if not tid_m:
        return None
    st = NOTIF_STATUS_RE.search(text)
    return tid_m.group(1), (st.group(1).strip().lower() if st else "")


# The loose-hit token for the capture line's buckets: if this substring appears
# on ANY keyed surface of an uncovered spawn (its tool_result, its completed
# notification body, any assistant text in its sidecar) and no receipt was
# accepted, that spawn is `extractor-residual`, not `no-block-anywhere`.
LOOSE_HIT_TOKEN = "spawn audit block"


def _sidecar_final_message(sidecar_path):
    """Return (final_text, final_ts, all_text) for one subagent sidecar.

    "Final assistant message" = every assistant row sharing the `requestId` of
    the LAST TEXT-BEARING assistant row (175 of 400 measured sidecars split one
    message across several rows; 18 end on a tool_use row after the text that
    carries the block — the requestId group and the text-bearing anchor cover
    both). TEXT parts only: `tool_use.input` is never read, so a block the agent
    quoted into a fixture via Write cannot be mistaken for its emission (the
    decoy class the sweep was rejected for). `final_ts` = the timestamp of the
    last row of that group — the receipt's `ts`, so a back-fill lands on the
    original date, never on the run date (QA F5). `all_text` = every assistant
    text part in the file, used ONLY to classify an uncovered spawn for the
    capture line (block-in-earlier-message-only vs no-block-anywhere) — never
    to select a block (ruling #2 reads the final message only). Mirrors
    pricing.extract_turns' requestId grouping; deliberately not imported.
    Fail-open: (None, None, all_text) when the sidecar has no assistant text."""
    rows = []
    for obj in _iter_jsonl_objects(sidecar_path):
        if _role(obj) != "assistant":
            continue
        texts = [p.get("text", "") or "" for p in _content_parts(obj)
                 if p.get("type") == "text"]
        rows.append((obj.get("requestId"), _timestamp_of(obj),
                     "\n".join(t for t in texts if t)))
    all_text = "\n".join(t for _, _, t in rows if t)
    anchor = None
    for idx in range(len(rows) - 1, -1, -1):
        if rows[idx][2].strip():
            anchor = idx
            break
    if anchor is None:
        return None, None, all_text
    rid = rows[anchor][0]
    group = [r for r in rows if rid and r[0] == rid] or [rows[anchor]]
    final_text = "\n".join(t for _, _, t in group if t)
    return final_text, group[-1][1], all_text


# ---------------------------------------------------------------------------
# P1 backstop readers (2026-12-23, spec features/p1/diag/SPEC.md section 4)
# ---------------------------------------------------------------------------
# Header rule (off-format path only): a header with no 📋 counts only when it is
# the first non-blank line of the text examined (after an optional ``` fence)
# and at least two known sections follow. NEW_HEADER_RE is NOT touched, so the
# standard path and the validator still call the layout wrong.
# 24 Dec 2026: rule characters (- and box lines) may sit around the header, and a heading may
# carry a number or a short label first ("## 12. Spawn Audit Block", "## UI Designer: Spawn Audit Block").
_HEAD_LABEL = r"(?:#+\s*(?:\d+[.)]\s*|[^\n:\[\]]{1,40}:\s*)?)?"
_RULE_CHARS = "\\-\u2500-\u257F"  # not "=": the === header stays with _canonical_record
_RULE_LINE_RE = re.compile(r"^\s*[" + _RULE_CHARS + r"]{3,}\s*$")
_BARE_HEADER_RE = re.compile(r"^\s*" + _HEAD_LABEL + r"(?:[" + _RULE_CHARS + r"]+\s*)?\**\s*Spawn Audit Block\b[^\n]*$",
                             re.IGNORECASE)
_KNOWN_SECTIONS = ("Pre-Execution Loads", "Context Injected", "Outputs", "Decision Records",
                   "Context Records")
# File surface: a line that begins like a record (a header line, with or without
# 📋, or a `[Pre-Execution Loads]` line, bold or backtick wrapper allowed).
_REC_START_RE = re.compile(
    r"^\s*" + _HEAD_LABEL + r"(?:=+\s*)?(?:\**\s*(?:\U0001F4CB\s*)?\**\s*Spawn Audit Block\b"
    r"|(?:\*\*|`)?\[Pre-Execution Loads\])", re.IGNORECASE)
_HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
_HERESTRING_RE = re.compile(r"@(['\"])\s*$")
_REDIRECT_RE = re.compile(
    r"(?:(?<![0-9&])>>?|\btee\s+(?:-a\s+)?|\b(?:Set-Content|Out-File|Add-Content)\s+"
    r"(?:-(?:Literal)?Path\s+|-FilePath\s+)?)\s*"
    # 24 Dec 2026 (QA F2): a quoted target is read whole, spaces included.
    r"(?:\"([^\"\n]+)\"|'([^'\n]+)'|([^\s\"'<>|;&()]+))", re.IGNORECASE)


def _known_section_count(block_text: str) -> int:
    names = set()
    for line in block_text.split("\n")[1:]:
        m = SECTION_RE.match(line.strip())
        if m:
            for k in _KNOWN_SECTIONS:
                if m.group(1).strip().startswith(k):
                    names.add(k)
    return len(names)


def _header_rule(text: str):
    """The record of `text` read under the header rule, or None."""
    lines = (text or "").split("\n")
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    fenced = i < len(lines) and lines[i].strip().startswith("```")
    if fenced:
        i += 1
    while i < len(lines) and (not lines[i].strip() or _RULE_LINE_RE.match(lines[i])):
        i += 1
    if i >= len(lines) or "\U0001F4CB" in lines[i] or not _BARE_HEADER_RE.match(lines[i]):
        return None
    if fenced:  # the record ends at the closing fence; the reply after it stays out
        for j in range(i + 1, len(lines)):
            if lines[j].strip().startswith("```"):
                lines = lines[:j]
                break
    lines[i] = "\U0001F4CB Spawn Audit Block"
    t2 = "\n".join(lines)
    for (_, b, is_old) in extract_blocks(t2):
        if (not is_old and b.split("\n")[0].strip() == "\U0001F4CB Spawn Audit Block"
                and _known_section_count(b) >= 2):
            return b
        break
    return _canonical_record(t2)  # requires two known sections itself


def _read_report(text: str, steps, standard=True):
    """First acceptable record in one message-like text: the standard reader
    (first A4-passing block, as `_accept_keyed_blocks` would take it), then the
    off-format rewrite (must open the text), then the header rule (if the
    `header` step is on). Returns the block text, or None."""
    if not text:
        return None
    if standard:
        for (_, b, is_old) in extract_blocks(text):
            if is_old or _has_section_line(b):
                return b
    rec = _canonical_record(text)
    if rec:
        return rec
    if "header" in steps:
        return _header_rule(text)
    return None


def _read_file_report(text: str, steps):
    """File surface: the whole text first, then from every line that begins
    like a record (a record under a heading in the middle of a record file)."""
    got = _read_report(text, steps)
    if got:
        return got
    lines = (text or "").split("\n")
    for i, ln in enumerate(lines):
        if i and _REC_START_RE.match(ln):
            got = _read_report("\n".join(lines[i:]), steps)
            if got:
                return got
    return None


def _redirect_target(line: str):
    m = _REDIRECT_RE.search(line or "")
    return next((g for g in m.groups() if g), None) if m else None


def _shell_bodies(cmd: str):
    """[(target or None, body)] for every heredoc / PowerShell here-string in a
    shell command. A body with no target file (for example `python - <<'E'`) is
    returned with target None, and is therefore never 'named'."""
    out, lines, i = [], (cmd or "").split("\n"), 0
    while i < len(lines):
        ln = lines[i]
        m = _HEREDOC_RE.search(ln)
        if m:
            delim, body, j = m.group(2), [], i + 1
            while j < len(lines) and lines[j].strip() != delim:
                body.append(lines[j])
                j += 1
            out.append((_redirect_target(ln.replace(m.group(0), " ")), "\n".join(body)))
            i = j + 1
            continue
        m2 = _HERESTRING_RE.search(ln)
        if m2:
            q, body, j = m2.group(1), [], i + 1
            while j < len(lines) and not lines[j].lstrip().startswith(q + "@"):
                body.append(lines[j])
                j += 1
            tail = lines[j] if j < len(lines) else ""
            out.append((_redirect_target(ln[:m2.start()]) or _redirect_target(tail), "\n".join(body)))
            i = j + 1
            continue
        i += 1
    return out


def _sidecar_surfaces(sidecar_path):
    """Every place in one side file a report may sit, each list latest first:
    (final, earlier, handbacks, files). final = (text, ts) of the final message
    (the same requestId grouping as `_sidecar_final_message`); earlier = [(text,
    ts)] of the other assistant messages; handbacks = [(message, ts)] of
    `SubagentHandback` calls; files = [(path, body, ts)] of Write content, Edit
    new_string and shell heredoc / here-string bodies."""
    groups, order = {}, []
    handbacks, files = [], []
    for idx, obj in enumerate(_iter_jsonl_objects(sidecar_path)):
        if _role(obj) != "assistant":
            continue
        ts = _timestamp_of(obj)
        rid = obj.get("requestId") or f"\x00row{idx}"
        for p in _content_parts(obj):
            kind = p.get("type")
            if kind == "text" and (p.get("text") or "").strip():
                g = groups.setdefault(rid, {"texts": [], "ts": ts, "last": idx})
                g["texts"].append(p.get("text") or "")
                g["ts"], g["last"] = ts, idx
            elif kind == "tool_use":
                inp = p.get("input") if isinstance(p.get("input"), dict) else {}
                name = p.get("name")
                if name == "SubagentHandback" and isinstance(inp.get("message"), str):
                    handbacks.append((inp["message"], ts))
                elif name == "Write" and isinstance(inp.get("content"), str):
                    files.append((str(inp.get("file_path") or ""), inp["content"], ts))
                elif name == "Edit" and isinstance(inp.get("new_string"), str):
                    files.append((str(inp.get("file_path") or ""), inp["new_string"], ts))
                elif name in ("Bash", "PowerShell") and isinstance(inp.get("command"), str):
                    for target, body in _shell_bodies(inp["command"]):
                        files.append((target or "", body, ts))
    msgs = sorted(groups.values(), key=lambda g: g["last"])
    msgs = [("\n".join(g["texts"]), g["ts"]) for g in msgs]
    final = msgs[-1] if msgs else (None, None)
    earlier = list(reversed(msgs[:-1]))
    return final, earlier, list(reversed(handbacks)), list(reversed(files))


def _file_named(path: str, texts) -> bool:
    """True when the file's own name (with an extension) appears in one of the
    run's own texts: its final message, a hand-back message or a completed
    notification body."""
    base = re.split(r"[\\/]", path or "")[-1]
    if not base or "." not in base or len(base) < 5:
        return False
    # 24 Dec 2026 (QA F3): the whole name, not a substring (`record.md` is not
    # named by `dr-record.md`). A sentence's full stop after the name is fine.
    pat = re.compile(r"(?<![A-Za-z0-9_.\-])" + re.escape(base)
                     + r"(?![A-Za-z0-9_\-]|\.[A-Za-z0-9_\-])")
    return any(pat.search(t or "") for t in texts)


# ---------------------------------------------------------------------------
# THE harness adapter — three-pass structural join (design §2; PASS 3 2026-08-29)
# ---------------------------------------------------------------------------
def _accept_keyed_blocks(path, spawn_map, tid, text, source, ts, fallback_usage,
                         subagents_dir=None, backstop=False, report_place=None,
                         parent_agent_id=None):
    """Yield RawCandidate for every acceptable block in `text`, keyed to `tid`.

    Shared by the two SPAWN-KEYED accept paths — SOURCE (a) tool_result (sync
    spawns) and SOURCE (c) task-notification (async spawns). Deliberately ONE
    implementation: both paths must apply the same A4 section guard, the same
    lazy once-per-payload sidecar resolution, and the same loud-on-failure
    stderr note, and a shared helper guarantees that where duplication would
    only promise it."""
    side_payload = None
    side_resolved = False
    for (ln, block, is_old) in extract_blocks(text):
        # A4: reject header-line-only prose (no [section] line). v1-legacy
        # blocks legitimately have no [section] markers, so the guard applies
        # to new-format blocks only.
        if not is_old and not _has_section_line(block):
            continue
        # O6 part 2: the spawn's measured usage lives in the subagent's
        # sidecar, not on the (user-role) line carrying the block. Resolve
        # lazily, once per accepted payload; on failure the fields stay null
        # and the reason is loud on stderr (O7) — never fabricated. The
        # sidecar is keyed on toolUseId, so it resolves identically for a
        # sync tool_result and an async notification.
        if not side_resolved:
            side_resolved = True
            side_payload, side_reason = _sidecar_usage_for(path, tid, subagents_dir)
            if side_payload is None:
                print(
                    f"telemetry-extract: measured_tokens stays "
                    f"null for tool_use_id={tid} "
                    f"({path.name}): {side_reason}",
                    file=sys.stderr)
        yield RawCandidate(
            text=block, source_tag=path.name,
            tool_use_id=tid, agent_slug_hint=spawn_map[tid]["slug"],
            usage=(side_payload if side_payload is not None
                   else fallback_usage),
            start_line=ln, is_old=is_old,
            source=source, ts=ts,
            backstop=backstop, report_place=report_place,
            parent_agent_id=parent_agent_id,
        )


def iter_receipts_from_jsonl(path, *, include_assistant_text=False, stats=None):
    """Yield RawCandidate for every accepted Spawn Audit Block in a transcript.

    Three passes (design §2; PASS 3 added 2026-08-29):

    PASS 1 builds {tool_use_id: {slug, prompt, ts}} from genuine Agent/Task
    spawns via `_spawn_identity` — genuine = `[agent-key]` description OR the
    `You are **…**` identity sentinel (ruling #3; spawns with neither stay out).
    The SAME helper feeds `_count_spawns_jsonl`, so the capture-rate numerator
    and denominator cannot drift apart.

    PASS 2 accepts blocks from (a) tool_results whose tool_use_id is in the
    spawn map [sync spawns], (b) gated assistant-text leading with the block
    header [OFF by default], or (c) user-role `<task-notification>` strings whose
    `<tool-use-id>` is in the spawn map [async/background spawns — the default
    spawn mode; added 2026-08-02 per round-3 audit F1]. (a) and (c) are disjoint
    by construction and measured to be so (428 tool_use_ids carry a block only
    in a tool_result, 800 only in a notification, ZERO in both — a spawn is
    either synchronous or backgrounded, never both).

    PASS 3 — the keyed sidecar READ, backstop only (ruling #2): runs AFTER PASS 2
    has finished the whole file, over `spawn_map − covered` (the tids (a)/(c)
    yielded nothing for), so "only when neither surface carries a block" is
    structural, not a streaming guess — a notification later in the file can
    never lose to the sidecar (CA M4 / QA F4). INVARIANT: it iterates the
    transcript's spawn map, NEVER the `subagents/` directory — that is what
    keeps it from becoming the rejected sweep; every `sidecar-keyed` receipt
    therefore carries a tool_use_id PASS 1 registered. One sidecar per tid,
    joined by meta.json `toolUseId` via `_sidecar_map_for`; the FIRST A4-passing
    block in the assistant TEXT parts of the sidecar's final message (ruling #7,
    amending #2's "last": filter by A4 first, then select, so a closing
    "…as in the 📋 Spawn Audit Block above" line can never eat the spawn);
    receipt `source="sidecar-keyed"`, `ts` = that message's timestamp (falling
    back to the spawn's own tool_use timestamp — never the run time),
    `source_tag` = the PARENT transcript name, usage from the sidecar exactly as
    for (a)/(c). Spawns whose notification status is failed/killed are not read
    (the harness says no final response was delivered — the same rule SOURCE
    (c) applies). When this transcript IS a sidecar (recursive dir mode) it has
    no `subagents/` child, so PASS 3 no-ops: nested depth-2 TaskOutput spawns
    are a stated residual. So is a block that lives only in an EARLIER
    message of the sidecar (5 measured in 30 days) — reported in the capture
    line's `block-in-earlier-message-only` bucket, never recovered here.

    The write-layer dedup key (`tool_use_id:block_hash[:12]`) stays the backstop
    behind this backstop; `write_receipts` adds a belt: a `sidecar-keyed`
    receipt is skipped when its tool_use_id already has ANY receipt.

    `stats` (optional dict): receives per-spawn capture telemetry under
    stats["spawns"][tid] = {ts, rejected, covered, loose_hit, earlier_only,
    source_file} for `capture_rate()`.
    """
    path = Path(path)
    opts = _OPTS
    steps = set(opts.get("backstop_steps") or ())
    helpers_on = bool(opts.get("helper_receipts"))
    since = _parse_iso(opts["backstop_since"]) if opts.get("backstop_since") else None
    # P1 step 0: where the side files are. `usage_dir` serves the receipts the old
    # copy also makes; with helpers OFF it is the old folder, so those receipts
    # keep their bytes (measured_tokens included).
    old_dir, new_dir = _subagents_dirs(path)
    is_side = new_dir != old_dir
    usage_dir = new_dir if helpers_on else old_dir
    parents = _sidecar_parents_for(new_dir)

    def _parent_of(tid):
        return parents.get(tid) if helpers_on else None

    # ---------- PASS 1: build the spawn map ----------
    spawn_map = _spawn_map_for(path)
    covered, rejected, loose, earlier_only = set(), set(), set(), set()
    place_of, notif_bodies, held_back = {}, {}, set()

    def _note_loose(tid, text):
        if LOOSE_HIT_TOKEN in text.lower():
            loose.add(tid)

    # ---------- PASS 2: accept blocks from the two spawn-keyed surfaces ----------
    seen_hashes = set()
    for obj in _iter_jsonl_objects(path):
        ts = _timestamp_of(obj)

        # SOURCE (a) — tool_result whose tool_use_id is a genuine spawn [PRIMARY,
        # synchronous spawns]. _usage_of(obj) remains the fallback behind the
        # sidecar (None on real transcripts; populated by the golden fixtures).
        for part in _content_parts(obj):
            if part.get("type") == "tool_result":
                tid = part.get("tool_use_id")
                if tid in spawn_map:
                    text = _tool_result_text(part)
                    _note_loose(tid, text)
                    for cand in _accept_keyed_blocks(
                        path, spawn_map, tid, text,
                        "tool_result", ts, _usage_of(obj), usage_dir,
                        parent_agent_id=_parent_of(tid),
                    ):
                        covered.add(tid)
                        place_of.setdefault(tid, "reply")
                        yield cand

        # SOURCE (c) — user-role <task-notification> whose <tool-use-id> is a
        # genuine spawn [PRIMARY, async/background spawns — the default mode].
        # Role-gated: every one of the 1,161 notifications in the corpus is
        # user-role, and gating keeps an assistant that merely *quotes* a
        # notification out of the receipt stream. There is no message.usage on
        # this line, so the sidecar is the only usage source (fallback None).
        if _role(obj) == "user":
            for part in _content_parts(obj):
                if part.get("type") != "text":
                    continue
                raw = part.get("text", "") or ""
                st = _notification_status(raw)
                if st and st[0] in spawn_map and st[1] in NOTIF_REJECT_STATUSES:
                    rejected.add(st[0])
                notif = _parse_task_notification(raw)
                if notif is None:
                    continue
                tid, body = notif
                if tid not in spawn_map:
                    continue
                _note_loose(tid, body)
                if st and st[1] == "completed":
                    notif_bodies.setdefault(tid, []).append((body, ts))
                for cand in _accept_keyed_blocks(
                    path, spawn_map, tid, body, "task-notification", ts, None,
                    usage_dir, parent_agent_id=_parent_of(tid),
                ):
                    covered.add(tid)
                    place_of.setdefault(tid, "reply")
                    yield cand

        # SOURCE (b) — assistant-role text that LEADS with the block [GATED, OFF]
        if include_assistant_text and _role(obj) == "assistant":
            for part in _content_parts(obj):
                if part.get("type") == "text":
                    t = part.get("text", "")
                    head = t[:200]
                    if NEW_HEADER_RE.search(head) and "[Pre-Execution Loads]" in t:
                        for (ln, block, is_old) in extract_blocks(t):
                            # A4: same section-line guard as SOURCE (a).
                            if not is_old and not _has_section_line(block):
                                continue
                            h = block_hash(block)
                            if h in seen_hashes:
                                continue
                            seen_hashes.add(h)
                            yield RawCandidate(
                                text=block, source_tag=path.name,
                                tool_use_id=None, agent_slug_hint=None,
                                usage=None, start_line=ln, is_old=is_old,
                                source="assistant-text", ts=ts,
                            )
        # EXCLUDE BY CONSTRUCTION: every other tool_result + plain user/assistant
        # text. These are the decoy class that produced the misleading 22% rate.

    # ---------- PASS 3: keyed sidecar READ over spawn_map − covered ----------
    # Iterates the SPAWN MAP (never the subagents/ directory): the invariant.
    # P1 (2026-12-23): when this transcript is itself a side file, its side-file
    # folder is its own (step 0). Helper runs OFF: such a transcript behaves as
    # before (the old folder never exists, so nothing below ran for it); the
    # reports of its helper runs are only counted (`held_back`).
    sidecars = _sidecar_map_for(new_dir)
    for tid in spawn_map:
        if tid in covered or tid in rejected:
            continue
        hold = False
        if is_side and not helpers_on:
            if not parents.get(tid):
                continue                     # exactly the pre-P1 no-op
            hold = True                      # a helper run: count, never write
        sc = sidecars.get(tid)
        have_sc = sc is not None and sc.exists()
        spawn_ts = spawn_map[tid]["ts"]
        final_text = final_ts = all_text = None
        if have_sc:
            final_text, final_ts, all_text = _sidecar_final_message(sc)
            if not hold:
                _note_loose(tid, all_text)
        found = []                           # [(place, block, ts, source)]
        legacy = not is_side                 # the old copy's own PASS 3 surface
        if final_text and legacy and not hold:
            for cand in _accept_keyed_blocks(
                path, spawn_map, tid, final_text, "sidecar-keyed",
                final_ts or spawn_ts, None,
            ):
                # ruling #7: the FIRST A4-passing block (A4 is applied inside
                # _accept_keyed_blocks BEFORE this selection). tid comes from
                # spawn_map, so it is non-null by construction.
                covered.add(tid)
                place_of[tid] = "final"
                yield cand
                break
            if tid not in covered:
                # Off-format record (2026-12-18): same spawn, same message, the
                # layout rewritten. Still one receipt at most.
                rec_text = _canonical_record(final_text)
                for cand in _accept_keyed_blocks(
                    path, spawn_map, tid, rec_text or "", "sidecar-keyed",
                    final_ts or spawn_ts, None,
                ):
                    covered.add(tid)
                    place_of[tid] = "final"
                    yield cand
                    break
        if tid not in covered:
            # ---- the new reading order; stop at the first hit ----
            if final_text:                                    # step 1 (+ step 0)
                blk = (_read_report(final_text, steps) if not legacy
                       else (_header_rule(final_text) if "header" in steps else None))
                if blk:
                    found.append(("final", blk, final_ts or spawn_ts, "sidecar-keyed"))
            if not found and "notification" in steps:         # step 2
                # an undated copy of a notification takes the date of the
                # dated line with the same body (23 Dec 2026)
                dated = {b: t for b, t in notif_bodies.get(tid, []) if t}
                for body, nts in reversed(notif_bodies.get(tid, [])):
                    blk = _read_report(body, steps, standard=False)
                    if blk:
                        found.append(("notification", blk, nts or dated.get(body) or spawn_ts,
                                      "task-notification"))
                        break
            if have_sc and not found and ({"hand-back", "earlier", "file"} & steps):
                s_final, s_earlier, s_hand, s_files = _sidecar_surfaces(sc)
                if "hand-back" in steps:                      # step 3
                    for msg, hts in s_hand:
                        blk = _read_report(msg, steps)
                        if blk:
                            found.append(("hand-back", blk, hts or spawn_ts, "sidecar-keyed"))
                            break
                if not found and "earlier" in steps:          # step 4
                    for msg, ets in s_earlier:
                        blk = _read_report(msg, steps)
                        if blk:
                            found.append(("earlier", blk, ets or spawn_ts, "sidecar-keyed"))
                            break
                if not found and "file" in steps:             # step 5
                    naming = ([s_final[0] or ""] + [m for m, _ in s_hand]
                              + [b for b, _ in notif_bodies.get(tid, [])])
                    for fpath, body, fts in s_files:
                        if not _file_named(fpath, naming):
                            continue
                        blk = _read_file_report(body, steps)
                        if blk:
                            found.append(("file", blk, fts or spawn_ts, "sidecar-keyed"))
                            break
            for place, blk, bts, src in found:
                if since is not None:
                    t = _parse_iso(bts)
                    if t is not None and t < since:
                        if stats is not None:
                            stats.setdefault("since_dropped", set()).add(tid)
                        break
                if hold:
                    held_back.add(tid)
                    break
                for cand in _accept_keyed_blocks(
                    path, spawn_map, tid, blk, src, bts, None, new_dir,
                    backstop=True, report_place=place, parent_agent_id=parents.get(tid),
                ):
                    covered.add(tid)
                    place_of[tid] = place
                    yield cand
                    break
                break
        if tid not in covered and all_text and not hold:
            if any(not is_old and _has_section_line(b)
                   for (_, b, is_old) in extract_blocks(all_text)):
                earlier_only.add(tid)

    if stats is not None:
        rec = stats.setdefault("spawns", {})
        for tid, info in spawn_map.items():
            rec[tid] = {
                "ts": info["ts"],
                "rejected": tid in rejected,
                "covered": tid in covered,
                "loose_hit": tid in loose,
                "earlier_only": tid in earlier_only,
                "source_file": path.name,
                "place": place_of.get(tid),
            }
        stats.setdefault("helper_held_back", set()).update(held_back)


def iter_receipts_from_text(text, source_tag):
    """Text/stdin mode: no envelope, no join. extract_blocks on raw text."""
    for (ln, block, is_old) in extract_blocks(text):
        yield RawCandidate(
            text=block, source_tag=source_tag,
            tool_use_id=None, agent_slug_hint=None,
            usage=None, start_line=ln, is_old=is_old,
            source="text-mode", ts=None,
        )


def iter_receipts_from_dir(path, *, recursive=False, include_assistant_text=False,
                           stats=None):
    """Glob *.jsonl (non-recursive) / **/*.jsonl (recursive); fan into jsonl.
    `stats` is threaded through to every transcript (capture telemetry)."""
    path = Path(path)
    pattern = "**/*.jsonl" if recursive else "*.jsonl"
    for jsonl in sorted(path.glob(pattern)):
        for cand in iter_receipts_from_jsonl(
            jsonl, include_assistant_text=include_assistant_text, stats=stats
        ):
            yield cand


# ---------------------------------------------------------------------------
# build_receipt — overlay join-derived fields onto the parsed receipt
# ---------------------------------------------------------------------------

def _date_undated_copies(cands):
    """24 Dec 2026 (handover item 8). The host writes undated copies of earlier
    messages ("api-request-blob" lines). When the undated copy of a report
    comes before its dated line, the first receipt took the write time
    (`_now_iso`) and the dated one was then a duplicate: on a fresh store 84
    November receipts had the write time. Now a candidate with no date takes
    the date of the first dated candidate with the same tool_use_id and the
    same text. Nothing else changes; a report with no dated copy keeps the old
    behaviour."""
    cands = list(cands)
    dated = {}
    for c in cands:
        if c.ts and c.tool_use_id:
            dated.setdefault((c.tool_use_id, c.text), c.ts)
    return [c._replace(ts=dated[(c.tool_use_id, c.text)])
            if not c.ts and c.tool_use_id and (c.tool_use_id, c.text) in dated else c
            for c in cands]


def build_receipt(candidate) -> dict:
    receipt = parse_block(
        candidate.text, candidate.source_tag,
        start_line=candidate.start_line, is_old_format=candidate.is_old,
    )
    receipt["source"] = candidate.source
    receipt["ts"] = candidate.ts or _now_iso()
    receipt["tool_use_id"] = candidate.tool_use_id
    # P1: only receipts the old copy could not make carry these, so every
    # receipt the old copy makes keeps its bytes.
    if candidate.backstop:
        receipt["backstop"] = True
        receipt["report_place"] = candidate.report_place
    if candidate.parent_agent_id:
        receipt["parent_agent_id"] = candidate.parent_agent_id

    # [Context Injected] receipt field (O5 — DR-2026-176/178). Attached to
    # NEWLY-extracted receipts only: the append-only audit-receipts.jsonl store
    # is never backfilled or rewritten; historical lines keep their old shape.
    # load_bearing_ids/coverage are self-reported — recorded, never gated.
    receipt["context_injected"] = parse_context_injected(candidate.text)

    # roi.reporting_schema stamp (O2 hours-only switch, 2026-08-01):
    #   "v1-self-report"  — the block carries a [Post-Execution ROI] section
    #                       (the retired self-report emit schema; parsed for
    #                       history by _parse_roi, never published);
    #   "v2-hours-table"  — the block carries no ROI section (post-schema
    #                       receipts; hours are computed downstream from the
    #                       owner-affirmed activity table, never from the block).
    # Stamped on NEWLY-extracted receipts only; the store is never backfilled.
    receipt["roi"]["reporting_schema"] = (
        "v1-self-report" if receipt["roi"].get("reported_raw") else "v2-hours-table")

    # Join slug wins over in-block slug — the join is structurally trustworthy.
    if candidate.agent_slug_hint and candidate.agent_slug_hint != "unknown-agent":
        receipt["agent_slug"] = candidate.agent_slug_hint
        if not receipt["authors"] or receipt["authors"] == ["unknown-agent"]:
            receipt["authors"] = [candidate.agent_slug_hint]

    # Token reconciliation (R7): reported stays authoritative (I2/D2).
    # Two payload shapes (O6 part 2, 2026-08-01):
    #   dict — sidecar-derived: measured_tokens = deduped input+output (the
    #          frozen drift-freeze v2 definition); the four components are
    #          preserved separately on roi.measured_components (the scalar
    #          measured_tokens cannot carry them). New receipts only — the
    #          append-only store is never rewritten.
    #   int  — legacy transcript-line total from _usage_of, byte-identical
    #          behavior (exercised by the golden fixtures).
    if isinstance(candidate.usage, dict):
        measured = candidate.usage["measured_tokens"]
        receipt["roi"]["measured_tokens"] = measured
        receipt["roi"]["measured_components"] = candidate.usage["components"]
        receipt["roi"]["measured_source"] = "sidecar:" + candidate.usage["sidecar"]
        rep = receipt["roi"].get("tokens")
        if rep:
            try:
                receipt["roi"]["drift"] = round(measured / rep, 2)
            except ZeroDivisionError:
                receipt["roi"]["drift"] = None
    elif candidate.usage:
        receipt["roi"]["measured_tokens"] = candidate.usage
        rep = receipt["roi"].get("tokens")
        if rep:
            try:
                receipt["roi"]["drift"] = round(candidate.usage / rep, 2)
            except ZeroDivisionError:
                receipt["roi"]["drift"] = None
    return receipt


# ---------------------------------------------------------------------------
# Dedup — separate, per-run-unbounded .telemetry-dedup (R4)
# ---------------------------------------------------------------------------

def _dedup_key(receipt) -> str:
    """Dedup key (FX-5 / A1): COMPOSITE `tool_use_id:block_hash[:12]` so two
    DISTINCT blocks sharing one tool_use_id (e.g. a joint emission + a follow-up
    block in the same tool_result) both persist. Cross-file replays of the SAME
    block under the same id still collapse (the block_hash matches). Null
    tool_use_id (assistant-text / text-mode) falls back to block_hash only.
    Honors design §3.2 ("tool_use_id | block_hash")."""
    tid = receipt.get("tool_use_id")
    bh = receipt.get("block_hash") or ""
    if tid:
        return f"{tid}:{bh[:12]}"
    return "hash:" + bh


def _load_dedup(context_dir: Path) -> set:
    f = context_dir / ".telemetry-dedup"
    if not f.exists():
        return set()
    try:
        # 24 Dec 2026 (QA X1): one bad byte spoils one key, not the whole ledger. A strict read
        # turned it into an empty set, so every receipt looked new and was appended again.
        return set(x.strip() for x in f.read_text(encoding="utf-8", errors="replace").splitlines()
                   if x.strip())
    except Exception:
        return set()


def _atomic_write(path: Path, text: str) -> None:
    """Temp-file + os.replace (R8). ensure_ascii handled by callers for jsonl.

    The temp name is PER-WRITER (pid + a monotonic counter). Wave A fix 2
    (round-2 data-architect BLOCKER F-2): the shared `.tmp` name meant two
    concurrent writers fought over one file — the injection produced 78
    sharing-violation errors on top of the lost appends. The single-writer lock
    in main() is the real fix; unique temp names are the belt to its braces, and
    they also stop a crashed run from leaving a temp file another run trips on."""
    path.parent.mkdir(parents=True, exist_ok=True)
    global _TMP_SEQ
    _TMP_SEQ += 1
    tmp = path.parent / f"{path.name}.tmp-{os.getpid()}-{_TMP_SEQ}"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    os.replace(tmp, path)


_TMP_SEQ = 0


# ---------------------------------------------------------------------------
# Single-writer lock (Wave A fix 2) — mirrors
# refresh-and-build-dashboard.py::acquire_write_lock. Deliberately a per-file
# copy, not a shared import: this module stays stdlib-only and portable, and
# the runner never import-executes it. Same path, same env var, same stale
# window — change them in lockstep.
# ---------------------------------------------------------------------------

LOCK_ENV = "TELEMETRY_WRITE_LOCK"
LOCK_STALE_SECONDS = 30 * 60


def _acquire_write_lock(context_dir: Path):
    """Serialize store writers behind one O_EXCL lockfile.

    Returns (token, acquired_here). `token` is None when another LIVE process
    holds it — the caller must NOT write. An inherited lock (LOCK_ENV set by a
    parent that already holds it, e.g. refresh-and-build-dashboard.py running
    this as a subprocess) returns ("inherited", False) so we never deadlock
    against our own parent. A lock older than LOCK_STALE_SECONDS is taken over
    with a loud stderr note."""
    import time as _time
    inherited = os.environ.get(LOCK_ENV)
    if inherited:
        return "inherited", False
    lock = Path(context_dir) / "roi" / ".telemetry-write.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    token = f"{os.getpid()}@{datetime.now(timezone.utc).isoformat(timespec='seconds')}"
    for attempt in (1, 2):
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"pid": os.getpid(), "who": "telemetry-extract",
                                     "token": token,
                                     "acquired": datetime.now(timezone.utc)
                                     .isoformat(timespec="seconds")}))
            return token, True
        except FileExistsError:
            if attempt == 2:
                break
            try:
                age = _time.time() - lock.stat().st_mtime
                held = lock.read_text(encoding="utf-8").strip()
            except OSError:
                age, held = 0.0, "<unreadable>"
            if age > LOCK_STALE_SECONDS:
                print(f"telemetry-extract: STALE LOCK TAKEOVER — {lock} is "
                      f"{age/60:.1f} min old, holder {held}; taking over.",
                      file=sys.stderr)
                try:
                    lock.unlink()
                except OSError:
                    pass
                continue
            print(f"telemetry-extract: WRITE LOCK HELD by another run ({held}, age "
                  f"{age/60:.1f} min) — refusing to append as a second concurrent "
                  f"writer. Nothing was written.", file=sys.stderr)
            return None, False
    return None, False


def _release_write_lock(context_dir: Path, token, acquired_here: bool) -> None:
    if not acquired_here or not token:
        return
    lock = Path(context_dir) / "roi" / ".telemetry-write.lock"
    try:
        if lock.exists() and json.loads(lock.read_text(encoding="utf-8")).get("token") == token:
            lock.unlink()
    except (OSError, ValueError):
        pass


def _atomic_append(path: Path, text: str) -> None:
    """Append `text` as UTF-8 bytes at the end of the file (QA F1, 24 Dec 2026).

    The old copy read the whole file as text and wrote it back: one bad UTF-8
    byte made the read fail and the file was replaced by the new rows only
    (9,162,500 -> 3,844 bytes in QA's plant), a CRLF became LF, and a file
    with no final newline had the first new row glued to its last line. Now
    the old bytes are never read as text and never rewritten. If the file
    does not end in a newline, one newline is written first, so the old last
    line keeps its bytes and the new rows start on their own line."""
    data = (text or "").encode("utf-8")
    if not data:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    lead = b""
    if path.exists() and path.stat().st_size > 0:
        with open(path, "rb") as fh:
            fh.seek(-1, os.SEEK_END)
            if fh.read(1) != b"\n":
                lead = b"\n"
    with open(path, "ab") as fh:
        fh.write(lead + data)


# ---------------------------------------------------------------------------
# Writers — OWN richer writer + canonical jsonl (R3: never call os-tracker)
# ---------------------------------------------------------------------------

ROI_MD_HEADER = (
    "# Telemetry ROI Log (audit-block receipts)\n\n"
    "| Time | Source File | Agent | Format | Min Saved | Tokens | Value $ | "
    "Packs | DR Drafted | DR Updated | Drift | tool_use_id/hash |\n"
    "|------|-------------|-------|--------|-----------|--------|---------|"
    "-------|------------|------------|-------|------------------|\n"
)


def _roi_md_row(r) -> str:
    roi = r["roi"]
    loads = r["loads"]
    dr = r.get("decision_records") or {}
    mins = roi["minutes"] if roi["minutes"] is not None else "—"
    toks = roi["tokens"] if roi["tokens"] is not None else "—"
    val = roi["value_usd"] if roi["value_usd"] is not None else "—"
    drift = roi["drift"] if roi["drift"] is not None else "—"
    packs = loads["preload_packs"]["count"]
    packs = packs if packs is not None else "—"
    dr_drafted = len(dr.get("drafted", [])) if dr else 0
    dr_updated = len(dr.get("updated", [])) if dr else 0
    key = r.get("tool_use_id") or ("hash:" + (r.get("block_hash", "")[:12]))
    return (
        f"| {r['ts']} | {r['source_file']} | {r['agent_slug']} | {r['format']} | "
        f"{mins} | {toks} | {val} | {packs} | {dr_drafted} | {dr_updated} | "
        f"{drift} | {key} |\n"
    )


def _jsonl_line(r) -> str:
    return json.dumps(r, ensure_ascii=True) + "\n"


def _interaction_entry(r) -> str:
    dr = r.get("decision_records") or {}
    related = ", ".join((dr.get("drafted", []) + dr.get("updated", []))[:5]) or "—"
    return (
        f"### {r['ts']} | {r['agent_slug']} | {r['format']}\n\n"
        f"**Source**: {r['source']} ({r['source_file']})\n"
        f"**tool_use_id**: {r.get('tool_use_id') or '—'}\n"
        f"**Related DRs**: {related}\n"
        f"**Min saved**: {r['roi']['minutes'] if r['roi']['minutes'] is not None else '—'}\n\n"
        f"---\n\n"
    )


def write_receipts(receipts, context_dir, report=None):
    """Write all telemetry outputs. Dedup-gated (R4). Returns count written.

    Write-layer BELT for the PASS 3 backstop (2026-08-29
    consequence: "the sidecar path must never yield a second receipt for the
    same spawn"). The composite key `tid:hash[:12]` cannot see "same tid,
    second hash", so a `sidecar-keyed` receipt is skipped when ANY existing
    ledger key — or any non-sidecar receipt in this same batch — already
    carries its tool_use_id. A prefix test on the EXISTING key form;
    deliberately NO new key form (the refresh's orphan-ledger reporter mirrors
    `_dedup_key` and would flag one). A `sidecar-keyed` receipt with a null
    tool_use_id is refused here too (belt behind `_refuse_unkeyed_sidecar`)."""
    context_dir = Path(context_dir)
    dedup = _load_dedup(context_dir)
    receipts = list(receipts)
    ledger_tids = {k.split(":", 1)[0] for k in dedup if not k.startswith("hash:")}
    batch_tids = {r.get("tool_use_id") for r in receipts
                  if r.get("source") != "sidecar-keyed" and r.get("tool_use_id")
                  and not r.get("backstop")}
    # P1 widened belt: a `backstop: true` receipt is skipped when its
    # tool_use_id already has ANY receipt in the ledger, any receipt the old
    # copy also makes in this batch, or an earlier backstop receipt in this
    # batch. `batch_tids` above excludes backstop receipts, so the old belt
    # below sees exactly the batch the old copy saw.
    old_tids = batch_tids | {r.get("tool_use_id") for r in receipts
                             if r.get("source") == "sidecar-keyed" and not r.get("backstop")
                             and r.get("tool_use_id")}
    backstop_seen = set()
    backstop_skipped = 0

    roi_rows = []
    jsonl_lines = []
    interaction_lines = []
    dr_event_lines = []
    new_keys = []
    written = 0
    belt_skipped = 0
    by_month = {}

    for r in receipts:
        if r.get("backstop"):
            tid = r.get("tool_use_id")
            if not tid or tid in ledger_tids or tid in old_tids or tid in backstop_seen:
                backstop_skipped += 1
                continue
            backstop_seen.add(tid)
        elif r.get("source") == "sidecar-keyed":
            tid = r.get("tool_use_id")
            if not tid or tid in ledger_tids or tid in batch_tids:
                belt_skipped += 1
                continue
        key = _dedup_key(r)
        if key in dedup:
            continue
        dedup.add(key)
        new_keys.append(key)
        written += 1
        m = by_month.setdefault(str(r.get("ts") or "")[:7] or "unknown",
                                {"all": 0, "backstop": 0, "helper": 0, "by_place": {}})
        m["all"] += 1
        if r.get("backstop"):
            m["backstop"] += 1
            p = r.get("report_place") or "?"
            m["by_place"][p] = m["by_place"].get(p, 0) + 1
        if r.get("parent_agent_id"):
            m["helper"] += 1

        roi_rows.append(_roi_md_row(r))
        jsonl_lines.append(_jsonl_line(r))
        interaction_lines.append(_interaction_entry(r))

        dr = r.get("decision_records") or {}
        for drid in dr.get("drafted", []):
            dr_event_lines.append(f"- {r['ts']} | {drid} | drafted | {r['agent_slug']}\n")
        for drid in dr.get("updated", []):
            dr_event_lines.append(f"- {r['ts']} | {drid} | updated | {r['agent_slug']}\n")

    if belt_skipped:
        print(f"telemetry-extract: sidecar-keyed belt skipped {belt_skipped} "
              f"receipt(s) whose tool_use_id already has a receipt (or is null)",
              file=sys.stderr)
    if report is not None:
        report["written_by_month"] = dict(sorted(by_month.items()))
        report["backstop_belt_skipped"] = backstop_skipped
        report["helper_written"] = sum(m["helper"] for m in by_month.values())
    if written == 0:
        return 0

    # 1) canonical jsonl (system of record)
    receipts_file = context_dir / "roi" / "audit-receipts.jsonl"
    _atomic_append(receipts_file, "".join(jsonl_lines))

    # 2) richer ROI .md (projection)
    roi_md = context_dir / "roi" / "telemetry-roi-log.md"
    if not roi_md.exists() or roi_md.stat().st_size == 0:
        _atomic_write(roi_md, ROI_MD_HEADER)
    _atomic_append(roi_md, "".join(roi_rows))

    # 3) interactions day-log (same on-disk shape os-tracker uses, our own copy)
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    year = date[:4]
    int_file = context_dir / "interactions" / year / f"{date}.md"
    if not int_file.exists():
        _atomic_write(int_file, f"# Interactions — {date} (telemetry-extract)\n\n")
    _atomic_append(int_file, "".join(interaction_lines))

    # 4) DR events appended to decisions index
    if dr_event_lines:
        dr_index = context_dir / "decisions" / "index.md"
        if not dr_index.exists():
            _atomic_write(dr_index, "# Decisions Index\n\n## Telemetry DR events\n\n")
        _atomic_append(dr_index, "".join(dr_event_lines))

    # 5) dedup ledger (unbounded, R4)
    dedup_file = context_dir / ".telemetry-dedup"
    _atomic_append(dedup_file, "".join(k + "\n" for k in new_keys))

    return written


# ---------------------------------------------------------------------------
# Summary (no writes) — design §3.4
# ---------------------------------------------------------------------------

def summary(receipts, spawns_count, capture=None) -> dict:
    """Machine-readable summary (no writes). `by_source` seeds every source
    tag — including `sidecar-keyed` (2026-08-29) — so a zero is printed, never
    silently absent. `capture` is the `capture_rate()` object (None in text /
    stdin modes, which have no spawn map)."""
    receipts = list(receipts)
    total = len(receipts)
    v1 = sum(1 for r in receipts if r["format"] == "v1-legacy")
    non_legacy = total - v1
    value = sum(r["roi"]["value_usd"] or 0 for r in receipts)

    by_source = {"tool_result": 0, "task-notification": 0, "sidecar-keyed": 0,
                 "assistant-text": 0, "text-mode": 0, "no-block-fallback": 0}
    for r in receipts:
        by_source[r["source"]] = by_source.get(r["source"], 0) + 1

    implausible = []
    for r in receipts:
        roi = r["roi"]
        if roi["drift"] is not None and roi["drift"] > 3:
            implausible.append({"source_file": r["source_file"],
                                "reason": "drift>3x", "tool_use_id": r.get("tool_use_id")})
        if roi["value_usd"] and roi["minutes"] is None:
            implausible.append({"source_file": r["source_file"],
                                "reason": "value-no-minutes", "tool_use_id": r.get("tool_use_id")})

    # v2_pass_rate proxy (A3, re-specified 2026-08-01 for the O2 hours-only
    # switch): a block passes if it is non-legacy, has a SKILL.md path, AND
    # satisfies its emit epoch's ROI contract:
    #   - v2-hours-table era (no ROI section; the block carries the
    #     always-present [Context Injected]): ROI absence is CONFORMANT — the
    #     receipt is NOT structurally failed for lacking ROI fields.
    #   - v1-self-report era (ROI section present): the historical contract
    #     holds — reported_raw non-empty and at least one of minutes/tokens/
    #     value_usd parseable. Pure-garbage ROI still fails.
    #   - a block with NEITHER an ROI section NOR [Context Injected] is a
    #     pre-schema truncation and keeps failing (history unchanged).
    def _passes(r):
        roi = r["roi"]
        structural = (r["format"] != "v1-legacy"
                      and bool(r["loads"]["skill_md"]["path"]))
        if not structural:
            return False
        if (roi.get("reporting_schema") == "v2-hours-table"
                and (r.get("context_injected") or {}).get("present")):
            return True
        roi_parsed = (roi["minutes"] is not None
                      or roi["tokens"] is not None
                      or roi["value_usd"] is not None)
        return bool(roi["reported_raw"]) and roi_parsed
    passing = sum(1 for r in receipts if _passes(r))
    pass_rate = round(passing / non_legacy, 4) if non_legacy else 0.0

    # P1: the new receipts, by place and by month (before the write belt, which
    # needs the ledger; write mode reports `backstop.written_by_month`).
    backstop_by_month = {}
    for r in receipts:
        if r.get("backstop"):
            m = backstop_by_month.setdefault(str(r.get("ts") or "")[:7] or "unknown", {})
            p = r.get("report_place") or "?"
            m[p] = m.get(p, 0) + 1

    return {
        "spawns": spawns_count,
        "receipts": total,
        "v1_legacy_count": v1,
        "v2_pass_rate": pass_rate,
        "value_usd": value,
        "implausible": implausible,
        "by_source": by_source,
        "capture": capture,
        "backstop_by_month": dict(sorted(backstop_by_month.items())),
        "helper_receipts": sum(1 for r in receipts if r.get("parent_agent_id")),
    }


# ---------------------------------------------------------------------------
# Capture rate
# ---------------------------------------------------------------------------

CAPTURE_WINDOW_DAYS = 30
# THE OPERATOR'S NUMBER: change it by a new
# ruling, never by editing this constant. It WARNs from its first run
# (86-89% measured 2026-08-29); read as an agent-compliance signal, not
# extractor loss — the three buckets say which. Not a gate, no rollback.
CAPTURE_WARN_THRESHOLD = 0.90
CAPTURE_BUCKETS = ("no-block-anywhere", "block-in-earlier-message-only",
                   "extractor-residual")


def _parse_iso(ts):
    try:
        t = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except Exception:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def capture_rate(stats, *, now=None, days=CAPTURE_WINDOW_DAYS,
                 threshold=CAPTURE_WARN_THRESHOLD) -> dict:
    """receipts ÷ genuine spawns over the window, from the per-spawn telemetry
    `iter_receipts_from_jsonl` records in `stats`.

    NUMERATOR = distinct registered spawn ids with >= 1 accepted receipt —
    never receipt ROWS (multi-pass agents emit 2+ blocks per id: rows read
    90.5% green where spawns read 86.6%; only the second is honest — TL M6).
    DENOMINATOR = registered spawns (identity sentinel OR `[agent-key]`
    description — the same `_spawn_identity` PASS 1 uses) whose spawning
    tool_use timestamp is inside the window, EXCLUDING spawns whose
    task-notification status is failed/killed (harness failures are not
    extractor misses). Spawns without a parseable timestamp are counted in
    neither and reported. Three named buckets partition the uncovered spawns
    (CA M6) so agent non-compliance and extractor loss can never be confused:
      no-block-anywhere            — no loose "Spawn Audit Block" hit on any
                                     keyed surface (agent emitted nothing)
      block-in-earlier-message-only — an A4-passing block exists in the
                                     sidecar but not in its final message
                                     (known loss under rulings #2/#7)
      extractor-residual           — a loose hit exists but no receipt was
                                     accepted (the number to drive to ~0)
    Naming (QA M16): the page's `dispatch_record` uses tagged SIDECARS as its
    denominator and decays with sidecar pruning; this line's denominator is
    the transcript-side spawn map and does not. Different denominators,
    same quantity; this one is the canonical extractor-side reading."""
    now = now or datetime.now(timezone.utc)
    cut = now - timedelta(days=days)
    spawns = (stats or {}).get("spawns") or {}
    registered = covered = excluded = unwindowed = 0
    buckets = {b: 0 for b in CAPTURE_BUCKETS}
    by_place = {p: 0 for p in REPORT_PLACES}
    for r in spawns.values():
        t = _parse_iso(r.get("ts"))
        if t is None:
            unwindowed += 1
            continue
        if t < cut:
            continue
        if r.get("rejected"):
            excluded += 1
            continue
        registered += 1
        if r.get("covered"):
            covered += 1
            if r.get("place") in by_place:
                by_place[r["place"]] += 1
        elif r.get("earlier_only"):
            buckets["block-in-earlier-message-only"] += 1
        elif not r.get("loose_hit"):
            buckets["no-block-anywhere"] += 1
        else:
            buckets["extractor-residual"] += 1
    rate = (covered / registered) if registered else None
    return {
        "window_days": days,
        "covered_spawns": covered,
        "registered_spawns": registered,
        "rate_pct": round(100.0 * rate, 1) if rate is not None else None,
        "threshold_pct": round(100.0 * threshold, 1),
        "warn": bool(rate is not None and rate < threshold),
        "buckets": buckets,
        # P1 fourth figure: where the covered spawns' reports were read (reply =
        # the tool_result / notification surfaces; the rest are side-file places).
        "by_place": by_place,
        "helper_held_back": len((stats or {}).get("helper_held_back") or ()),
        "excluded_failed_or_killed": excluded,
        "spawns_without_timestamp": unwindowed,
        "denominator": ("registered spawns (identity sentinel OR [agent-key] "
                        "description) by tool_use timestamp in the window, minus "
                        "spawns whose task-notification status is failed/killed"),
        "numerator": "distinct registered spawns with >=1 accepted receipt (never rows)",
    }


def capture_line(cap) -> str:
    """One human line for stderr / the refresh log — the same numbers as the
    JSON `capture` object, the denominator named in-line (QA M16)."""
    if not cap or cap.get("rate_pct") is None:
        return "telemetry-extract: capture=n/a (no registered spawns in window)"
    b = cap["buckets"]
    flag = f"WARN<{cap['threshold_pct']:g}%" if cap["warn"] else "ok"
    return (f"telemetry-extract: capture={cap['covered_spawns']}/{cap['registered_spawns']} "
            f"({cap['rate_pct']}%) {flag} [{cap['window_days']}d; registered = sentinel OR "
            f"[agent-key], minus {cap['excluded_failed_or_killed']} failed/killed] "
            f"no-block-anywhere={b['no-block-anywhere']} "
            f"block-in-earlier-message-only={b['block-in-earlier-message-only']} "
            f"extractor-residual={b['extractor-residual']}"
            + (" by-place: " + " ".join(f"{k}={v}" for k, v in cap["by_place"].items())
               if cap.get("by_place") else "")
            + (f" helpers-held-back={cap['helper_held_back']}"
               if cap.get("helper_held_back") else ""))


def helper_line(receipts, opts, capture=None, wrep=None) -> str:
    """Helper runs (started by another agent) on their own line: the setting,
    the helper receipts found in this run, and (write mode) how many were
    written; with the setting off, how many were found but held back."""
    found = sum(1 for r in receipts if r.get("parent_agent_id"))
    line = (f"telemetry-extract: helper receipts: setting="
            f"{'on' if opts.get('helper_receipts') else 'off'} found={found}")
    if wrep is not None and "helper_written" in wrep:
        line += f" written={wrep['helper_written']}"
    held = (capture or {}).get("helper_held_back") or 0
    if not opts.get("helper_receipts"):
        line += f" held-back={held}"
    return line


def _refuse_unkeyed_sidecar(receipts):
    """CA invariant: a `sidecar-keyed` receipt ALWAYS carries the
    tool_use_id PASS 1 registered — one without is the sweep coming back.
    Refuse loudly (stderr) and drop it before summary or write."""
    kept = []
    for r in receipts:
        if r.get("source") == "sidecar-keyed" and not r.get("tool_use_id"):
            print(f"telemetry-extract: REFUSED sidecar-keyed receipt with null "
                  f"tool_use_id ({r.get('source_file')}) — the keyed read must "
                  f"never become a sweep", file=sys.stderr)
            continue
        kept.append(r)
    return kept


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _count_spawns_jsonl(path, *, recursive=False, is_dir=False):
    """Count genuine Agent/Task spawns (size of each file's spawn map) for the
    `spawns` field. The SAME `_spawn_identity` as PASS 1 (sentinel OR
    [agent-key], ruling #3) — this population is the capture-rate
    denominator's; the 30-day windowing and the failed/killed exclusion
    happen in `capture_rate()`. Whole tree, no window (as before)."""
    total = 0
    paths = []
    if is_dir:
        pattern = "**/*.jsonl" if recursive else "*.jsonl"
        paths = sorted(Path(path).glob(pattern))
    else:
        paths = [Path(path)]
    for p in paths:
        total += len(_spawn_map_for(p))
    return total


def _gather(args):
    """Return (receipts:list, spawns:int, capture:dict|None) for the chosen
    mode. Fail-open. `capture` is None in text/stdin modes (no spawn map)."""
    src = args.__dict__["from"]
    include_at = args.include_assistant_text

    if src == "stdin":
        text = sys.stdin.read()
        cands = iter_receipts_from_text(text, "<stdin>")
        return [build_receipt(c) for c in cands], 0, None

    if not args.path:
        print("error: --path required for --from %s" % src, file=sys.stderr)
        return [], 0, None
    p = Path(args.path)

    if src == "text":
        if not p.exists():
            return [], 0, None
        text = p.read_text(encoding="utf-8", errors="replace")
        cands = iter_receipts_from_text(text, p.name)
        return [build_receipt(c) for c in cands], 0, None

    stats = {}
    if src == "dir":
        if not p.is_dir():
            return [], 0, None
        cands = iter_receipts_from_dir(
            p, recursive=args.recursive, include_assistant_text=include_at,
            stats=stats,
        )
        receipts = _refuse_unkeyed_sidecar([build_receipt(c) for c in _date_undated_copies(cands)])
        spawns = _count_spawns_jsonl(p, recursive=args.recursive, is_dir=True)
        return receipts, spawns, capture_rate(stats)

    # default: jsonl
    if not p.is_file():
        return [], 0, None
    cands = iter_receipts_from_jsonl(p, include_assistant_text=include_at, stats=stats)
    receipts = _refuse_unkeyed_sidecar([build_receipt(c) for c in _date_undated_copies(cands)])
    spawns = _count_spawns_jsonl(p)
    return receipts, spawns, capture_rate(stats)


def _load_opts(args):
    """Effective P1 settings: defaults, then the settings file in the context
    dir, then the CLI flags. A bad file or value is loud on stderr and ignored
    (the defaults stand), never a silent change of behaviour."""
    opts = dict(DEFAULT_OPTS)
    f = Path(args.context_dir) / "roi" / SETTINGS_FILE
    if f.exists():
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("not a JSON object")
            for k, v in data.items():
                if k not in DEFAULT_OPTS:
                    print(f"telemetry-extract: settings: unknown key {k!r} ignored ({f})",
                          file=sys.stderr)
                    continue
                opts[k] = v
        except Exception as e:
            print(f"telemetry-extract: settings file unreadable ({f}: {e}); defaults used",
                  file=sys.stderr)
            opts = dict(DEFAULT_OPTS)
    if args.helper_receipts is not None:
        opts["helper_receipts"] = args.helper_receipts == "on"
    if args.backstop_steps is not None:
        opts["backstop_steps"] = [] if args.backstop_steps.strip().lower() == "none" else [
            s.strip() for s in args.backstop_steps.split(",") if s.strip()]
    if args.since is not None:
        opts["backstop_since"] = args.since or None
    opts["helper_receipts"] = opts.get("helper_receipts") is True
    steps = opts.get("backstop_steps")
    if not isinstance(steps, (list, tuple)) or any(s not in BACKSTOP_STEPS for s in steps):
        print(f"telemetry-extract: settings: backstop_steps {steps!r} invalid "
              f"(allowed: {', '.join(BACKSTOP_STEPS)}); all steps used", file=sys.stderr)
        opts["backstop_steps"] = BACKSTOP_STEPS
    opts["backstop_steps"] = tuple(opts["backstop_steps"])
    if opts.get("backstop_since") and _parse_iso(opts["backstop_since"]) is None:
        print(f"telemetry-extract: settings: backstop_since {opts['backstop_since']!r} is not "
              f"a date; no month limit used", file=sys.stderr)
        opts["backstop_since"] = None
    return opts


def main():
    _ensure_utf8_stdout()
    parser = argparse.ArgumentParser(description="Portable Spawn Audit Block telemetry extractor")
    parser.add_argument("--from", dest="from", default="jsonl",
                        choices=["jsonl", "text", "stdin", "dir"],
                        help="input mode (default: jsonl)")
    parser.add_argument("--path", default="", help="file or directory")
    parser.add_argument("--context-dir", default="./context", help="context/ dir for writers")
    parser.add_argument("--summary", action="store_true", help="print JSON summary; NO writes")
    parser.add_argument("--include-assistant-text", action="store_true",
                        help="accept assistant-role text blocks (default OFF)")
    parser.add_argument("--include-no-block-fallback", action="store_true",
                        help="reserved escape hatch (default OFF; no-op)")
    parser.add_argument("--recursive", action="store_true", help="dir mode: recurse")
    parser.add_argument("--helper-receipts", choices=["on", "off"], default=None,
                        help="receipts for runs started by another agent (default on; "
                             "overrides the settings file)")
    parser.add_argument("--backstop-steps", default=None,
                        help="comma list of " + ",".join(BACKSTOP_STEPS) + " or 'none' "
                             "(default all; overrides the settings file)")
    parser.add_argument("--since", default=None,
                        help="ISO date: make no backstop receipt older than this "
                             "(the back-fill month limit; overrides the settings file)")
    args = parser.parse_args()

    global _OPTS
    lock_token, lock_mine = None, False
    try:
        _OPTS = _load_opts(args)
        print(f"telemetry-extract: backstop settings: helper_receipts="
              f"{'on' if _OPTS['helper_receipts'] else 'off'} steps="
              f"{','.join(_OPTS['backstop_steps']) or 'none'} since="
              f"{_OPTS['backstop_since'] or 'none'}", file=sys.stderr)
        receipts, spawns, capture = _gather(args)
        if capture is not None:
            # The human line goes to stderr so the refresh's stderr echo carries
            # it into the log verbatim (WARN below the operator's 90%).
            print(capture_line(capture), file=sys.stderr)

        if args.summary:
            print(helper_line(receipts, _OPTS, capture), file=sys.stderr)
            print(json.dumps(summary(receipts, spawns, capture), ensure_ascii=True, indent=2))
            sys.exit(0)

        # Wave A fix 2: WRITE mode is lock-gated. Losing the race is NOT
        # fail-open — a second concurrent writer is exactly the condition that
        # permanently lost 85% of appends in the round-2 injection, so we exit
        # non-zero having written nothing rather than proceed quietly.
        lock_token, lock_mine = _acquire_write_lock(Path(args.context_dir))
        if lock_token is None:
            sys.exit(9)

        wrep = {}
        written = write_receipts(receipts, args.context_dir, wrep)
        print(helper_line(receipts, _OPTS, capture, wrep), file=sys.stderr)
        print(json.dumps(
            {"receipts_parsed": len(receipts), "written": written,
             "skipped_dedup": len(receipts) - written, "spawns": spawns,
             "capture": capture, "backstop": wrep},
            ensure_ascii=True,
        ))
    except Exception as e:  # fail-open (R8 / I3)
        print(f"telemetry-extract: fail-open ({e})", file=sys.stderr)
    finally:
        _release_write_lock(Path(args.context_dir), lock_token, lock_mine)
    sys.exit(0)


if __name__ == "__main__":
    main()
