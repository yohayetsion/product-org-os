# Charter starter: Strategic bets

*Start, keep, change course, park or stop a bet, against the stop line written when it started.*

> This is not legal advice. Check your local rules before you switch it on.

> **Read this first**
> - **A starter, not a Charter.** It is off until you adopt it, and nothing changes for anyone who does not. When you sign it, it becomes your own Charter in your own `context/charters/<charter_id>/` folder. A later version of this starter never rewrites an adopted Charter; only a Charter-amendment record changes it.
> - **What it covers.** Every call you own on whether a bet starts, keeps going, changes course, is parked or stops, at the checkpoints the bet sets. A bet can be a product, a venture, an offer or an acquisition.
> - **What it does not cover.** Running a bet day to day, prices and deal terms, anything about named people, legal and compliance calls, and calls that are not yours to make.
> - **When a call is stuck.** By default, once a call waits past your day limit, an agent that did not draft it reviews it. The review decides nothing; only your signature closes a call.
> - **What you fill in.** Every value marked `[ADOPTER FILLS: ...]`. Everything else is prefilled.

> Implements the Decision Provenance Standard (v1.3). Level 1 appears below only as a target, because the Standard asks every complete Charter to declare one. No Level is claimed.

The fields follow the order of the Standard's §3.2. Two rows follow them: the use-case limit (§3.1) and the lifecycle state.

| Field | Value |
|---|---|
| `charter_id` | [ADOPTER FILLS: a short id, unique in your workspace] |
| `charter_name` | Strategic bets |
| `decision_class` | Portfolio stop-continue calls: whether to start, keep, change course, park or stop a bet (a product, venture, offer or acquisition) against the stop line written when it started, at the checkpoints it sets |
| `accountable_owner` | full_name: [ADOPTER FILLS: one named person; a role, team or agent is refused]<br>role: [ADOPTER FILLS]<br>employer: [ADOPTER FILLS]<br>held by: [ADOPTER FILLS: the AI workforce this Charter is adopted for] |
| `inside_decisions` | Every record carries one company tag, from: [ADOPTER FILLS: the companies whose calls you own here]<br>• Start, keep, change course, park or stop a bet<br>• An acquisition target: pursue, keep going or walk away<br>• Any bet's start call, which carries its stop line, checkpoints and success checks (written with the `/strategic-bet` skill) |
| `outside_decisions` | • Running a bet day to day<br>• Prices and deal terms<br>• Anything about named people<br>• Legal and compliance calls: a qualified person decides<br>• A client's calls that are not yours to make (you may draft the client a proposal)<br>• A venture you co-own, unless your partner agrees<br>• Whether a release, offer, published item or deliverable goes out (Launch readiness) |
| `mode_declaration` | mode-2 (agents draft, you sign). One question at adoption: "Will you, not your agents, write the calls under this Charter?" If yes, mode-1, and a reviewer pool applies, sized as the Standard's text says. |
| `cadence` | frequency: on-trigger<br>fires: when a bet is proposed (its start call), and at each checkpoint: at least 2, 6 and 12 months after the call (the Standard's success-check points), plus any the bet writes in<br>the `/strategic-bet` skill writes checkpoints at 1, 3 and 6 months: keep them as extra checkpoints; they do not replace 2, 6 and 12 months<br>below executive altitude: [ADOPTER FILLS: the longest gap between checkpoints the Standard expects at your altitude, if any]<br>review and affirmation: you review and sign each draft; a draft left unsigned goes to the escalation rule |
| `record_location` | `context/charters/<charter_id>/` (this Charter, its records index and its disclosure block); the records themselves in `context/decisions/<year>/` |
| `re_decision_triggers` | Outcome evidence: a checkpoint measurement crosses the bet's stop line, or a success check at 2, 6 or 12 months misses its target. The call reopens then, not at the next checkpoint.<br>Market evidence: a competitor ships a substitute in the bet's target segment, a new entrant or a platform change redefines the category, or a channel, supplier or buyer the bet depends on goes away.<br>[ADOPTER FILLS: your trigger numbers, and any other trigger]<br>A reopening without a written trigger records your reason in the re-decision record. |
| `escalation_rule` | Trigger: a call is still unsigned [ADOPTER FILLS: day limit] days after its draft was complete; for a checkpoint that passed with no draft, that many days after the checkpoint date.<br>Default route: a fresh-context agent that neither drafted the call nor gave input to it reviews it against its stop line and inputs, gives its own pick and names anything missing. The review is an escalation record. It decides nothing: the call still closes only on your signature. Each call gets the review once.<br>Why this route: where a Charter has no higher forum, the Standard's §3.2 lets the rule pair the trigger with what happens: the outcome "is made public or is reviewed by someone other than the person who decided". The text does not say whether that someone must be human. The Standard's steward reads it to include an AI reviewer; another reader may not.<br>Offered instead: a higher forum where one exists (your own manager or board), or publishing the outcome.<br>Chosen route: [ADOPTER FILLS: agent review, higher forum (name it), or publish the outcome]<br>How the day limit is watched, and where the review reaches you: [ADOPTER FILLS] |
| `schedule_of_records` | • Decision records<br>• Re-decision records<br>• Escalation records<br>• Charter-amendment records<br>• Disclosure-review records (required under mode-2: one every [ADOPTER FILLS: fixed interval] from `created_at`, and one whenever the AI vendor named in the disclosure block changes)<br>Retention, for every record type: [ADOPTER FILLS: one fixed duration] from the record's `closed_at`. "Indefinite" is refused. A record is corrected only by a superseding record. None is removed unless a Charter-amendment record decides it, and the removal is itself recorded. |
| `conformance_level_declared` | 1 (a target, as §3.2 asks; see the line above the table) |
| `disclosure_metadata_pointer` | The disclosure block in `context/charters/<charter_id>/`, which every record repeats with its own drafting time and the AI system that actually drafted it |
| `created_at` | empty until your signature |
| `closed_at` | null |
| `use_case_scope_limit_declaration` | audit-readiness<br>internal-optimization<br>Records under this Charter are used for audit readiness and internal improvement only. |
| `charter_state` | none: a starter has no lifecycle state (see "State") |

Also filled at adoption: jurisdiction [ADOPTER FILLS: adoption does not finish without it]; `named_employment_counsel_of_record` (see "Altitude, consent and counsel").

## State

- A starter has no lifecycle state. The first state, `open`, needs `created_at`, and `created_at` is your signature.
- On your signature `created_at` takes that moment. If every field is filled, the Charter passes through each state in order (`open`, `mode-declared`, `fields-required`) and rests at `fields-completed`. The Standard forbids skipping a state, not passing several in one act.
- Until then no call can be made under it. Decisions recorded before your signature stay unchartered.

## What it binds

- One thing only: the way you decide these calls (the Standard's §3.5).
- It binds no client, partner or other party, and it creates no obligation for any person.

## What this extends

- **The method runs a one-person organization on principles, not Charters.** Below roughly two humans holding distinct portfolios, the Vision to Value method installs as principles-led decision discipline, and organizations of AI workers are left to companion treatments. This Charter extends the method below that floor.
- **Nobody can refuse you.** The fresh review in the escalation rule is a second look, not a veto.
- **Reopening.** A call reopens when a written trigger fires. You can still reopen one without a trigger; your reason is then written into the re-decision record, so a reopening without evidence shows as one.

## Inputs each call needs first

- The bet as written at its start: the stop line, the checkpoints and the success checks.
- The evidence at this checkpoint, against each line.
- What has changed in the market since the last call on this bet.
- The earlier calls on this bet, and the call this one replaces, if any.
- Each agent that gives an input is named in the record, with what it gave and when.

## Altitude, consent and counsel

> This is not legal advice. Check your local rules before you switch it on.

- **Altitude.** A record about your own organization's calls, made at its top, is at executive altitude. A record made below that (function-leader, team-leader or individual altitude) is below executive altitude.
- **Consent.** Every record below executive altitude carries `consent_posture`, set to `deployer-declared-scope-limit` and pointing at this Charter's use-case limit. At `individual-professional` altitude the Standard also requires that person's own consent record and its withdrawal state (`consent_record_pointer`, `withdrawal_state`); this starter does not supply them.
- **Employment counsel.** The Standard recommends a `named_employment_counsel_of_record` for records below executive altitude. It is not required at any lifecycle state or Level. Name one here if you have one: [ADOPTER FILLS: name, or leave blank].
- **Works councils.** The Standard says: "Where the Charter authorizes records at function-leader altitude or below in EU/UK jurisdictions with works-council co-determination or consultation regimes, the deployer SHALL complete works-council pre-consultation per Appendix G §G.11.3 before the Charter advances past `fields-completed` to operational dispatch." This starter does not decide whether a regime applies to you.

## How a call under this Charter is closed

1. **Which Charter.** The drafting agent names this Charter, Launch readiness, or "none", with one line of reason. You confirm when you sign.
2. **The record.** Its title, then a company line (`**Company:** <tag>`; a tag of this product, not a field of the Standard). Then one table with the Standard's field names, in §6.2 order: `decision_id`, `charter_id`, `accountable_owner`, `decision_class`, `dispatch_mode`, `dispatched_at`, `record_type`, `record_state`, `altitude`, `consent_posture` (below executive altitude), `decision_statement`, `context_at_decision`, `options_considered`, `required_inputs_used`, `assumptions_depended_on`, `success_criteria` (at 2, 6 and 12 months), `disclosure_metadata_pointer`, `review_log`, `drafting_authority`, `closed_at`, `accountable_owner_signoff`, `re_decision_trigger`, `record_location`, `related_decisions`, `supersedes` (when it corrects a record), `affirmation_record`, `seal_algorithm`, `seal_hash`. Then a copy of the disclosure block.
3. **Agents draft (mode-2).** `drafting_authority` names the drafting seat and the AI system. Contributing agents appear under `required_inputs_used` as inputs, never as authors.
4. **Review log.** `review_log` records what actually happened: your own review before signing, and any fresh agent review. Never an invented one.
5. **Your words.** `accountable_owner_signoff` and `affirmation_record` carry your words verbatim, the time and the session in which you gave them. Only your affirmative act closes a call; silence or time passing never does.
6. **Seal.** Right after the closing fields are written, the record is sealed: `seal_algorithm` SHA-256 and `seal_hash`, by the recipe the Standard's steward publishes. Where no seal tool ships with this product, follow that recipe by hand. The seal is computed after your affirmation, and no seal value is ever written before it is computed.
7. **Jurisdiction.** The jurisdiction you filled in at adoption.
8. **Corrections.** A closed record is never edited. A correction is a new record that names the old one in `supersedes`.

## When this Charter itself changes

Each change is a Charter-amendment record you sign.

- Calls still sit past the day limit unseen, no checkpoint produces a written call, or your steps per call rise: amend or withdraw this Charter.
- A reader other than the Standard's steward does not accept the agent review as the no-higher-forum route: change the escalation rule to a higher forum or to publishing the outcome.
- The Standard's text changes the escalation route or a field this Charter relies on: amend to match.
- [ADOPTER FILLS: any other reason]

## Adopting this starter

Run `/decision-charter` and name this starter. The agent follows these steps.

> This is not legal advice. Check your local rules before you switch it on.

1. **Your path.**
   - **Operator** (a founder, a fractional leader, a small holding company): adopt it once for your AI workforce, covering every call you own wherever you sit: your own companies, and each client where you hold the decision seat for this class. Each record is tagged by company. Calls you only advise on stay outside. Keep a client's calls here only where your agreement with that client allows it.
   - **Executive inside a company**, whose authority covers this class: adopt it the same way, for the calls you own there. Your own higher forum (your manager or board) is offered first as the stuck-call route; the agent review and publishing stay available.
   - **Function leader or below:** the agent drafts a proposal, carrying the use-case limit and the `consent_posture` fields. It does nothing until the person who holds the authority adopts it.
   - **Where a works-council regime may apply** (EU or UK), at function-leader level or below: the agent drafts only, and quotes the Standard's works-council sentence (see "Altitude, consent and counsel").
2. **One starter at a time.** Adopt the second starter only after the first has run cleanly. Each is adopted once per AI workforce.
3. **Which first.** Operators and founders with several bets: this starter. In-house product leaders: Launch readiness, Part A. Service businesses: Launch readiness, Part B.
4. **Fill every `[ADOPTER FILLS: ...]` value.** Adoption does not finish while one is blank, the jurisdiction included.
5. **Start with new calls.** Your first call under this Charter is the next new call of its class after you sign. Do not re-take old open drafts or past decisions as the first run: they carry stale context, and they stay unchartered.
6. **Save and sign.** The agent saves the Charter in `context/charters/<charter_id>/` with a records index and the disclosure block, and asks for your signature below.

## Your signature

**Your answer:** ☐ Sign · ☐ Sign with changes · ☐ Decline

- **Signed by:** [ADOPTER FILLS]
- **Your words, verbatim:** [ADOPTER FILLS]
- **Time:** [ADOPTER FILLS]
- **Session:** [ADOPTER FILLS]
