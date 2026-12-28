# Companion — source-attribution (relocated reference)

> Relocated rationale/reference — the binding rule is `.claude/rules/source-attribution.md`;
> this file imposes nothing and relaxes nothing. Moved VERBATIM 2026-08-15
> (DR-2026-262). Do not edit here
> without the same review the rule itself requires.

---

<!-- from source-attribution · REFERENCE-MOVE · why-this-rule-exists rationale -->

## Why This Rule Exists

Three reasons, in order:

1. **Intellectual honesty + community good citizenship** — when we adopt an open framework (MITRE ATLAS, OWASP, NIST CAISI, CSA AICM, OWASP, PMBOK), an OSS codebase (dbt MetricFlow, DeepEval, Braintrust), or a publicly-shared structure (Anthropic vertical plugins), we say so. We don't repackage other people's work as our own.
2. **Source-licence accuracy** — the operative `Source licence` field records the named source's own licence or published terms. It is source credit, not a statement about which licence governs the V2V file. Sources that require attribution receive it; sources that do not still deserve accurate credit.
3. **Legibility of the "absorb + add value" thesis** — V2V's design philosophy is to absorb proven external structure and add product-organization-specific refinement (scaffolding, sensitivity guardrails, cross-pack integration, V2V phase fit). Attribution makes that thesis visible: readers can see what we adopted, what we added, and why our version is worth using.

---

<!-- from source-attribution · REFERENCE-MOVE · B22 option B, release B (J1 ask 12): Example Attribution Block -->

## Example Attribution Block

For `hr-ai-governance.md` (HR knowledge pack absorbing Anthropic HR Plugin structure):

```
**Adapted from**: Anthropic HR Plugin (released 2026-02-24, claude.com/plugins/human-resources)
**Source licence**: per Anthropic plugin terms (no formal OSS license; publicly documented patterns)
**V2V refinements**:
- Added per-pack `## Findings` + `## Reviewer Checklist` + `## Cannot Assess Without` scaffolding per `sensitive-skill-guardrails.md`
- Added FCRA structural treatment per `sensitive-skill-guardrails.md` §1.4 (Eightfold AI class action 2026-01-20)
- Added EU AI Act high-risk HR coverage (Article 6 + Annex III)
- Added NYC AEDT + Texas TRAIGA jurisdiction-specific obligations
- Added ISO 42001 HR module reference
```

For a pack absorbing multiple sources (e.g., `agentic-security.md`):

```
**Adapted from**:
  - MITRE ATLAS v5.4 (atlas.mitre.org)
  - OWASP LLM Top 10 v2.0 (genai.owasp.org/llm-top-10/)
  - NIST CAISI (nist.gov/ai-safety-institute)
**Source licence**: MITRE ATLAS (CC-BY 4.0), OWASP (CC-BY-SA 4.0), NIST (public domain)
**V2V refinements**:
- Cross-mapped ATLAS tactics to V2V architecture review gates
- Integrated with `/ai-control-audit` skill invocation
- Added agentic-specific failure modes from CSA Agentic Trust Framework
```

For a pack written as original V2V prose that describes a public method:

```
**Sources consulted**: Simon Wardley, Wardley Mapping (published work under CC BY-SA 4.0)
**Source licence**: CC BY-SA 4.0 applies to Simon Wardley's published work
**Our determination**: describes-public-method
**V2V refinements**: Original V2V decision workflow, application guidance, and output structure
```

---


---

<!-- from source-attribution · REFERENCE-MOVE · B22 option B, release B (J1 ask 12): Operating Principle -->

## Operating Principle

> "Absorption with attribution is intellectual honesty. The V2V program is published under CC-BY 4.0 to inherit and contribute to the same commons we draw from."
