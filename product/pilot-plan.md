# Real User Pilot Plan (5–10 Startup Participants)

> **Status:** Ready to execute — no external users have been contacted and no pilot results exist yet.

## Target Cohort
5–10 participants across:
- Startup Product Managers (seed to Series A)
- Technical / Non-technical Founders
- Customer Success Leads handling recurring escalations

## Consent & Data Handling
1. Obtain written opt-in before uploading any real customer feedback.
2. Instruct participants to strip direct PII (full names, emails, phone numbers, account keys) before importing CSVs.
3. Leave `allow_external_ai=false` (demo/local mode) unless the participant explicitly authorizes sending anonymized excerpts to an external provider.
4. Provide immediate workspace deletion via **Settings → Delete workspace data** after the pilot ends.

## Onboarding Checklist (Facilitator)
- [ ] Share local/staging URL + test workspace credentials (never reuse real passwords).
- [ ] Confirm participant understands which outputs are AI-generated / demo estimates.
- [ ] Share sample CSV or help format their anonymized CSV (`feedback_text` required).
- [ ] Start task observation with consent (notes only unless recording approved).

## 5 Core Pilot Tasks
1. **Import a feedback CSV** (preview validation, resolve any error, commit records).
2. **Identify the top customer problem** (run classification + clustering, inspect evidence links).
3. **Approve a feature recommendation** (review an insight's facts vs. AI suggestion, edit if needed, approve).
4. **Generate a PRD** (generate 14-section draft, edit at least one section, save version, export Markdown).
5. **Add a feature to the roadmap** (score RICE, place item into Now/Next/Later, explain rationale).

## Task Completion & Usability Form Template

| Task | Completed? (Y/N/Partial) | Time (min) | Friction / Confusion Observed | Quote (verbatim) |
|---|---|---:|---|---|
| 1. Import feedback CSV | | | | |
| 2. Identify top problem | | | | |
| 3. Approve insight | | | | |
| 4. Generate & edit PRD | | | | |
| 5. Add to roadmap | | | | |

**Post-Session Rating Prompts (1–5):**
- Ease of completing core workflow: `___ / 5`
- Trust in linked evidence & AI labels: `___ / 5`
- Likelihood to use weekly vs. current spreadsheet/tool: `___ / 5`
- Most valuable feature: `____________`
- Biggest blocker or missing integration: `____________`

## Findings Summary Template (Fill After Real Pilot)
- **Participants completed:** `n = _ / _` *(Pending)*
- **Task completion rate by step:** *(Pending)*
- **Median time to first insight:** *(Pending)*
- **Observed human correction rate:** *(Pending)*
- **Top 3 usability fixes to ship before v2:** *(Pending)*
