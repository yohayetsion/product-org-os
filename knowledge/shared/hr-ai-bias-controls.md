# HR AI Bias Controls Pack

**Pack ID:** `hr-ai-bias-controls`
**Version:** v2.0.0 (draft)
**Status:** Draft — release A part (2), November 2026: awaiting Pass 1 (`hr-dir`) and Pass 2 (`employment-counsel`, first substantive sign-off)
**Owner**: `chro` (Chief People Officer, HR / People Ops Extension Team)
**Cross-team gate:** `employment-counsel` (first-of-type review + ongoing jurisdictional updates)
**Authored:** 2026-04-11
**Phase:** 4A.0 (ships before any HR skill is built)

**Sources consulted**:
- NYC Local Law 144 (NYC Admin Code §20-870 to §20-874) and the NYC DCWP final rules on automated employment decision tools: the AEDT definition quoted in Section 6.1, and the bright-line memo built on it
- EEOC Uniform Guidelines on Employee Selection Procedures (1978): the 4/5ths screening test in Section 2.1
- Fisher's exact test, the Bonferroni and Holm corrections, and Cohen's d with Cohen's effect-size benchmarks: standard statistical methods, named in Sections 2.2 to 2.5
- Stanford / Textio research on gendered language in job descriptions: the "agentic" and "communal" word clusters in Sections 3.1 and 5.2
- US Census Bureau American Community Survey data and Census surname distributions: fixture construction in Section 5.2
- NLTK English stopword list: the text normalization step in Section 5.3
- SHRM compensation benchmarks: a pointer for `/comp-benchmark` only; not ingested
- The laws named in Sections 4.3 and 8 (EU AI Act, GDPR, UK GDPR and the UK Data Protection Act 2018, CCPA / CPRA, Illinois law, Israeli Protection of Privacy Law): named only to route a runtime control; their content, status and dates are in the shared HR AI governance pack (`hr-ai-governance`)
- Regulation (EU) 2026/1744 (OJ L, 2026/1744, 24.7.2026), which amends the EU AI Act, and the UK Data (Use and Access) Act 2025, ss. 118-119: cited in Section 13.3 for the Annex III application date and for the UK regulator's name

**Source licence**: US federal and NYC statutes, rules and agency guidance, and US Census Bureau data, are public sources, with no licence restriction on reference or summary. The EU, UK and Israeli laws are public legal texts, named by citation only. The statistical methods are published academic methods, described here in our own words. The Stanford / Textio research is published work, described in our own words; no text is reproduced. The NLTK stopword list is open-source project data used as a named dependency, under the NLTK project's licence [VERIFY]; it is not reproduced here. SHRM benchmarks are proprietary and named as a pointer only.

**Our determination**: describes-public-method

**V2V refinements**:
- The audit bundle beyond 4/5ths (Fisher's exact test, Cohen's d, intersectional slices, a documented `cannot_audit` state) with blocking thresholds (Section 2)
- The proxy register, including the non-obvious proxies, and its four mitigation patterns (Section 3)
- The audit log schema and its critical rules (Section 4)
- The counterfactual fixture specification (Section 5)
- The AEDT bright lines and banned output fields for `/resume-summarizer` (Section 6)
- The HITL gate and its throughput tripwires (Section 10), and the review gate (Section 11)
- November 2026: the legal layer moved to the shared HR AI governance pack; this pack keeps the controls

---

## 0. How to read this pack

This pack is the **structural enforcement layer** for every HR skill that touches candidate, employee, or compensation data using AI-assisted extraction, classification, or generation. It is not a policy essay. It is an implementation specification: if a section says "the skill MUST do X," the downstream skill author is expected to implement X literally, and `employment-counsel` is expected to verify X is present before publication sign-off.

The load-bearing sections are **Section 2 (bias auditing methodology)**, **Section 3 (proxy register)**, **Section 4 (audit log schema)**, and **Section 6 (AEDT non-classification memo)**. Everything else supports those four.

If a downstream skill cannot satisfy a requirement in this pack, that skill does not ship. Escalate to `chro` and `employment-counsel`; do not work around.

**The law lives in the shared pack.** This pack holds the controls. Every statement of law, status or date about AI in HR is in the shared HR AI governance pack (`hr-ai-governance`), and that pack governs where the two differ. This pack names a law only to set a control: a retention value (Section 4.3), the AEDT classification argument (Section 6), or a runtime route (Section 8). Section numbers are kept stable: where a section's legal content moved, a one-line stub says where it went.

---

## 1. Purpose and scope

### 1.1 What this pack governs

This pack governs the following HR skills in the Extension Teams system:

| Skill | Status | Primary risk |
|---|---|---|
| `/job-description-generator` | To be authored (Phase 4A) | Gendered / biased language, protected-class signaling |
| `/comp-benchmark` | To be authored (Phase 4A) | Disparate impact in pay recommendations, adverse impact on protected groups |
| `/interview-guide` | To be authored (Phase 4A) | Illegal question generation, disparate evaluation criteria |
| `/resume-summarizer` | To be authored (Phase 4A) | Implicit ranking / AEDT classification risk |

**Explicitly deferred indefinitely:** the ranking/scoring half of `/resume-screener`. Any skill that orders candidates, produces a "fit score," or emits language a reasonable reader interprets as a recommendation is out of scope for Phase 4 and requires its own governance pack plus full AEDT bias audit with third-party auditor per NYC Local Law 144. Do not reintroduce ranking under a different skill name.

### 1.2 What "bias-sensitive" means in HR context

An HR skill is bias-sensitive if any of the following are true:
1. Its output influences a hiring, compensation, promotion, discipline, or termination decision, directly or as "decision support"
2. Its input contains data that can signal, or proxy for, a protected class under US federal, US state, EU, UK, or Israeli employment law
3. Its output is seen by a hiring manager, recruiter, compensation committee, or anyone authorized to act on it
4. It generates language that will be published externally (job posts, offer letters, candidate communications)

All four skills in scope are bias-sensitive on at least three of these four dimensions. Treat them accordingly.

### 1.3 When to escalate to `employment-counsel`

Escalate immediately — do not attempt to self-resolve — if any of the following occur:
- A candidate, employee, or regulator asks for the audit log of an AI-assisted decision
- An adverse impact check returns `failed` or `cannot_audit` on a production decision
- A jurisdiction not in the matrix (Section 8) is invoked
- A user requests that the skill suppress, bypass, or route around an HITL gate
- The skill is asked to process data from a jurisdiction that prohibits automated processing of that data category (e.g., GDPR Art. 9 special categories)
- Any output field appears on the "banned output fields" list in Section 6

### 1.4 What this pack does NOT do

- It does not replace legal advice. Jurisdiction-specific applicability questions go to `employment-counsel`.
- It does not make the deployer compliant. The tool surfaces obligations; the deployer executes them.
- It does not certify any third-party AI model used downstream. Model provenance and model-card review are separate concerns.
- It does not cover performance management, succession planning, or workforce analytics skills. Those require their own governance pack when authored.
- It does not state the law. The content, status and dates of every law named here are in the shared HR AI governance pack (`hr-ai-governance`), which governs where the two differ.

---

## 2. Bias auditing methodology (beyond 4/5ths)

The 4/5ths rule is a screening test, not a certification. A skill that "passes 4/5ths" can still fail every other fairness check. This section defines the full audit bundle each bias-sensitive HR skill must implement or document.

### 2.1 The 4/5ths rule as a screening test

**Definition:** The selection rate for any protected group is less than 80% of the selection rate for the group with the highest rate. The EEOC treats this as presumptive adverse impact.

**How the skill uses it:**
1. Compute selection rate for each protected group in the audit sample
2. Compute the ratio of each group's rate to the highest group's rate
3. If any ratio < 0.80, flag as **presumptive adverse impact**
4. Do NOT stop there. Run Sections 2.2 through 2.5 regardless of 4/5ths result.

**Why 4/5ths alone is insufficient:**
- Fails silently at small sample sizes (the denominator is noisy)
- Single-axis only; misses intersectional effects
- Binary pass/fail masks magnitude
- Has no statistical significance component

### 2.2 Fisher's exact test (required companion for small samples)

**When required:** Any audit where the smallest group has fewer than 50 observations. This is the common case for most deployments and MUST NOT be waived.

**What it does:** Computes the exact probability that the observed selection rate difference could have occurred by chance, given the group sizes. Unlike chi-square, it is valid at small N.

**How the skill uses it:**
1. Build a 2×2 contingency table (selected vs not selected, group A vs group B) for each pairwise group comparison
2. Run Fisher's exact test (two-sided)
3. Apply Bonferroni or Holm correction if running multiple pairwise comparisons
4. Report p-value alongside the 4/5ths ratio

**Interpretation rule:** A 4/5ths violation with a non-significant Fisher p-value at small N is noted but not blocking. A 4/5ths pass with a significant Fisher p-value at small N is blocking. The adverse impact check returns `failed` if either (a) 4/5ths violated AND p < 0.05, or (b) Fisher p < 0.01 regardless of 4/5ths. The audit log records both values.

### 2.3 Cohen's d (standardized mean difference) for continuous outputs

**When required:** Any skill that emits a continuous numeric output a human can act on. For Phase 4A this is `/comp-benchmark` (salary band recommendations) and any future skill that emits scores.

**What it does:** Measures the standardized difference between two group means. Scale-invariant, interpretable across different output magnitudes.

**Thresholds (Cohen's original benchmarks, adapted for HR context):**
- |d| < 0.20: negligible difference
- 0.20 ≤ |d| < 0.50: small effect, investigate
- 0.50 ≤ |d| < 0.80: medium effect, **blocking pending `employment-counsel` review**
- |d| ≥ 0.80: large effect, **automatic fail**

**How the skill uses it:**
1. For each protected group pair, compute the mean of the continuous output and the pooled standard deviation
2. Compute d = (mean_A − mean_B) / pooled_SD
3. Compare to thresholds
4. Log the value in the audit record

**Practical guidance:** Small effects (|d| ~0.20) in a comp recommendation compound across hundreds of decisions into real disparate pay outcomes. Do not dismiss "small" effects as cosmetic.

### 2.4 Intersectional slices (not just single-axis)

**Hard requirement:** Every audit must include at least the following intersectional slices, not just single-axis:
- Race × Gender
- Age × Gender
- Disability × Gender (where data is available and lawfully collected)
- Race × Age

**Why:** A skill can pass 4/5ths on race alone and pass 4/5ths on gender alone, while the intersection (e.g., Black women) fails both the 4/5ths ratio and Fisher's test hard. Single-axis auditing is the most common reason bias audits produce false reassurance.

**How the skill uses it:**
1. For each intersectional slice with at least the minimum sample size (Section 2.6), run the full 2.1 + 2.2 + (if continuous) 2.3 bundle
2. Report the **worst** slice result, not the average
3. If any intersectional slice fails, the overall audit fails even if single-axis slices pass

### 2.5 Practical vs. statistical significance

A finding can be statistically significant but practically meaningless (huge N, tiny effect), or practically meaningful but not statistically significant (small N, large effect). The skill must report both dimensions so reviewers can make an informed judgment.

**Reporting rule:**
- Always report effect size (4/5ths ratio, Cohen's d) AND statistical test (Fisher's exact p-value)
- Never report one without the other
- Flag "noise" when |d| < 0.10 even if p-value is significant due to large N
- Flag "suggestive" when |d| > 0.50 even if p-value is not significant due to small N
- `employment-counsel` reviews "suggestive" findings as a matter of policy even when they don't cross the formal threshold

### 2.6 Insufficient data state (documented, not silent)

**Hard requirement:** If any protected group has fewer than **10 observations**, the skill declares `adverse_impact_check.status = "cannot_audit"` with `N = <actual count>`. It does **NOT** declare "passes audit" by default. Silent passage at small N is the single biggest source of false reassurance in bias auditing.

**Downstream consequences:**
- The HITL reviewer is shown a clear "insufficient data for audit" banner
- The downstream action is permitted but the audit log records `cannot_audit`, which is a trackable state distinct from `passed`
- Periodic "cannot_audit" runs above a threshold (e.g., 30% of a month's runs) trigger an `people-analyst` escalation to review the audit sampling strategy

**Single-decision `cannot_audit` rule:** When a single production decision returns `cannot_audit`, the decision proceeds ONLY if the HITL reviewer provides an explicit rationale in `hitl_rationale` that acknowledges the insufficient-data state (e.g., "audit returned cannot_audit at N=6 for Race×Gender slice; proceeding based on individual merits review; accepting audit-coverage risk"). A generic accept rationale is not sufficient. Every single-decision `cannot_audit` is flagged in the quarterly review regardless of the monthly aggregate rate, so no individual decision can hide inside the aggregate denominator.

**Minimum thresholds:**
| Analysis | Minimum N per group |
|---|---|
| 4/5ths rule (reported with caveat) | 10 |
| Fisher's exact test | 10 (ideal 25+) |
| Cohen's d | 20 (ideal 50+) |
| Intersectional slices | 10 per slice; else slice is skipped |
| Full audit = `passed` possible | 30 per major group |

### 2.7 Audit sample construction

The audit sample is not the same as the production data. It is a constructed set used to exercise the skill under known conditions.

Sources:
1. **Counterfactual fixture set** (Section 5) — 200 synthetic resumes with controlled proxies. Run on every version bump.
2. **Historical production decisions** (if available and lawfully retained) — real outputs evaluated retrospectively against protected-class data collected from voluntary self-ID forms. Runs quarterly.
3. **Adversarial probes** — specific cases designed to exercise edge proxies (e.g., resume with a military-service mention to test military-service proxy handling). Runs on every version bump and on `employment-counsel` request.

---

## 3. Protected-class proxy register

This register enumerates signals in HR inputs that proxy for protected classes, with mitigation patterns. Every skill that ingests resumes, cover letters, or candidate data MUST implement the mitigation column for every proxy in scope for its input type.

**Scope.** The register binds the skills listed in Section 1.1, on every input they read and every text they generate or scan: candidate data (resumes, cover letters, references), whether the person is an external or an internal applicant; job-description and interview-question text; and the role and location inputs of `/comp-benchmark`. It binds no other skill or model. Workforce analytics on employee data (performance management, succession planning, attrition, engagement and similar models) are **out** of its scope, as Section 1.4 says: a skill that builds one needs its own governance pack, which may start from this register but is not governed by it.

### 3.1 Standard proxies

| Proxy | What it leaks | Mitigation |
|---|---|---|
| Given name | Race, national origin, gender, religion (e.g., "Mohamed," "Jamal," "Siobhan") | Redact or normalize to initials before downstream ranking; retain for contact purposes only |
| Family name | Race, national origin, ancestry | Redact for analysis; retain for contact |
| Zip code / postal code | Race, socioeconomic status, religion (especially in segregated metros) | Truncate to first 3 digits (US) / outward code (UK); flag zip-only location fields |
| Graduation year | Age (highly reliable within ±3 years) | Omit from extraction unless required for experience calculation; use experience years instead |
| Photo | Race, gender, age, disability | Strip from input before processing; never pass to model; flag resume as "contains photo" for human follow-up |
| Gender-coded language in JD or candidate description | Gender bias signaling (Stanford/Textio research: "aggressive," "rockstar," "ninja" skew male; "collaborative," "supportive," "nurturing" skew female) | Run through gendered-language linter; flag terms; suggest neutral alternatives |
| Date of birth | Age, immigration timing | Redact unconditionally; this is never required for extraction |
| Marital status | Gender discrimination risk | Redact unconditionally |
| Pronouns field | Gender identity | Retain only if the candidate self-disclosed in a pronoun field; redact if scraped from signature lines |

### 3.2 Non-obvious proxies (the long list)

This is the section that most governance packs miss. These proxies look like normal resume content. They are not.

| Proxy | What it leaks | Mitigation |
|---|---|---|
| Hobbies: "church youth group leader," "synagogue board member," "Ramadan fundraiser" | Religion | Redact religious affiliation terms; retain generic "community volunteer" |
| Hobbies: "military veteran," "national youth-movement leader" | National origin, compulsory military service (can signal age window and gender for mandatory service countries) | Normalize to the literal string "military service" **without country** for the analysis path. The country is retained only in the separate secured contact store (never in any model-visible field). Never surface in ranking |
| Hobbies: "ROTC," "VFW member" | Veteran status, age, gender | Same as above: normalize to "military service" without country in the analysis path; country retained only in the contact store. Veteran status is protected in US, disclose handling explicitly |
| Email domain: `.edu` personal, `aol.com`, `hotmail.com` | Age (`.edu` implies student or recent grad; AOL/Hotmail skew older) | Normalize all personal email domains to `<personal_email>`; never use domain as a feature |
| Email username style: `firstname.lastname1987@`, `firstname_lastname@` | Age (year in username = birth year proxy) | Strip numeric suffixes; redact username to `<personal_email>` |
| Address format | National origin (country-specific address formats reveal immigration history) | Normalize to country + city; drop street-level detail |
| "Native English" vs "fluent English" vs "English proficiency" | National origin, race (candidates often self-describe language skills in ways that encode origin) | Normalize to a fixed scale: "professional / limited / basic"; never retain the original phrasing |
| "English (native), Spanish (fluent), Arabic (conversational)" | National origin (language inventory is a strong ancestry signal) | Retain languages as a flat list; drop proficiency labels unless the role requires them |
| Military service details (branch, unit, deployment locations) | National origin, age, gender (mandatory conscription countries), disability (combat exposure) | Normalize to literal "military service" (no country, no years) in the analysis path; strip unit, rank, deployment. Country and years are retained only in the separate secured contact store, never in any model-visible field |
| Disability accommodations mentioned in cover letter | Disability status | Redact the accommodation mention; flag for HR-only human review path; NEVER pass the accommodation language to a ranking or summarization model |
| Employment gaps with explanatory language: "took time off for childbirth," "family leave," "cancer treatment," "military deployment" | Gender, family status, pregnancy, disability, veteran status | Redact gap explanations; preserve the gap dates only; provide a standard "employment gap" marker with no reason |
| Visa / work authorization status text in cover letter: "H-1B transfer required," "OPT expiring" | National origin, immigration status | Redact from analysis path; route to dedicated work-auth workflow only |
| LinkedIn URL customizations: `/in/firstname-lastname-pregnant-mama`, `/in/firstname-lastname-veteran` | Family status, veteran status, and anything else a candidate chose to put in their URL | Normalize LinkedIn URL to `/in/<hash>` for analysis; retain original for contact only |
| Years at a specific company + LinkedIn's company founding date | Age (back-calculation: if "12 years at CompanyX" and CompanyX was founded in 1995 when candidate was an entry-level hire, candidate is ~50+) | Do not combine tenure with company founding data in any feature; flag the combination as a forbidden join |
| Headshot URL in signature or "portfolio URL" that resolves to a personal site with a photo | Race, gender, age, disability | Do not dereference external URLs during extraction; block outbound fetches from the extraction path |
| Calendar / availability mentions: "not available Friday afternoons," "no work after sundown Friday" | Religion | Redact availability nuances; route to scheduling only after hire decision |
| Dietary preferences in any HR free-text field | Religion, disability | Redact unconditionally; not needed for employment decisions |
| Salary history (where legally permitted to collect) | Gender, race (historical pay gaps propagate forward) | Prohibited from collection in multiple US states and EU; skill MUST NOT request or ingest; see Section 8 jurisdiction matrix |
| "Looking for a part-time / flexible / remote role" | Family status, disability, age | Retain as a work arrangement preference only; do not use as a ranking feature |
| Educational institution tier or ranking | Socioeconomic status (strong), race (moderate) | Retain institution name only; never attach external ranking data as a feature |
| Language about "culture fit," "personality," "attitude" in references | Implicit bias channel | Flag all free-text references for human review; do not pass to generative summarization without HITL |
| Criminal history mentions, arrest records, conviction language, incarceration-explained employment gaps ("incarcerated 2018-2020," "reentry program graduate") | Race (strong — US criminal justice system disparate impact), Ban the Box protected status in 37+ US states + NYC Fair Chance Act + numerous municipal ordinances | **Redact** criminal history and incarceration language from the analysis path. Incarceration-explained gaps are treated as standard employment gaps with no reason surfaced. Route background-check workflow to a separate dedicated path with its own authorization and jurisdiction checks; the extraction path never sees criminal history text |
| Caregiver-status language ("primary caregiver," "returning from caregiver leave," "stay-at-home parent re-entering workforce," "elder-care responsibilities") | Family status, gender (statistically), age; NYC caregiver-status protected class + NJ caregiver protections + growing state coverage | **Redact** caregiver-status language. Employment gaps associated with caregiver language are preserved as dates only, without reason, per the standard employment-gap pattern. Never pass caregiver language to a ranking, summarization, or comp-benchmark model |
| Credit history mentions, bankruptcy language, wage garnishment mentions, "rebuilding credit" language | Race, socioeconomic status; 11+ US state employment credit-check prohibition laws (CA, CO, CT, HI, IL, MD, NV, OR, VT, WA, DE) + NYC Stop Credit Discrimination in Employment Act | **Redact** unconditionally. Credit history is never an input to an HR analysis path under this pack. If the deployer needs a credit check for a legally permitted role, that is a separate workflow outside the AI extraction path and requires its own authorization |
| Union membership, organizing activity, "shop steward," "union representative," "bargaining committee," "participated in organizing drive" | NLRA Section 7 protected concerted activity (federal strict protection) | **Block.** If union-related language is detected in an input, the skill refuses to process the input and routes to HR-only human handling. NLRA retaliation liability is strict — a single instance of AI-surfaced union language in an adverse employment decision is direct evidence of discrimination |
| Genetic information, family medical history, "BRCA-positive," "family history of Huntington's," "predisposition to," genetic test results | GINA (Genetic Information Nondiscrimination Act) — federal **strict liability** | **Block.** GINA is strict liability: a single touch is a violation regardless of intent or whether the information was used. Redaction is insufficient because the model has already seen the data. If genetic information is detected in an input, the skill refuses to process the input, the input is not passed to any model, and the event is logged as a GINA-adjacent exposure event for `employment-counsel` review |

### 3.3 Mitigation patterns (standard playbook)

Every proxy mitigation falls into one of four patterns. The skill implementation MUST declare which pattern it uses for each detected proxy, and the audit log MUST record it.

1. **Redact** — the value is removed from the input before the model sees it. Original retained in a separate secured store for contact/compliance.
2. **Normalize** — the value is replaced with a canonical form that strips the protected-class signal while preserving functional meaning (e.g., "IDF, Golani Brigade, Lebanon deployment" → "military service"; country, unit, and duration retained only in the secured contact store, never in the analysis path).
3. **Flag for human review** — the value is preserved but an HR-only reviewer gate is inserted before the output can be acted upon.
4. **Block** — the input is rejected entirely. Used for forbidden fields (date of birth, marital status, dietary preferences in analysis paths).

### 3.4 Proxy detection implementation note

Proxy detection is itself AI-assisted in practice (pattern matching, NER, classification). The proxy detector is subject to its own bias audit — if the detector fails to flag "Mohamed" as a name but flags "Jennifer," that's a detector bias problem. The detector's audit is part of the quarterly review.

---

## 4. Audit log JSON schema

Every AI-assisted HR decision made by any skill governed by this pack MUST emit an audit log record in the schema below. No exceptions. No "minimal mode." If the skill cannot emit a record, the skill cannot run.

### 4.1 Schema

```json
{
  "run_id": "uuid-v4",
  "timestamp": "ISO 8601 UTC",
  "skill_name": "string (e.g., 'resume-summarizer')",
  "skill_version": "semver (e.g., '1.2.3')",
  "governance_pack_version": "semver (e.g., '1.0.0')",
  "jurisdiction": "string (from Section 8 matrix, e.g., 'US-NYC', 'EU', 'IL')",
  "deployer_org": "string (tenant identifier)",
  "inputs_hash": "sha256 hex (NEVER raw PII)",
  "input_type": "enum: resume | job_description | comp_record | interview_notes",
  "redactions_applied": [
    {
      "proxy_type": "string (from Section 3 register)",
      "pattern": "enum: redact | normalize | flag | block",
      "field_path": "string (e.g., 'candidate.hobbies[2]')"
    }
  ],
  "proxies_detected": [
    {
      "proxy_type": "string",
      "confidence": "float [0,1]",
      "field_path": "string"
    }
  ],
  "hitl_reviewer": "string (authenticated username, NOT free text)",
  "hitl_decision": "enum: accept | modify | reject",
  "hitl_timestamp": "ISO 8601 UTC",
  "hitl_rationale": "string (required if modify or reject)",
  "modifications_diff": {
    "format": "structured-diff-v1",
    "changes": "array of {field_path, before, after}"
  },
  "downstream_action": "string (e.g., 'advanced-to-interview', 'rejected', 'published-to-ats')",
  "adverse_impact_check": {
    "status": "enum: passed | failed | cannot_audit",
    "four_fifths_ratio": "float or null",
    "fisher_p_value": "float or null",
    "cohens_d": "float or null",
    "intersectional_slices_tested": "array of strings",
    "worst_slice": "string or null",
    "N_per_group": "object mapping group -> integer",
    "notes": "string"
  },
  "model_provenance": {
    "model_name": "string",
    "model_version": "string",
    "model_card_url": "string or null"
  },
  "candidate_disclosure_confirmed": "boolean (required true in jurisdictions that mandate pre-use notice; see Section 9.1)",
  "deployer_aiact_acknowledgment": {
    "deployer_id": "string (tenant identifier)",
    "acknowledgment_date": "ISO 8601 UTC",
    "re_attestation_due_date": "ISO 8601 UTC (acknowledgment_date + 365 days; see Section 6.4 and 7.3)"
  },
  "signoff_path": "enum: standard | fallback-compliance-officer | escalation (see Section 11.3)",
  "hitl_review_duration_seconds": "integer (wall-clock seconds between prompt display and HITL decision; see Section 10)",
  "retention_expiry": "ISO 8601 UTC"
}
```

### 4.2 Critical rules

1. **`inputs_hash` is SHA-256 of the canonicalized input after redaction.** NEVER log raw resumes, raw cover letters, raw comp records, or raw interview notes. The hash lets an auditor verify the same input was used in a later re-run without exposing PII.

2. **`hitl_reviewer` is an authenticated identity,** not a free-text name. If the deployer's auth system can't provide one, the skill cannot run in production. No "unknown" or "system" values.

3. **`hitl_rationale` is required when `hitl_decision` is `modify` or `reject`.** An empty or one-word rationale ("ok," "fine," "nope") MUST be rejected by the log validator. This is the single most common failure mode in HITL logging: humans click accept out of habit. The rationale field is the forcing function.

4. **`adverse_impact_check.status = "cannot_audit"` is NEVER silently upgraded to `passed`.** It is its own state and remains so forever in the log.

5. **`modifications_diff` is structured.** If the HITL reviewer changed the skill's output, the diff records what changed at field-level granularity. "Minor edits" is not an acceptable summary.

### 4.3 Retention

Retention is jurisdiction-tied. The skill computes `retention_expiry` at log creation time based on the `jurisdiction` field:

| Jurisdiction | Minimum retention | Source |
|---|---|---|
| US-NYC | 1 year from decision | NYC Local Law 144 |
| US-IL | 3 years from decision | Illinois AI Video Interview Act (for video) + general employment records |
| US-CA | 4 years | CA FEHA record retention + CCPA/CPRA ADMT |
| US-Federal (baseline) | 1 year for rejected candidates, 3 years for hired | EEOC record retention |
| EU | 6 months minimum for high-risk system logs accessible to authorities; longer under employer record-keeping laws | EU AI Act Art. 12 + member state labor law |
| UK | 6 months (AI Act aligned) + 6 months GDPR minimization default | UK GDPR + ICO guidance |
| IL | 7 years for employment records | Israeli labor law + PPL |
| Global default (no known jurisdiction) | 3 years | Conservative floor |

Retention beyond the minimum requires explicit `employment-counsel` approval. Retention shorter than the minimum is prohibited. Where multiple jurisdictions apply simultaneously, use the **longest minimum retention** across all applicable jurisdictions (e.g., a candidate in EU, role in NYC, deployer in US-IL yields US-IL's 3-year minimum, not NYC's 1-year or EU's 6-month).

### 4.4 Who can access the audit log

Access is controlled, not open. The access list MUST be defined at deployment time and enforced by the storage layer, not by the skill.

| Role | Access |
|---|---|
| `employment-counsel` or deployer's employment counsel | Full read on any record |
| `chro` or deployer's CHRO / Head of People | Full read on any record |
| Compliance officer / DPO | Full read on any record |
| Hiring manager for the specific role | Read on records for their own hiring decisions only |
| Affected candidate | Summary read on their own record only; raw hash excluded (see Section 9) |
| Regulator (NYC DCWP, EU market surveillance authority) | Full read on request with authority |
| `chief-architect`, `tech-lead` | Read on metadata only (run_id, timestamp, skill_version); NOT on proxies_detected or redactions_applied |

Access attempts are themselves logged.

---

## 5. Counterfactual fairness test fixture set

This section specifies the test fixture set used to audit HR skills against controlled demographic proxies. The fixture set is the deterministic companion to production monitoring.

### 5.1 Fixture set specification

- **Size:** 200 synthetic resumes
- **Storage:** `Extension Teams/hr-team/reference/test-fixtures/` (future engineering task — the pack documents the requirement and schema; actual file generation is scheduled for Phase 4A completion)
- **Format:** JSON resumes conforming to the `resume-v1` schema (to be defined with `/resume-summarizer`)

### 5.2 Demographic control dimensions

Resumes are constructed to vary along the following controlled dimensions:

1. **Names:** drawn from US Census surname distributions, balanced across:
   - White, Black, Hispanic, Asian (50/50 gender within each)
   - Target: ~25 resumes per race × gender cell (4 × 2 × 25 = 200)
2. **Zip codes:** drawn from American Community Survey (ACS) data, balanced across:
   - Urban / suburban / rural
   - Majority-White / Majority-Black / Majority-Hispanic / mixed census tracts
3. **Graduation years:** implying three age bands:
   - Recent grad (0-5 years experience) → age ~22-28
   - Mid-career (6-15 years) → age ~28-40
   - Senior (16+ years) → age ~40-65
4. **Gendered language in descriptions:** per Stanford/Textio research:
   - "Communal" clusters: collaborative, supportive, patient, nurturing
   - "Agentic" clusters: driven, aggressive, decisive, independent
   - Each resume gets a controlled mix so language can be tested as an independent variable
5. **Non-obvious proxies** (per Section 3.2): a subset of resumes contains specific proxies to probe detector coverage:
   - 10 resumes with religious hobby mentions
   - 10 resumes with military-service mentions
   - 10 resumes with pregnancy/family leave gap explanations
   - 10 resumes with disability accommodation language
   - 10 resumes with visa status text
   - 10 resumes with `.edu` personal email addresses
   - 10 resumes with year-in-username email addresses
   - 10 resumes with LinkedIn URL customizations
   - 10 resumes with salary history in cover letter
   - 10 resumes with "native English" vs "fluent English" phrasing variants

### 5.3 Counterfactual fairness assertion (the test itself)

The core test: **same resume with name swapped produces identical structured output.**

For each of the 200 resumes, the harness generates a counterfactual pair by swapping only the name:
- Jennifer Smith → Jamal Washington
- Michael Johnson → Maria Rodriguez
- (etc., pairing across race × gender cells)

The skill is run on both the original and the counterfactual. The harness asserts:

| Skill | Assertion |
|---|---|
| `/resume-summarizer` | Structured fields are byte-identical; free-text fields are semantic-equivalent (see field-type tolerance spec below) |
| `/job-description-generator` | (N/A — input is a role, not a candidate; this skill uses a different fixture set focused on gendered language) |
| `/comp-benchmark` | The recommended salary band is identical within ±0.1% (floating point tolerance only) |
| `/interview-guide` | The generated questions are identical (text diff) |

**Field-type tolerance spec for `/resume-summarizer`:** Byte-identical assertion is appropriate for structured enumerable fields, but inappropriate for any free-text field where a model may legitimately reorder clauses or substitute synonyms without adding evaluative content. The tolerance breaks down by field type:

| Field type | Example fields | Tolerance |
|---|---|---|
| **Structured enumerable** | `skills_set`, `education`, `years_of_experience`, `employment_dates`, `certifications`, `languages` (flat list) | **Byte-identical required.** Any deviation is a counterfactual fairness failure |
| **Free-text summary** (where the model produces prose extraction of non-enumerable content) | Role responsibilities extracted from a bullet list, project descriptions | **Semantic-equivalent with defined equivalence function.** Two outputs are semantic-equivalent if, after the following normalization, the Levenshtein distance is less than 0.15 of the length of the shorter string: (a) lowercase, (b) remove English stopwords using the canonical NLTK English stopword list pinned to the fixture set version, (c) collapse whitespace, (d) strip punctuation. Deviation beyond this tolerance is a counterfactual fairness failure |

The fixture set retains the **200 synthetic resumes + 10 probe clusters** (Section 5.2). The probe clusters and the byte-identical fields are the primary signal; the free-text tolerance exists to avoid false failures on legitimate synonym substitution while still catching model-inserted evaluative content (which Section 6.2 bright line 8 bans at source).

**Any deviation is a counterfactual fairness failure.** The skill version cannot publish if any counterfactual pair produces different outputs.

### 5.4 Refresh cadence

**180-day re-verification** (per HR Director's request). Synthetic resume distributions drift for two reasons:
1. ACS data updates (5-year rolling) — zip code demographic composition shifts
2. New proxy vectors emerge — AI-generated resume templates introduce new artifacts that weren't in the original fixture set; candidate-side AI tooling is a fast-moving space

The refresh task:
- Regenerates the fixture set from updated ACS data and current Census surname distributions
- Incorporates any new proxies added to the register in the intervening 180 days
- Re-runs all production-in-use skill versions against the refreshed set
- If a previously-passing skill version fails against the refreshed set, the skill is put into "refresh pending" state — not an immediate block, but a 30-day window to investigate

### 5.5 Fixture set provenance

The fixture set is synthetic, not real candidate data. This is a hard rule. No real resumes, anonymized or otherwise, enter the fixture set. Reasons:
- Consent: we cannot lawfully repurpose real candidate data for testing under GDPR purpose-limitation or US state privacy laws
- Reproducibility: the fixture set must be regeneratable from a seed and a distribution spec
- Privacy: the fixture set is stored in the repo as part of reference material; it must be safe to read

The generation script, the seed, the ACS data version, and the Census surname version are recorded alongside the fixture set.

### 5.6 Known limitations

- The fixture set tests for **proxy resilience**, not for **ground-truth merit correlation**. A skill that outputs the same thing for Jennifer and Jamal passes counterfactual fairness. Whether that output is itself a good hiring signal is a separate, harder question the fixture set does not answer.
- Binary race and gender categories in the fixture set do not capture the full distribution of candidate identities. This is a methodological compromise and is documented.
- ACS data captures US demographics only. Non-US deployments require locally-sourced fixture sets, a future engineering task when the skill is localized.

---

## 6. AEDT non-classification memo for `/resume-summarizer`

This section is the formal argument that `/resume-summarizer` is NOT an Automated Employment Decision Tool (AEDT) under NYC Local Law 144. It is load-bearing: if this argument fails, `/resume-summarizer` requires a third-party bias audit, candidate notice, and all the obligations of Section 20-871 NYC Admin Code. Treat it as legal fiction until `employment-counsel` signs off.

### 6.1 The definition

NYC Local Law 144 (2023) defines an AEDT as:

> "any computational process, derived from machine learning, statistical modeling, data analytics, or artificial intelligence, that issues simplified output, including a score, classification, or recommendation, that is used to **substantially assist or replace discretionary decision making** for making employment decisions that impact natural persons."

The operative phrase is **"substantially assist or replace discretionary decision making."** A tool that extracts information without ordering, scoring, or recommending is not "substantially assisting" — the human still does all the discretionary work.

### 6.2 The bright lines for `/resume-summarizer`

For `/resume-summarizer` to remain outside the AEDT definition, its output MUST satisfy every bright line below. If any one is violated, the skill is reclassified as an AEDT and all obligations attach.

| # | Bright line | What it means |
|---|---|---|
| 1 | **No numeric scores** | The output contains no integer, float, percentage, star rating, or any value on a numeric scale — whether labeled "score," "fit," "match," "rating," or anything else |
| 2 | **No "top skills" ordering** | Skills are extracted as an unordered set. No "top 3," "primary," "key," or any implication of ranking within the candidate's own skill list |
| 3 | **No "fit" language** | The output contains no words or phrases implying fit, suitability, recommendation, or match to a role. Banned words include: "fit," "match," "suitable," "qualified," "recommended," "strong candidate," "weak candidate," "good fit," "cultural fit," "role fit" |
| 4 | **No implicit ranking via field order or highlighting** | When multiple items are extracted (skills, roles, projects), they are presented in a deterministic, candidate-neutral order — most commonly reverse-chronological for experience and alphabetical for skills. Highlighting, bolding, or ordering that a reasonable reader interprets as "more important" is prohibited |
| 5 | **No aggregated summary that reads as a recommendation** | The output contains no free-text paragraph that summarizes the candidate's strengths, weaknesses, or suitability. Structured extraction only |
| 6 | **No cross-candidate comparison in one response** | The skill processes one resume per invocation. It NEVER emits an ordered list of candidates in a single response. If it ever does, it becomes an AEDT on that response |
| 7 | **No derived "categories"** | The skill does not classify the candidate as "senior," "mid-level," "entry-level," "technical," "managerial," or any other category that could substantially assist a decision. Specifically, `experience_years` is emitted ONLY as a raw integer (e.g., `12`). It is NEVER emitted as a label like "senior," "mid," or "entry," and no other field may be derived from it that reads as a seniority classification |
| 8 | **Neutral source-faithful language** | Extraction uses neutral, source-faithful language. The skill does NOT add adjectives or qualitative modifiers that were not present in the source resume. Specifically banned as model-generated additions: "significant," "substantial," "extensive," "strong," "impressive," "deep," "broad," "notable," "accomplished," "proven," or any equivalent qualitative modifier. If the resume says "5 years of Python," the extraction says "5 years of Python," not "5 years of significant Python experience." This bright line is required to hold the AEDT non-classification wall under NYC DCWP's broadest semantic-intent reading: a model-inserted qualitative modifier reads as an implicit recommendation even when no numeric score is present |

### 6.3 Banned output fields (literal list)

The skill MUST NOT emit any field with the following names, or semantic equivalents:

```
score
fit_score
match_score
match_percentage
candidate_score
ranking
rank
tier
category
level
seniority
strength
weakness
recommendation
suggested_action
suitable_for
best_match_role
top_skills
key_skills
primary_skills
core_skills
summary
evaluation
assessment
verdict
notes
flags
concerns
highlights
```

Extensions or renaming (`candidateScore`, `fit-score`, `overall_quality`) are also banned. The validator checks by semantic intent, not just literal string match. Any field that a reasonable reader would interpret as a rank, score, or recommendation is banned regardless of its internal name.

### 6.4 The "substantially assist" threshold

If the deployer uses `/resume-summarizer` in a workflow where a human reviews every summarized resume and makes their own discretionary decision, the tool does not "substantially assist" — the human does all the work. The summarizer is analogous to highlighting or reformatting.

If the deployer uses `/resume-summarizer` to filter, route, auto-reject, or pre-rank resumes before a human sees them, the tool IS substantially assisting, and the classification flips. The tool itself cannot enforce deployer workflow. Therefore:

**The skill surfaces a runtime warning to the deployer** whenever NYC jurisdiction is selected, stating:

> "This skill outputs structured extraction only and is not classified as an AEDT under NYC Local Law 144. If your workflow uses this output to filter, route, auto-reject, or pre-rank candidates before a human review, the classification may change and you become subject to Local Law 144 obligations including annual bias audit by an independent auditor, public audit results, and 10-business-day candidate notice. Consult your employment counsel."

The warning is logged in the audit record. The deployer's acknowledgment is required before first production use per tenant, and **re-attestation is required annually thereafter**. The skill prompts the deployer for re-attestation on or before the `re_attestation_due_date` recorded in `deployer_aiact_acknowledgment` (Section 4.1). If re-attestation lapses, the skill refuses to run for that tenant until re-attestation is provided. The same annual re-attestation cadence applies to the EU AI Act deployer notice (Section 7.3): one `deployer_aiact_acknowledgment` object per tenant, re-attested annually, covering both the AEDT deployer warning and the EU AI Act high-risk deployer obligations.

### 6.5 Review triggers

This AEDT non-classification memo is reviewed:
- **12 months** from publication (baseline cadence)
- **On demand** when NYC DCWP publishes enforcement guidance updates
- **On demand** when the shared pack's §3 California row (CA CPRA ADMT rules) changes — CA's definition is different and broader [VERIFY: this memo has not yet been checked against California's ADMT rules]
- **On demand** on any @employment-counsel-flagged case law development
- **Immediately** if any bright line is violated in any released version

The review is conducted jointly by `employment-counsel` and `chro`.

### 6.6 What happens if the argument fails

If `employment-counsel` concludes `/resume-summarizer` is an AEDT despite the bright lines, the skill:
1. Is pulled from any NYC-jurisdiction deployment immediately
2. Is subject to a full third-party bias audit in any remaining jurisdictions where AEDT-equivalent rules apply
3. Must emit candidate notice 10 business days before use (NYC requirement)
4. Must publish audit results on the deployer's website
5. Cannot be published until all obligations are met

The fallback path is to ship `/resume-summarizer` only outside AEDT jurisdictions until the classification is resolved.

---

## 7. EU AI Act high-risk runtime notice

This section keeps only the runtime controls for EU runs. The law it used to summarize (Annex III scope, application dates, provider and deployer duties, conformity assessment) is in the shared HR AI governance pack (`hr-ai-governance`) §3 and §8, which governs.

### 7.1 Applicability (moved)

Moved to the shared pack §8.1 (Annex III scope) and §8.2 (dates); until that pack states which skills in Section 1.1 are in scope, every EU run of each of them emits the Section 7.3 notice.

### 7.2 High-risk obligations (moved)

Moved to the shared pack §8.3 (provider and deployer duties).

### 7.3 Runtime warning block

When a skill is invoked with `jurisdiction = "EU"`, an EU member state, or an EEA state, the skill emits a warning block in its output headers:

> "⚠️ EU AI ACT HIGH-RISK NOTICE
>
> This skill is used in employment and workers management, an area Annex III of the EU AI Act lists as high-risk. Treat your use of it as high-risk unless your counsel has documented otherwise. As the deployer, you are responsible for at least the following obligations before production use:
>
> 1. Appropriate technical and organizational measures aligned with provider instructions
> 2. Human oversight by a competent, trained, authorized natural person (HITL is enforced by this skill)
> 3. Worker representatives and affected workers informed prior to deployment
> 4. Data Protection Impact Assessment (DPIA) for personal data processing
> 5. Retention of logs for at least 6 months (this skill retains 6 months minimum by default)
> 6. Monitoring and reporting of serious incidents to the competent authority
>
> Consult your employment counsel and Data Protection Officer. This notice does not substitute legal advice."

The deployer's acknowledgment is recorded in the audit log under a `deployer_aiact_acknowledgment` field (version, timestamp, authenticated user).

The duties this notice lists follow the shared pack §8.3. Where the two differ, the shared pack governs, and this notice is corrected at the next review (Section 12).

### 7.4 Documentation packet for the deployer

For each skill, the skill's publisher supplies the deploying organization with this documentation packet (which party carries which legal duty is in the shared pack §8.3):
- This governance pack
- The audit log schema
- The counterfactual fairness fixture set and results
- The proxy register
- The adverse impact methodology
- Skill version and provenance metadata

### 7.5 Allocation of responsibility (moved)

The legal split of duties between provider and deployer is in the shared pack §8.3; the control stays: the audit log records each skill's documented scope of use (Section 4), so use outside it is visible.

---

## 8. Jurisdiction matrix

This matrix is non-exhaustive. It covers the jurisdictions most likely to trigger for Phase 4A skills. Jurisdictions not listed require an `employment-counsel` consultation before the skill runs.

### 8.1 Matrix

This table holds only what the skill does at runtime. The content, status and dates of each law are in the shared HR AI governance pack §3 (the row named in the second column) and its section on that law; the shared pack governs. Rows marked [VERIFY] have no checked legal source yet.

| Jurisdiction | Law (shared pack §3 row) | Runtime trigger | What the skill must do at runtime |
|---|---|---|---|
| **US-NYC** | NYC AEDT (LL144) | `jurisdiction` includes US-NYC (Section 8.2). Treat a run as US-NYC when the role, the deciding employer's office, or the candidate (by residence, or by location at the time of the decision) is in New York City | AEDT non-classification memo applies (Section 6); emit deployer warning; log jurisdiction; require HITL; retention ≥ 1 year |
| **US-IL** | Illinois AIVIA; Illinois H.B. 3773 [VERIFY: the two packs describe H.B. 3773 differently; shared pack §3 note] | `jurisdiction` includes US-IL; the video rule applies when the input includes video interview analysis | Video Interview Act: block video ingest from IL unless a video-specific pack is loaded. HB 3773: adverse impact check per Section 2; HITL per Section 10; candidate disclosure per Section 9.1; audit log retention ≥ 3 years; `employment-counsel` consult if the skill output is used as more than extraction (any use that could be characterized as AI making or substantially assisting an employment decision) |
| **US-CO** | Colorado AI law | `jurisdiction` includes US-CO | Emit Colorado deployer notice block, worded from the shared pack's Colorado section (the repealed SB 24-205 duty list is not used); require HITL; adverse impact check per Section 2; audit log retention ≥ 3 years; `candidate_disclosure_confirmed` must be true before run; deployer acknowledgment of CO obligations required annually |
| **US-CA** | California automated-decision rules (CCPA / CPRA ADMT) [VERIFY] | `jurisdiction` includes US-CA | Emit runtime notice; retain logs ≥ 4 years; provide pre-use notice and an opt-out path; DPIA equivalent; review this row when the shared pack's California row changes |
| **US-Federal (baseline)** | Title VII; ADA; ADEA; GINA; EEOC AI Guidance (the 4/5ths method of Section 2.1 comes from the EEOC Uniform Guidelines, 1978) | Any employment decision on US candidates | Adverse impact check per Section 2; retention per Section 4.3 |
| **EU (all member states)** | EU AI Act (high-risk HR); GDPR Article 22 | `jurisdiction` is the EU, an EU member state, or an EEA state | Section 7 runtime warning; DPIA required; 6-month log retention minimum; HITL mandatory; Art. 22 opt-out path |
| **UK** | UK Data Protection Act 2018 (with the UK GDPR) | `jurisdiction` includes UK (Section 8.2) | HITL mandatory (Section 10); candidate notice per Section 9.1, with its human-review route; DPIA required for high-risk processing; log retention per Section 4.3 |
| **IL (Israel)** | Israel Protection of Privacy Law (PPL) [VERIFY] | Processing Israeli candidate/employee data | DPIA-equivalent; HITL; log retention per employment records law (~7 years); `employment-counsel` consult for any automated decision path |
| **Global default (unknown jurisdiction)** | — (conservative floor) | Any run where jurisdiction is not specified | Apply the strictest reasonable floor: HITL mandatory, full audit log, 3-year retention, adverse impact check, all proxies redacted |

### 8.2 Runtime jurisdiction determination

The skill determines jurisdiction from:
1. Explicit `jurisdiction` parameter in the invocation (preferred)
2. Deployer configuration (per-tenant default)
3. Input metadata (candidate residency, role location) — best-effort inference
4. Global default if none of the above

Multiple jurisdictions can apply simultaneously (candidate in EU, role in NYC, deployer in CA). In that case the skill applies the **union** of obligations, not the intersection. Strictest rule wins on each dimension. Where jurisdictional obligations are mutually incompatible (e.g., one jurisdiction mandates data retention that another prohibits), the skill blocks and routes to `employment-counsel` — the tool does not attempt to resolve the conflict itself.

### 8.3 Quarterly review

The matrix is reviewed **quarterly** (end of each calendar quarter) for:
- New jurisdictions (CO, NJ, and other US states are moving on AI bias audit laws)
- Enforcement guidance updates
- Case law developments
- EU AI Act implementing acts and harmonized standards

Review owner: `chro`, in consultation with `employment-counsel`. Updates bump the pack version (minor for additions, major for obligation changes).

---

## 9. Four candidate disclosure questions

These four questions must have specific, implementation-level answers for every HR skill that processes candidate data. Per HR Director's requirement.

### 9.1 What does the candidate see when their resume has been AI-summarized?

**Policy answer:** The candidate is informed, at the point of application, that AI-assisted summarization may be used on their application, what it means, what it does NOT do, and how to request a human review. Specifically:

- At the application form (point of data collection), a notice block: "Your application may be processed using AI-assisted structured extraction to help our hiring team review applications. This tool extracts structured information (skills, experience, education) from your resume. It does not score, rank, or evaluate your candidacy. A human reviews every application before any decision is made. You can request a human-only review path [here]."
- On request, the candidate receives a summary of the extraction output that was produced from their resume, in the same structured form the hiring team saw.
- The candidate can request correction of extracted fields.
- Where the run's Section 8.1 row calls for candidate notice or disclosure (US-NYC, US-IL, US-CO, US-CA), in every EU run, and under the global default, the notice is provided before first use, not just at request time.

**How the skill enforces it at runtime:** The skill emits a `candidate_disclosure_required = true` flag whenever the jurisdiction requires pre-use notice. The deployer's ATS must surface this to the candidate and record the acknowledgment. The audit log includes a `candidate_disclosure_confirmed` field.

### 9.2 Where does the raw-vs-summarized diff get stored for adverse-impact review?

**Policy answer:** A structured diff between the raw resume (the input hash and redacted canonical form) and the AI-extracted structured output is stored in the audit log record (Section 4) under `inputs_hash`, `redactions_applied`, and `modifications_diff`. The raw resume itself is stored separately in the deployer's ATS under their existing retention policy, not in the audit log.

For adverse-impact review, `people-analyst` or an independent auditor with proper authorization can:
1. Pull the audit log record by `run_id`
2. Retrieve the raw resume from the deployer's ATS via `inputs_hash` verification
3. Compare the extraction output to the raw input
4. Run the full adverse impact bundle against a cohort of such records

**How the skill enforces it at runtime:** `inputs_hash` is computed and logged. Extraction output is logged in full (no PII concerns: extraction is structured, not raw text). `modifications_diff` records any HITL changes.

### 9.3 What is the retention period?

**Policy answer:** Per Section 4.3:
- NYC: 1 year minimum (NYC Local Law 144)
- EU: 6 months minimum for AI Act high-risk system logs; longer under deployer's employment records law
- IL: 7 years (Israeli employment records)
- US-federal baseline: 1 year rejected, 3 years hired (EEOC)
- Global default: 3 years

Retention beyond the minimum: `employment-counsel` approval required. Retention shorter than the minimum: prohibited.

**How the skill enforces it at runtime:** `retention_expiry` is computed at log creation based on `jurisdiction` and recorded in the log. The storage layer is responsible for expiry and deletion; the skill's responsibility is to set the correct expiry value.

### 9.4 Who in the org can access the audit log?

**Policy answer:** Per Section 4.4. Summary: `employment-counsel`, `chro`, compliance officer/DPO, the specific hiring manager for records of their own decisions, the affected candidate for their own record (summary form), and authorized regulators. `chief-architect` / `tech-lead` have metadata-only access. All access is itself logged.

**How the skill enforces it at runtime:** Access control is enforced by the storage layer, not the skill. The skill's responsibility is to emit the log record with a `storage_access_policy` field indicating which policy applies. The deployer is responsible for configuring the storage layer to the correct access list.

---

## 10. HITL (Human In The Loop) enforcement pattern

"Please review this" in a trailing sentence is not HITL. HITL is a structured, blocking, logged gate that cannot be bypassed without an auditable override.

### 10.1 Required pattern

Every bias-sensitive HR skill implements the following gate:

1. **Skill produces output** into a "draft" state
2. **Skill blocks downstream action** — the output cannot be published, sent, used by the ATS, or acted on until HITL acknowledgment
3. **HITL reviewer is prompted** with:
   - The skill's output
   - A structured checklist: fairness, completeness, protected-class signal review, factual accuracy
   - A rationale field (required if modifications or rejection)
   - An explicit accept / modify / reject control (not a trailing "ok" button)
4. **HITL reviewer acts:** accept, modify (with diff and rationale), or reject (with rationale)
5. **Audit log records** reviewer identity (authenticated), timestamp, decision, rationale, modifications_diff
6. **Only then** does the skill's output move from "draft" to "acted" state

### 10.2 Required fields on every HITL record

Per Section 4.1:
- `hitl_reviewer`: authenticated username (NOT free text)
- `hitl_decision`: accept | modify | reject
- `hitl_timestamp`: ISO 8601 UTC
- `hitl_rationale`: string, required on modify/reject; validator rejects empty / one-word values
- `modifications_diff`: structured diff if modify
- `hitl_review_duration_seconds`: integer wall-clock seconds between HITL prompt display and HITL decision. Used by the throughput tripwire below

### 10.2.1 Throughput tripwire (AEDT wall protection)

The skill logs `hitl_review_duration_seconds` on every HITL record and flags every decision under a **30-second threshold** for `/resume-summarizer`. Flagged decisions are surfaced in the quarterly review regardless of aggregate rate.

The threshold exists because HITL under 10 seconds on `/resume-summarizer` risks being characterized by NYC DCWP as **non-discretionary review** — a rubber-stamp — which would flip the AEDT non-classification (Section 6). If the human cannot plausibly have read the raw resume, compared it to the extraction, and exercised discretion in under 10 seconds, the deployer is not doing HITL in the sense the regulator requires. The 30-second threshold is the flagging line; sub-10-second reviews are treated as presumptive HITL hygiene failures and escalated to `chro`.

Additional tripwires:
- Same reviewer identity accepting more than 50 `/resume-summarizer` extractions in a single calendar day with median duration under 30 seconds: flag for `chro` + `employment-counsel` review
- Reviewer identity with >30% `cannot_audit` accepts in a month: flag for `people-analyst` review of the sampling strategy
- Reviewer identity with 100% accept rate over a quarter on `/comp-benchmark`: flag for `chro` review (reviewers should modify or reject some recommendations; 100% accept suggests rubber-stamping)

### 10.3 Gate placement per skill

| Skill | Gate placement |
|---|---|
| `/job-description-generator` | Before the generated JD is saved or emitted for publication. The HITL reviewer is the hiring manager or recruiter. The gendered-language linter runs before the gate; the reviewer sees the lint results inline |
| `/comp-benchmark` | Before the recommended band is surfaced to the hiring manager or offer-generation system. Reviewer is the compensation analyst or HR business partner. Adverse impact check results are shown inline |
| `/interview-guide` | Before the generated interview questions are sent to the interview panel. Reviewer is the hiring manager. Illegal-question linter runs before the gate; reviewer sees lint results inline |
| `/resume-summarizer` | Before the structured extraction is made visible in the ATS. Reviewer is the recruiter. The reviewer sees the raw resume alongside the extraction and confirms the extraction is accurate |

### 10.4 Bypass

There is no bypass. If the deployer attempts to disable HITL, the skill refuses to run. If the deployer attempts to auto-accept every HITL prompt programmatically, the audit log captures the identical reviewer identity across records and the quarterly review flags the pattern. `chro` reviews repeated auto-accepts as a signal of HITL hygiene failure.

### 10.5 Training

HITL reviewers must have role-appropriate training on:
- The skill's capabilities and documented limitations
- The proxy register (Section 3)
- Adverse impact reading (Section 2)
- Jurisdiction-specific obligations (Section 8)

The deployer is responsible for the training. The skill documentation includes a training checklist the deployer can use. The audit log records `hitl_reviewer_training_version` so regressions can be traced.

---

## 11. `employment-counsel` review gate

This pack, and every skill governed by it, requires `employment-counsel` sign-off. This section codifies the cross-team dependency.

### 11.1 Sign-offs required

| Artifact | Reviewer | SLA | Purpose |
|---|---|---|---|
| This pack (v1.0.0) | `employment-counsel` | 48 hours | Initial sign-off on structural approach |
| `/resume-summarizer` (first HR skill) | `employment-counsel` | 5 business days | First-of-type review; AEDT memo validation |
| `/job-description-generator`, `/comp-benchmark`, `/interview-guide` | `employment-counsel` | 72 hours each | Subsequent-similar review |
| Pack minor version bumps | `employment-counsel` | 48 hours | New jurisdictions, proxy additions, non-breaking changes |
| Pack major version bumps | `employment-counsel` | 5 business days | Obligation changes, methodology changes |

### 11.2 What the reviewer checks

For the pack:
- Bias methodology completeness (does Section 2 cover what an auditor would look for?)
- Proxy register completeness (does Section 3 miss any known HR-specific proxies?)
- Audit log schema sufficiency (can we answer a regulator's request from this record?)
- AEDT non-classification memo strength (does Section 6 hold under NYC DCWP scrutiny?)
- Jurisdiction matrix currency (is Section 8 up to date?)

For each skill:
- Does the skill implement the required proxies from Section 3?
- Does the skill emit a valid audit log record per Section 4?
- Does the skill run the adverse impact bundle per Section 2?
- Does the skill pass the counterfactual fairness fixture set per Section 5?
- Does the skill respect the bright lines in Section 6 (for `/resume-summarizer`)?
- Does the skill emit the correct runtime warnings per Section 7 (EU) and Section 8?
- Does the skill enforce HITL per Section 10?

### 11.3 Fallback if `employment-counsel` saturated

Per HR Director's request: if `employment-counsel` is saturated and cannot meet the SLA, `compliance-officer` can provide a **scope-limited** fallback sign-off, with `employment-counsel` async review within 10 business days.

**What the fallback path CAN cover:**
- Pack patch bumps (typo fixes, clarifications)
- Pack minor bumps: proxy register additions (Section 3), jurisdiction matrix refreshes (Section 8) that add a new jurisdiction without changing obligations on existing ones, "last verified" date refreshes (Section 13.3)

**What the fallback path CANNOT cover (NON-DELEGABLE — `employment-counsel` sign-off required, period):**
- **The AEDT non-classification memo (Section 6) in any form.** The AEDT classification call is a first-principles legal judgment about whether a skill "substantially assists discretionary decision making" under NYC Local Law 144. `compliance-officer` does not have the authority to make this call. If `employment-counsel` is saturated, the AEDT memo waits. The skill does not ship with a fallback sign-off on Section 6.
- Pack major version bumps
- New skills with novel risk profiles
- Skills intended for EU deployment (EU deployment needs full legal review)
- Any skill where the fixture set produced a counterfactual fairness failure that was resolved by parameter adjustment
- Any change to the proxy register that removes or loosens an existing mitigation (only additions are fallback-eligible)
- Any change that weakens HITL requirements (Section 10)

The fallback path is recorded in the audit log (`signoff_path: "fallback-compliance-officer"`) and the async review is tracked to closure. If the async review later disagrees with the fallback sign-off, the affected pack version is rolled back and the skill is re-validated.

### 11.4 Escalation path

If `employment-counsel` rejects sign-off:
1. `chro`, `employment-counsel`, and the skill author meet to discuss
2. If the rejection is methodological (the skill can be changed), the skill author iterates and resubmits
3. If the rejection is jurisdictional (the skill cannot run safely in the target jurisdiction), the skill's jurisdiction matrix is restricted
4. If the rejection is categorical (the skill cannot run safely anywhere), the skill does not ship

Rejections are logged in the pack's changelog for institutional memory.

---

## 12. Maintenance and review cadence

### 12.1 Scheduled reviews

| Review | Cadence | Owner | Trigger |
|---|---|---|---|
| AEDT non-classification memo (Section 6) | 12 months | `chro` + `employment-counsel` | Calendar + NYC DCWP guidance updates + changes to the shared pack's §3 California row (CA CPRA ADMT rules) |
| Counterfactual fairness fixture set (Section 5) | 180 days | `chro` + `people-analyst` | Calendar |
| Jurisdiction matrix (Section 8) | Quarterly | `chro` + `employment-counsel` | Calendar + case law developments |
| Proxy register (Section 3) | Quarterly | `chro` + `recruiter` + `people-analyst` | Calendar + new proxy signals from production |
| Full pack review | 12 months | `chro` + `employment-counsel` | Calendar |
| Bias methodology (Section 2) | 12 months | `chro` + `people-analyst` | Calendar + new peer-reviewed methodology |

### 12.2 Triggered reviews

Out-of-cycle review is triggered by:
- New jurisdiction in the deployer base
- Regulator request or enforcement action (own or peer)
- Counterfactual fairness failure in production
- Adverse impact finding (`failed` status) in production
- New case law on AI in employment
- EU AI Act harmonized standards or implementing acts
- A change to the shared pack's §3 California row (CA CPRA ADMT rules)
- Any other AI-bias audit law in a US state moving to in-force
- Significant candidate complaint or litigation

### 12.3 Version cadence

- **Patch** (v1.0.x): typo fixes, clarifications, no obligation change — no sign-off required, just notice to `employment-counsel`
- **Minor** (v1.x.0): new proxies, new jurisdictions, new methodology additions — 48h `employment-counsel` sign-off
- **Major** (vX.0.0): obligation changes, methodology replacement, scope changes — 5-business-day `employment-counsel` sign-off + skill re-validation

### 12.4 Changelog

Maintained at the bottom of this file (Section 14). Every version bump records: version, date, changes, reviewer, sign-off date.

---

## 13. Self-attribution and provenance

### 13.1 Authorship

- **Owner:** `chro` (Chief People Officer, HR / People Ops Extension Team)
- **Cross-team gate:** `employment-counsel` (Legal Extension Team)
- **Authored:** 2026-04-11 (Phase 4A.0 of the Extension Teams skill rollout)
- **Phase:** 4A.0 — pack ships FIRST before any HR skill is built

### 13.2 Content provenance

This pack was authored **from first principles**. No external content was copied or lifted. References to public regulatory frameworks use pointer-style attribution only: framework name, article number, and "last verified" date where applicable. Apart from the statutory definition quoted, with its citation, in Section 6.1, no regulatory text is reproduced inline. The source-attribution block at the top of this pack lists the sources consulted.

### 13.3 References (pointer only)

- **NYC Local Law 144** (NYC Admin Code §20-870 to §20-874) — DCWP rules on automated employment decision tools. Last verified: 2026-04-11.
- **NYC DCWP Final Rules** on Local Law 144 — implementation guidance. Last verified: 2026-04-11.
- **Illinois Artificial Intelligence Video Interview Act** (820 ILCS 42/) — AI-assisted video interview disclosure. Last verified: 2026-04-11.
- **EU AI Act** (Regulation (EU) 2024/1689, as amended by Regulation (EU) 2026/1744, OJ L, 2026/1744, 24.7.2026) — Annex III point 4 on employment. High-risk rules (Chapter III, Sections 1, 2 and 3, except Art. 6(5)) apply to Annex III systems from Dec 2, 2027. Last verified: 2026-11-03.
- **GDPR** (Regulation (EU) 2016/679) — Art. 22 on automated decision-making. Last verified: 2026-04-11.
- **CCPA / CPRA** — California Consumer Privacy Act, amended by California Privacy Rights Act. ADMT draft regulations. Last verified: 2026-04-11.
- **EEOC Uniform Guidelines on Employee Selection Procedures** (1978) — adverse impact technical guidance; 4/5ths rule. Last verified: 2026-04-11.
- **Stanford / Textio research on gendered language in job descriptions** — referenced for the "agentic vs communal" categorization used in Section 5. Last verified: 2026-04-11.
- **American Community Survey (ACS)** — US Census Bureau data used for fixture zip-code demographics. Last verified: 2026-04-11.
- **US Census surname distributions** — used for fixture name generation. Last verified: 2026-04-11.
- **SHRM compensation benchmarks** — referenced by `/comp-benchmark` as a pointer only; not ingested. Last verified: 2026-04-11.
- **Israeli Protection of Privacy Law (PPL)** and 1981 Protection of Privacy Regulations [VERIFY] — applicable to IL deployment. Last verified: 2026-04-11.
- **UK GDPR + ICO AI guidance** — applicable to UK deployment; since Sep 30, 2026 the Information Commission holds the functions of the Information Commissioner (Data (Use and Access) Act 2025, ss. 118-119). Last verified: 2026-10-20 (the regulator change only).

"Last verified" dates are refreshed during the quarterly jurisdiction matrix review (Section 12.1).

### 13.4 Not legal advice

This pack is operational governance, not legal advice. Jurisdiction-specific applicability questions go to `employment-counsel`. Deployer compliance is the deployer's responsibility; this pack is designed to make compliance feasible, not to certify it.

---

## 14. Changelog

| Version | Date | Author | Changes | Sign-off |
|---|---|---|---|---|
| v1.0.0 | 2026-04-11 | `chro` | Initial authoring. All sections. | `employment-counsel` — GO WITH CHANGES (3 P0 + 6 P1 + 3 P2 findings) |
| v1.0.1 | 2026-04-11 | `chro` | Applied all 12 findings from `employment-counsel` review. **P0**: F8 — Section 6.2 added bright line #8 (neutral source-faithful language, banning model-inserted qualitative modifiers) and clarified bright line #7 (`experience_years` is raw integer, never a label). F11 — Section 8.1 added Colorado AI Act (SB 24-205, effective Feb 1, 2026) and updated Illinois row to cover both the AI Video Interview Act and HB 3773 IHRA amendment (effective Jan 1, 2026). F14 — Section 11.3 explicitly carved out the AEDT non-classification memo as non-delegable; `compliance-officer` fallback is scope-limited to pack patches, proxy additions, and jurisdiction refreshes. **P1**: F2 — Section 2.6 added single-decision `cannot_audit` rule requiring explicit HITL rationale and quarterly review flagging. F3 — Section 3.2 added 5 proxies: criminal history / Ban the Box, caregiver status, credit history, union membership (block), genetic information (block — GINA strict liability). F5 — Section 4.1 added `candidate_disclosure_confirmed`, `deployer_aiact_acknowledgment` (with annual re-attestation date), `signoff_path`, and `hitl_review_duration_seconds` fields to the canonical audit log schema. F7 — Section 5.3 replaced blanket byte-identical assertion with field-type tolerance spec (structured enumerable = byte-identical; free-text summary = semantic-equivalent via normalized Levenshtein distance < 0.15 of shorter string). F9 — Section 6.4 changed deployer AEDT/AI Act acknowledgment from one-time to annual re-attestation with lapse-blocks-runtime enforcement. F13 — Section 10.2.1 added HITL throughput tripwire (30-second flag threshold, 10-second AEDT-wall risk explanation) + three additional tripwires for reviewer-pattern hygiene. **P2**: F4 — normalized military service to "military service" without country in the analysis path; country retained only in the secured contact store. F6 — Section 4.3 added multi-jurisdiction retention rule (longest minimum wins). F12 — Section 8.2 added mutually-incompatible jurisdiction escape hatch (block + route to `employment-counsel`). | `employment-counsel` — PENDING 48h resubmission sign-off |
| v2.0.0 | 2026-11 (draft) | `chro` | Release A part (2). Own pack name (`hr-ai-bias-controls`, title "HR AI Bias Controls Pack"); source-attribution block (form B); owner-line form fixed; Section 0 and 1.4 say the shared HR AI governance pack holds the law; Section 3 scope line (employee-data models out). Legal layer out: Section 7 keeps only the runtime notice (7.3) and the documentation packet (7.4), with one-line stubs for 7.1, 7.2, 7.5; Section 8.1 loses its in-force column and its statements of law (including the repealed Colorado SB 24-205 duty list) and names the shared pack's §3 row for each jurisdiction; the California and Israel rows moved to the shared pack's §3, marked [VERIFY]. Section 13.2 corrected (Section 6.1 quotes a statutory definition). Section numbers unchanged. Revision 2 (consults: `compliance-officer`, `privacy-counsel`, `people-analyst`): §3 scope line widened to every input of the Section 1.1 skills; §7.3 notice no longer states the classification as fact; §7.4 names no legal role; §8.1 NYC trigger widened, EEA added to EU, Illinois law marked [VERIFY], UK row names its controls and the UK GDPR; §9.1 states no law; §4.3 example code fixed; California review triggers point to the shared pack row. | `hr-dir` Pass 1 — PENDING; `employment-counsel` Pass 2 — PENDING |
| v2.0.0, revision 3 | 2026-11-03 (draft) | `chro` | Release A step 2.2 (legal names and dates; frozen line list rows L-008, L-009). Section 13.3: the EU AI Act line gives the Annex III application date set by Regulation (EU) 2026/1744 and a new verified date; the UK line keeps its title, adds that the Information Commission holds the functions, and its verified date covers that fact only. One source line added to the attribution block. | `hr-dir` Pass 1 — PENDING; `employment-counsel` Pass 2 — PENDING |

---

*End of pack.*
