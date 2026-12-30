# 3-Minute Demo Script (Synthetic Workspace)

**Demo Login (Local Only):**
- Email: `demo@productsignal.local`
- Password: `DemoPassword123!`

1. **Open the Overview Dashboard (`/`)** — Show the live KPIs, feedback trend chart, top themes, pending approvals, and the clear **Synthetic Demo / Demo AI Mode** badges.
2. **Import Feedback (`/feedback`)** — Click **Sample CSV** to inspect the expected columns, upload a CSV via **Import CSV → Preview & validate** (note dedup & formula-injection safety), and click **Classify new**.
3. **Review Themes (`/themes`)** — Adjust the cosine similarity threshold slider and inspect representative verbatim customer quotes. Show the manual **Merge** and **Split** controls.
4. **Approve an Insight (`/insights`)** — Contrast **Observed Facts** vs. **AI Suggested Next Step**, check linked evidence IDs, and click **Approve**.
5. **Calculate RICE (`/prioritization`)** — Click **Score** on a feature proposal, tweak Reach/Impact/Confidence/Effort to show live recalculation and zero-effort protection, and view saved history.
6. **Generate & Edit a PRD (`/prds`)** — Open a 14-section PRD (or generate a new one from an approved insight), edit **Goals**, click **Save version** (creating `v2`), inspect **Versions**, click **Export MD**, and approve.
7. **Update the Roadmap (`/roadmap`)** — Drag a card (or click **Prev / Next**) between **Now / Next / Later**; refresh the page to confirm DB persistence.
8. **Inspect Analytics & AI Ops (`/analytics`, `/ai-ops`)** — Filter analytics by date range, then open **AI Operations** to show real latency/p95, human correction rate, evaluation report metrics, and explicit **Unavailable** labels for unmeasured token/cost metrics in demo mode.
