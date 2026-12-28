# Companion — agent-output-automation (relocated reference)

> Relocated rationale/reference — the binding rule is `.claude/rules/agent-output-automation.md`;
> this file imposes nothing and relaxes nothing. Moved VERBATIM 2026-08-15
> (DR-2026-262). Do not edit here
> without the same review the rule itself requires.

---

<!-- from agent-output-automation · REFERENCE-MOVE · handler behavior description -->

## What the Handler Does

1. **Reads the MD file** and splits by `## ` headers into slides
2. **Converts to brand-adaptive slide-based HTML** with nav bar, keyboard/touch navigation
3. **Auto-detects brand** («Security Vendor»/«AI Platform»/«DTC Brand»/«Design Agency») and sets colors + favicon accordingly
4. **Wraps all content blocks** in `.commentable` divs (inline commenting is always-on)
5. **Adds Review slide** (last slide) with comment export (Markdown/JSON)
6. **Saves to** `presentations\`
7. **Opens in browser**

Full template specification: `knowledge/os-support/templates/presentations/TEMPLATE-REFERENCE.md`

---

<!-- from agent-output-automation · REFERENCE-MOVE · B22 option B, release B (J1 ask 12): Single Agent -->

### Single Agent

```
1. User: "ext-architecture review the PRD"
2. Agent creates: "examples/architecture-review.md"
3. Run handler on that file → browser opens
```


---

<!-- from agent-output-automation · REFERENCE-MOVE · B22 option B, release B (J1 ask 12): Multi-Agent (Parallel) -->

### Multi-Agent (Parallel)

```
1. User: "/pbaw evaluate the launch plan"
2. The harness spawns product-manager, director-product-marketing, product-operations (each saves their own file)
3. DO NOT run handler after each agent
4. Synthesize into one storytelling MD: "examples/launch-plan-evaluation.md"
   - Narrative structure, not agent-by-agent sections
   - Tells the story: context → key findings → tensions → recommendations
5. Run handler ONCE on the synthesis file → browser opens
```

---


---

<!-- from agent-output-automation · REFERENCE-MOVE · B22 option B, release B (J1 ask 12): File Locations -->

## File Locations

| Component | Path |
|-----------|------|
| Handler script | `agent-output-handler.py` |
| Presentations output | `presentations\` (GitHub: `your-org/presentations`) |
| This rule | `rules/agent-output-automation.md` |
