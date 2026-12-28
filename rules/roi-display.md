# ROI Display (computed hours-only model — 2026-08-01)

**Agents report nothing about their own value.** The per-spawn `[Post-Execution ROI]` Audit Block section is retired (see `agent-spawn-protocol.md` §2.5 and §3, incl. the migration note for legacy blocks). ROI is now a **pipeline computation and a display concern**, never an agent emission. This rule defines the computed model and its display surfaces; the sensitive-framing control at the bottom is retained unchanged and binds every display surface.

---

## The Computed Model

- **The number is computed, not self-reported.** Hours come from the **owner-affirmed activity table** (`../tools/hooks/baselines.json` → `agents` rows, one affirmed `baseMinutes` time basis per agent seat), resolved per **canonical agent slug** (the frozen alias map's merges; identity for unmapped slugs) by the telemetry pipeline. The published hours come from the maintained table, not from anything agents wrote.
- **No fallback exists.** The table's `_default` row is refused by the resolution chain. A spawn whose canonical slug has no affirmed table row is **counted, not priced**: present in the data with its spawn count, contributing zero hours, shown as "no time basis yet" — never `0 hrs` styled as a measurement, never an estimate.
- **Hours only.** There is **no dollar value figure, no rate table, and no $/hr anywhere in the value chain**. (Agent compute cost is recorded separately as its own input — an expense, never a value figure, and never a ratio against hours; see **Agent Compute Cost** below. Its price table prices tokens, never hours.)
- **Coverage is stated** wherever hours are shown: priced spawns / total receipts, with tool_use_id-level provenance in the dashboard data.
- Always reference product / knowledge work, never coding/development.

## Display Surfaces

| Surface | Generator | What it shows |
|---------|-----------|---------------|
| Operator dashboard | the private operator dashboard pipeline | Computed hours (man-day scaling), coverage, per-agent hours + spawns, counted-not-priced rows visible |
| Weekly email digest | the private operator email-digest pipeline | Trailing-window computed hours, coverage, top contributors by hours |

No per-spawn ROI section, no inline metrics in agent responses, no synthesizer aggregate footer. Agents and gateways simply do the work; the pipeline prices it.

## Record Keeping

The receipts store (`context/roi/audit-receipts.jsonl`, appended by `telemetry-extract.py`) is the record the pipeline prices. Legacy `context/roi/session-log.md` entries and legacy blocks carrying `[Post-Execution ROI]` are history — tolerated-but-ignored per the migration note in `agent-spawn-protocol.md` §3.

## Agent Compute Cost (a separately labelled expense)

The measured compute cost foreseen under "Hours only" is recorded, and any display surface that shows computed hours may also show it under the rules below. It is an **expense of running the agents, never a value of the work**.

- **Tokens are recorded, not dollars.** `tools/hooks/usage-extract.py` writes the token counts of every agent run to `context/roi/usage-ledger.jsonl`, and one audit record for every run to `context/roi/agent-run-log/`. A price is applied only when a figure is shown, by `tools/hooks/pricing.py` from the one price table `tools/hooks/model-rates.json`. There is no other price source.
- **Two labels, never added together.** Runs on the operator's own machine are shown as a **list-price equivalent** ("at API list prices as of <date>; an estimate, not a bill"): it is never added to billed amounts, budgets or credits. Runs that a cloud API billed are shown as **billed** (the API's own figure). No surface shows one figure that combines the two.
- **Never a value, never per hour.** Cost is never shown as the value of the work, never per hour, never as a ratio with hours, and never summed with hours.
- **No default price, no invented zero.** A model with no price shows "no price yet"; a run with no usage data shows "no cost data"; a run that is only partly priced shows "no price yet". Never `$0`.
- **Cost per agent is allowed for every seat**, legal, HR, compliance and privacy included, as its own figure. For those seats the Sensitive Skill ROI Framing below also governs cost wording, on every surface and whether or not hours are shown: cost wording never calls their work review, and never compares the cost with the fees or time of counsel, an HR professional or any other expert reviewer.
- **A changed transcript format fails loudly.** When transcripts exist but no usage can be read, the recorder stops with an error and writes nothing; it never records zero.
- **The receipts store is never changed by cost work.**

---

> **Scope (2026-08-01):** the framing control below is retained verbatim and governs the dashboard, the weekly email digest, and any user-facing surface that displays computed hours for sensitive-domain seats — the retirement of per-spawn ROI reporting changes nothing about it.

## Sensitive Skill ROI Framing (MANDATORY)

Legal, HR, compliance, privacy, and other sensitive skills (per `.claude/rules/sensitive-skill-guardrails.md`) MUST frame ROI as **"time saved on drafting and triage,"** never as anything that implies the skill substitutes for, accelerates, or replaces expert review. The reason is liability framing: describing the skill as saving review time implies it replaces counsel, which is the precise claim we cannot defensibly make — the whole point of the two-pass publication gate (`sensitive-skill-guardrails.md` Section 4) is that a licensed human reviews every sensitive output before action. "Drafting and triage" accurately captures what the skill actually does: produces a structured first pass that a human expert then reviews, validates, and owns.

### Prohibited Phrasings (Non-Exhaustive Enumeration)

The following phrasings — and any semantic equivalent — are PROHIBITED in ROI framing for sensitive skills, in agent responses, in marketing/positioning copy, and in any user-facing surface:

- "time saved on legal review" / "time saved on HR review" / "time saved on compliance review" / "time saved on privacy review"
- "faster legal review" / "faster HR review" / "faster compliance review" / "review acceleration" / "review velocity"
- "saves attorney time" / "saves counsel time" / "reduces attorney hours" / "cuts legal-team workload"
- "legal department efficiency" / "legal team productivity gains" / "HR department efficiency"
- "faster than counsel" / "faster than your attorney" / "faster than human review"
- "[X] hours of legal review saved" / "[X] hours of HR review saved" / "[X] hours of compliance review saved"
- "review at scale" / "scale your legal review" / "review more contracts in less time"
- "AI-accelerated review" / "AI-augmented review" (where the implication is that the AI is doing review work)

The pattern to avoid: anything that implies the deliverable is "review" rather than "drafting and triage scaffold for human review."

### Acceptable Phrasings

The following phrasings ARE acceptable and accurately describe what sensitive skills do:

- "~[X] hrs saved on drafting and triage" / "drafting and triage at scale"
- "first-pass scaffold produced in [time]" / "structured first-pass input for review"
- "structured input prepared for [reviewer role] review" — note: this frames the skill output as INPUT TO review, not as review itself
- "[X] resumes / contracts / clauses structurally extracted in [time], pending human review"
- "drafting time reduced; review time unchanged and required"
- "triage scaffolding produced for human evaluator"

The differentiating principle: the output is **input to the expert's review**, never **a substitute for it**. Phrasings that preserve that distinction are acceptable.

> *Relocated 2026-08-15 (DR-2026-262): worked example (non-normative; every Prohibited/Acceptable phrasing rule remains above) — full text in the companion roi-display.md (sibling of this rules directory; imposes nothing, relaxes nothing).*


---

## Operating Principle

> Moved word for word to the companion `rules-reference/roi-display.md` (imposes nothing, relaxes nothing).
