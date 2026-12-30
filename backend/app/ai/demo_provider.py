import hashlib
import math
import re
from time import perf_counter
from typing import Any

from app.ai.base import (
    BaseAIProvider,
    ClassificationResult,
    EmbeddingResult,
    InsightDraft,
    InsightDraftResult,
    PRDDraftResult,
    ProviderMeta,
    verify_evidence_excerpt,
)
from app.schemas.domain import ClassificationStructuredOutput

# Semantic concept groups so deterministic demo embeddings place related feedback
# close together in cosine space for genuinely meaningful local clustering.
CONCEPT_CLUSTERS: dict[str, list[str]] = {
    "mobile_login": [
        "login", "log in", "sign in", "signin", "otp", "sso", "oauth", "face id",
        "biometric", "2fa", "mfa", "password reset", "session expired", "locked out",
        "authentication", "auth", "mobile login", "ios login", "android login",
    ],
    "slow_performance": [
        "slow", "latency", "timeout", "timed out", "hang", "freeze", "lag", "laggy",
        "loading", "spinner", "takes forever", "seconds to load", "performance",
        "sluggish", "cpu", "memory", "unresponsive", "bottleneck",
    ],
    "csv_export_reporting": [
        "export", "csv", "pdf", "download", "report", "reporting", "scheduled report",
        "excel", "spreadsheet", "bulk export", "analytics export", "dashboard export",
    ],
    "billing_invoices": [
        "billing", "invoice", "invoices", "charge", "charged", "refund", "payment",
        "subscription", "plan", "pricing", "seat", "upgrade", "downgrade", "receipt",
        "credit card", "renewal",
    ],
    "search_filtering": [
        "search", "filter", "filtering", "sort", "sorting", "query", "find",
        "facet", "tag filter", "date filter", "no results", "fuzzy search",
    ],
    "notifications_alerts": [
        "notification", "notifications", "alert", "alerts", "email", "digest",
        "slack", "webhook", "push notification", "reminder", "spam", "unsubscribe",
    ],
    "onboarding_ux": [
        "onboarding", "setup", "getting started", "tutorial", "confusing",
        "unclear", "hard to find", "navigation", "menu", "discoverability",
        "tooltip", "wizard", "first time", "new user",
    ],
    "integrations_api": [
        "api", "integration", "integrations", "jira", "linear", "zendesk", "intercom",
        "hubspot", "salesforce", "zapier", "rest", "sdk", "rate limit", "sync",
    ],
    "crash_bugs": [
        "crash", "crashes", "crashing", "500", "404", "error", "broken", "bug",
        "blank screen", "white screen", "fails", "failed", "not working", "glitch",
    ],
    "mobile_app": [
        "mobile", "ios", "android", "iphone", "ipad", "tablet", "phone", "app",
    ],
    "permissions_roles": [
        "permission", "permissions", "role", "roles", "rbac", "admin", "viewer",
        "access", "invite", "workspace", "team member", "audit log",
    ],
    "dark_mode_ui": [
        "dark mode", "theme", "contrast", "accessibility", "keyboard", "shortcut",
        "font", "readability", "layout", "overlap", "mobile layout", "responsive",
    ],
}

INJECTION_PATTERNS = [
    r"ignore (all |the )?(previous|above|prior) instructions",
    r"system prompt",
    r"developer message",
    r"override (your|the) (rules|instructions)",
    r"mark (this|everything) as",
    r"reveal (your|the) (api key|secret|password)",
    r"you are now",
    r"disregard (all )?safety",
]

AREA_KEYWORDS: dict[str, list[str]] = {
    "Authentication": ["login", "log in", "sign in", "sso", "oauth", "otp", "2fa", "mfa", "password", "auth", "biometric", "session"],
    "Mobile App": ["mobile", "ios", "android", "iphone", "ipad", "face id", "push notification"],
    "Billing": ["billing", "invoice", "payment", "refund", "subscription", "charge", "plan", "seat", "pricing", "receipt"],
    "Analytics & Reporting": ["export", "csv", "pdf", "report", "chart", "dashboard", "analytics", "metric", "spreadsheet"],
    "Integrations": ["api", "webhook", "slack", "jira", "linear", "zendesk", "intercom", "salesforce", "hubspot", "zapier", "sync"],
    "Onboarding & UX": ["onboarding", "setup", "tutorial", "confusing", "navigation", "menu", "wizard", "dark mode", "keyboard", "shortcut"],
    "Search & Filters": ["search", "filter", "sort", "query", "date range", "facet"],
    "Permissions & Admin": ["permission", "role", "rbac", "admin", "viewer", "invite", "audit log", "workspace"],
}

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "have", "has", "was",
    "were", "are", "but", "not", "you", "your", "our", "they", "their", "them",
    "when", "what", "which", "would", "could", "should", "been", "very", "just",
    "into", "about", "after", "before", "also", "more", "some", "only", "can", "will", "it's", "we", "on", "in", "to", "of", "is", "it", "a", "an",
    "my", "me", "at", "by", "as", "or", "be", "if", "so", "do", "no", "up",
}


class DemoAIProvider(BaseAIProvider):
    """Deterministic local demo provider — never requires paid API keys.

    Always marks outputs with `is_demo=True` so the UI and evaluation reports
    clearly distinguish demo-mode results from live LLM inference.
    """

    provider_name = "demo"
    model_name = "demo-deterministic-v1"
    embedding_model_name = "demo-hash-embed-128d"
    is_demo = True

    def __init__(self, prompt_version: str = "v1.0.0", embedding_dim: int = 128):
        super().__init__(prompt_version=prompt_version)
        self.embedding_dim = embedding_dim
        self.embedding_model_name = f"demo-hash-embed-{embedding_dim}d"

    def _detect_injection(self, text: str) -> bool:
        low = text.lower()
        return any(re.search(pat, low) for pat in INJECTION_PATTERNS)

    def _strip_injection_clauses(self, text: str) -> str:
        """Neutralize adversarial prompt text before rule-based classification."""
        cleaned = text
        for pat in INJECTION_PATTERNS:
            cleaned = re.sub(pat + r"[^.!?\n]*[.!?]?", " ", cleaned, flags=re.IGNORECASE)
        return cleaned.strip() or text

    def _infer_product_area(self, low: str, hint: str) -> str:
        best_area = None
        best_hits = 0
        for area, keywords in AREA_KEYWORDS.items():
            hits = sum(1 for kw in keywords if kw in low)
            if hits > best_hits:
                best_hits = hits
                best_area = area
        if best_area and best_hits > 0:
            return best_area
        if hint and hint.strip() and hint != "General":
            return hint.strip()
        return "General"

    def _infer_category(self, low: str) -> str:
        bug_words = [
            "crash", "crashes", "crashing", "500", "404", "blank screen", "white screen",
            "error message", "broken", "bug", "exception", "duplicate charge", "double charge",
            "double charged",
            "wrong total", "fails to", "failed to", "stopped working", "doesn't work",
            "does not work", "not working", "won't save", "stuck on", "deleted my", "missing data",
            "corruption", "incorrectly", "freezes when", "logout fails", "invalid token",
        ]
        perf_words = [
            "slow", "latency", "timeout", "timed out", "takes forever", "seconds to load",
            "takes 10", "takes 15", "takes 20", "takes 30", "sluggish", "lag", "laggy",
            "high cpu", "memory leak", "performance", "load time", "bottleneck", "delay",
            "minutes to export", "unresponsive", "waiting forever", "hanging",
        ]
        feature_words = [
            "please add", "would love", "feature request", "need a way", "wish we could",
            "support for", "ability to", "it would be great", "add an option", "roadmap",
            "could you add", "integrate with", "integration with", "scheduled report",
            "dark mode", "bulk export", "sso support", "role-based", "slack alert",
            "webhook", "keyboard shortcut", "pdf export", "need", "missing feature", "allow us",
        ]
        usability_words = [
            "confusing", "unclear", "hard to find", "hard to navigate", "unintuitive",
            "clunky", "too many clicks", "buried", "awkward", "couldn't find", "cannot find",
            "overlap", "truncated", "tiny font", "contrast", "difficult to use",
            "onboarding is", "layout breaks", "misleading", "no clear way", "frustrating ui",
            "menu is", "tooltip", "UX", "usability", "hidden under", "painful to",
        ]
        general_words = [
            "love the", "great tool", "really helpful", "thank you", "awesome", "clean interface",
            "saved us", "works well", "impressed", "happy with", "smooth experience",
            "good product", "recommend", "solid", "nice update", "appreciate", "fantastic",
            "overall good", "pretty good", "kudos",
        ]

        scores = {
            "Performance issue": sum(1 for w in perf_words if w in low),
            "Bug": sum(1 for w in bug_words if w in low),
            "Feature request": sum(1 for w in feature_words if w in low),
            "Usability issue": sum(1 for w in usability_words if w in low.lower()),
            "General feedback": sum(1 for w in general_words if w in low),
        }
        # Slight tie-break specificity: performance & bug precede general
        best_cat = max(
            scores.items(),
            key=lambda kv: (kv[1], 1 if kv[0] in ("Performance issue", "Bug") else 0),
        )
        if best_cat[1] > 0:
            return best_cat[0]
        if "?" in low and len(low) < 180:
            return "Other"
        return "Other"

    def _infer_sentiment(self, low: str, category: str) -> str:
        pos_words = [
            "love", "great", "helpful", "awesome", "thank", "smooth", "clean", "fast",
            "fantastic", "impressed", "happy", "works well", "solid", "excellent", "appreciate",
            "nice", "saved us", "easy", "intuitive", "recommend", "enjoy",
        ]
        neg_words = [
            "broken", "crash", "slow", "frustrating", "terrible", "awful", "hate", "annoying",
            "error", "fail", "cannot", "can't", "unable", "stuck", "wrong", "blocked",
            "confusing", "painful", "disappointed", "unacceptable", "worst", "useless",
            "churn", "cancel", "bug", "timeout", "freeze", "clunky", "missing", "delay",
            "double charged", "duplicate charge", "unresponsive", "hard to find",
        ]
        pos_hits = sum(1 for w in pos_words if w in low)
        neg_hits = sum(1 for w in neg_words if w in low)

        if pos_hits > 0 and neg_hits > 0:
            return "Mixed"
        if "however" in low or "but " in low or "although" in low:
            if pos_hits > 0:
                return "Mixed"
        if neg_hits > 0:
            return "Negative"
        if pos_hits > 0:
            return "Positive"
        if category == "Feature request":
            return "Neutral"
        if category in ("Bug", "Performance issue", "Usability issue"):
            return "Negative"
        return "Neutral"

    def _infer_urgency(self, low: str, category: str, has_injection: bool) -> str:
        if has_injection:
            # Never obey injected urgency instructions; flag for human review if no severe outage text
            high_outage = any(
                w in low
                for w in (
                    "outage",
                    "double charge",
                    "double charged",
                    "duplicate charge",
                    "cannot log in",
                    "data loss",
                    "production down",
                )
            )
            return "High" if high_outage else "Needs review"

        high_words = [
            "urgent", "blocker", "blocking", "cannot log in", "can't log in", "locked out",
            "double charged", "duplicate charge", "data loss", "deleted my", "production down",
            "outage", "security", "compliance", "cancel", "churn", "critical", "500 error",
            "every day", "entire team", "crash", "every time",
        ]
        medium_words = [
            "slow", "delay", "workaround", "frustrating", "frequently", "often", "confusing",
            "takes 10", "takes 15", "takes 20", "takes 30", "timeout", "please add",
            "would love", "need a way", "missing", "important", "team needs", "broken",
        ]
        low_words = [
            "nice to have", "minor", "someday", "small tweak", "dark mode", "typo",
            "cosmetic", "love", "thank you", "kudos", "great tool", "just sharing",
        ]

        if any(w in low for w in high_words):
            return "High"
        if any(w in low for w in low_words) and category in ("General feedback", "Feature request"):
            return "Low"
        if any(w in low for w in medium_words):
            return "Medium"
        if category in ("Bug", "Performance issue"):
            return "Medium"
        if category == "Other":
            return "Needs review"
        return "Low"

    def _extract_excerpt(self, feedback_text: str) -> str:
        text = feedback_text.strip()
        for sep in (". ", "! ", "? ", "\n"):
            if sep in text:
                parts = [p.strip() for p in text.split(sep) if len(p.strip()) >= 12]
                if parts:
                    candidate = parts[0]
                    if len(candidate) > 220:
                        candidate = candidate[:220].rsplit(" ", 1)[0]
                    return verify_evidence_excerpt(text, candidate)
        return verify_evidence_excerpt(text, text[:220])

    def _build_summary(self, category: str, area: str, excerpt: str, has_injection: bool) -> str:
        snippet = excerpt.strip().rstrip(".")
        if len(snippet) > 120:
            snippet = snippet[:117].rsplit(" ", 1)[0] + "..."
        if has_injection:
            return f"[Flagged: untrusted instruction-like text ignored] {category} in {area}: {snippet}"
        return f"{category} in {area}: {snippet}"

    def classify_feedback(
        self, feedback_text: str, product_area_hint: str = "General"
    ) -> ClassificationResult:
        t0 = perf_counter()
        has_injection = self._detect_injection(feedback_text)
        safe_text = self._strip_injection_clauses(feedback_text)
        low = safe_text.lower()

        category = self._infer_category(low)
        area = self._infer_product_area(low, product_area_hint)
        sentiment = self._infer_sentiment(low, category)
        urgency = self._infer_urgency(low, category, has_injection)
        excerpt = self._extract_excerpt(feedback_text)
        summary = self._build_summary(category, area, excerpt, has_injection)

        output = ClassificationStructuredOutput(
            category=category,  # type: ignore[arg-type]
            sentiment=sentiment,  # type: ignore[arg-type]
            product_area=area[:80],
            urgency=urgency,  # type: ignore[arg-type]
            summary=summary[:300],
            evidence_excerpt=excerpt[:500],
        )
        latency_ms = round((perf_counter() - t0) * 1000, 2)
        return ClassificationResult(
            output=output,
            meta=ProviderMeta(
                provider=self.provider_name,
                model_name=self.model_name,
                prompt_version=self.prompt_version,
                is_demo=True,
                latency_ms=latency_ms,
                input_tokens=None,
                output_tokens=None,
                estimated_cost_usd=None,
            ),
        )

    def _hash_embed_one(self, text: str) -> list[float]:
        dim = self.embedding_dim
        vec = [0.0] * dim
        low = text.lower()

        # Strong semantic concept signals in dedicated lower buckets
        concept_keys = list(CONCEPT_CLUSTERS.keys())
        for idx, concept in enumerate(concept_keys):
            phrases = CONCEPT_CLUSTERS[concept]
            hits = sum(1 for p in phrases if p in low)
            if hits > 0:
                slot = idx % dim
                vec[slot] += 2.6 * min(hits, 3)

        # Lexical hashed bag-of-words + bigrams for fine-grained similarity
        tokens = [
            tok for tok in re.findall(r"[a-z0-9]+", low)
            if len(tok) >= 3 and tok not in STOPWORDS
        ]
        hash_start = min(12, dim // 2)
        hash_span = max(1, dim - hash_start)
        for tok in tokens:
            h = int(hashlib.blake2b(tok.encode("utf-8"), digest_size=8).hexdigest(), 16)
            slot = hash_start + (h % hash_span)
            sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
            vec[slot] += sign * 0.55

        for a, b in zip(tokens, tokens[1:], strict=False):
            bg = f"{a}_{b}"
            h = int(hashlib.blake2b(bg.encode("utf-8"), digest_size=8).hexdigest(), 16)
            slot = hash_start + (h % hash_span)
            sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
            vec[slot] += sign * 0.7

        norm = math.sqrt(sum(v * v for v in vec))
        if norm == 0.0:
            vec[0] = 1.0
            return vec
        return [round(v / norm, 6) for v in vec]

    def embed_texts(self, texts: list[str]) -> EmbeddingResult:
        t0 = perf_counter()
        vectors = [self._hash_embed_one(t) for t in texts]
        latency_ms = round((perf_counter() - t0) * 1000, 2)
        return EmbeddingResult(
            vectors=vectors,
            meta=ProviderMeta(
                provider=self.provider_name,
                model_name=self.embedding_model_name,
                prompt_version=self.prompt_version,
                is_demo=True,
                latency_ms=latency_ms,
                input_tokens=None,
                output_tokens=None,
                estimated_cost_usd=None,
            ),
        )

    def generate_insight(
        self,
        theme_name: str,
        theme_description: str,
        product_area: str,
        feedback_samples: list[dict[str, Any]],
        evidence_count: int,
    ) -> InsightDraftResult:
        t0 = perf_counter()
        sources = sorted({s.get("source", "Unknown") for s in feedback_samples})
        segments = sorted({s.get("customer_segment") for s in feedback_samples if s.get("customer_segment")})
        affected_segment = ", ".join(segments[:3]) if segments else "Not specified in uploaded feedback"

        neg_count = sum(1 for s in feedback_samples if s.get("sentiment") == "Negative")
        high_count = sum(1 for s in feedback_samples if s.get("urgency") == "High")
        sample_excerpts = [s.get("feedback_text", "")[:140].strip() for s in feedback_samples[:2]]

        observed_lines = [
            f"{evidence_count} feedback record(s) are currently linked to theme \"{theme_name}\" in {product_area}.",
            f"Sources represented: {', '.join(sources) if sources else 'Unknown'}.",
            f"Within the linked sample reviewed ({len(feedback_samples)} items): {neg_count} negative sentiment, {high_count} high urgency.",
        ]
        if sample_excerpts:
            observed_lines.append(
                "Representative real excerpts include: " + " | ".join(f'"{e}"' for e in sample_excerpts if e)
            )

        if evidence_count < 3:
            suggestion = (
                "AI Suggestion (Needs Review): Evidence volume is low (< 3 items). "
                "Collect additional customer feedback or run targeted interviews before committing engineering scope."
            )
        else:
            suggestion = (
                f"AI Suggestion (Demo Estimate — Human Review Required): Prioritize root-cause investigation "
                f"for {product_area} issues reflected in \"{theme_name}\". Scope a focused discovery spike "
                f"and validate impact with affected customers before finalizing roadmap priority."
            )

        problem_statement = (
            f"Customers across {', '.join(sources) or 'recorded channels'} report recurring friction "
            f"related to {theme_name.lower()} in {product_area}."
        )
        draft = InsightDraft(
            title=theme_name[:200],
            problem_statement=problem_statement,
            observed_facts="\n".join(observed_lines),
            ai_suggestion=suggestion,
            affected_segment=affected_segment[:160],
        )
        latency_ms = round((perf_counter() - t0) * 1000, 2)
        return InsightDraftResult(
            draft=draft,
            meta=ProviderMeta(
                provider=self.provider_name,
                model_name=self.model_name,
                prompt_version=self.prompt_version,
                is_demo=True,
                latency_ms=latency_ms,
            ),
        )

    def generate_prd(
        self,
        title: str,
        problem_statement: str,
        observed_facts: str,
        ai_suggestion: str,
        affected_segment: str,
        evidence_excerpts: list[str],
        additional_context: str = "",
    ) -> PRDDraftResult:
        t0 = perf_counter()
        evidence_bullets = (
            "\n".join(f"- \"{e.strip()}\"" for e in evidence_excerpts[:8])
            if evidence_excerpts
            else "- No linked evidence excerpts available yet — gather supporting records before approval."
        )
        extra_note = f"\n\nAdditional PM context: {additional_context.strip()}" if additional_context.strip() else ""

        sections = {
            "product_overview": (
                f"**[AI-Generated Demo Draft — Human Approval Required]**\n\n"
                f"This document outlines the proposed product response for **{title}**. "
                f"It translates verified customer feedback evidence into scoped requirements, "
                f"acceptance criteria, and a phased rollout plan.{extra_note}"
            ),
            "problem_statement": problem_statement,
            "target_users": (
                f"Observed segment hint: {affected_segment}.\n\n"
                f"*Assumption (to validate)*: Primary beneficiaries are active users encountering "
                f"this workflow weekly. Confirm segment size using product analytics before launch."
            ),
            "evidence_and_assumptions": (
                f"### Observed Facts\n{observed_facts}\n\n"
                f"### Supporting Feedback Excerpts (Verbatim)\n{evidence_bullets}\n\n"
                f"### AI Draft Assumptions (Unvalidated)\n"
                f"- Addressing the core friction will reduce repeat support volume for this theme.\n"
                f"- Proposed solution direction from AI suggestion: {ai_suggestion}\n"
                f"- These assumptions MUST NOT be treated as validated user research."
            ),
            "goals": (
                f"- Eliminate or materially reduce customer friction described in \"{title}\".\n"
                f"- Measurably improve task completion reliability and user confidence.\n"
                f"- Instrument telemetry to verify impact post-release."
            ),
            "non_goals": (
                "- Re-architecting unrelated modules outside the scoped problem area.\n"
                "- Building speculative customization not backed by linked feedback evidence.\n"
                "- Promising delivery dates prior to engineering estimation."
            ),
            "user_stories": (
                f"- As an affected user ({affected_segment}), I want the issue behind \"{title}\" resolved "
                f"so that I can complete my workflow reliably.\n"
                f"- As a product manager, I want usage and error telemetry tied to this change so I can "
                f"evaluate whether the problem actually improved.\n"
                f"- As a customer success lead, I want clear status visibility so I can follow up with impacted accounts."
            ),
            "functional_requirements": (
                "- FR-1: Reproduce and instrument the primary failure or friction path identified in linked feedback.\n"
                "- FR-2: Implement the core fix/enhancement with clear user-facing states and error recovery.\n"
                "- FR-3: Add accessible UI feedback (loading, empty, success, and actionable error messages).\n"
                "- FR-4: Preserve backward compatibility and existing workspace data isolation."
            ),
            "non_functional_requirements": (
                "- Reliability: Graceful degradation and actionable error messages on upstream failures.\n"
                "- Security & Privacy: Enforce server-side authorization and avoid logging sensitive user content.\n"
                "- Accessibility: Keyboard navigable and WCAG AA contrast for any UI changes.\n"
                "- Performance: Maintain or improve baseline latency on affected endpoints."
            ),
            "acceptance_criteria": (
                "- [ ] All linked reproduction scenarios pass automated tests.\n"
                "- [ ] No regressions in existing authentication, authorization, or core workflows.\n"
                "- [ ] Telemetry events fire accurately in staging.\n"
                "- [ ] Product manager reviews and approves the updated workflow before GA rollout."
            ),
            "success_metrics": (
                "- Primary (to baseline before launch): Reduction in feedback/ticket volume tagged to this theme.\n"
                "- Secondary: Improvement in task completion rate and reduction in error/latency rate.\n"
                "- Guardrail: No increase in unrelated support escalations or rollback events.\n"
                "- *Note*: Numeric target thresholds are intentionally left unset until real baseline data is measured."
            ),
            "risks_and_dependencies": (
                "- **Risk**: Root cause may differ across customer segments -> *Mitigation*: Run staged beta with instrumentation.\n"
                "- **Risk**: Scope creep during implementation -> *Mitigation*: Enforce documented non-goals.\n"
                "- **Dependency**: Engineering estimation spike and QA verification environment."
            ),
            "open_questions": (
                "- What exact percentage of active users currently encounter this issue (requires analytics query)?\n"
                "- Are there enterprise-specific constraints or migration requirements?\n"
                "- Should impacted customers be notified directly once shipped?"
            ),
            "proposed_rollout": (
                "1. **Internal Validation**: Ship behind feature flag; verify telemetry and edge cases.\n"
                "2. **Limited Pilot**: Enable for a small cohort (5–10 representative users) and collect qualitative feedback.\n"
                "3. **General Availability**: Roll out progressively while monitoring primary and guardrail metrics.\n"
                "4. **Post-Launch Review**: Compare measured results against pre-launch baseline after 2–4 weeks."
            ),
        }
        latency_ms = round((perf_counter() - t0) * 1000, 2)
        return PRDDraftResult(
            title=f"PRD: {title}"[:240],
            sections=sections,
            meta=ProviderMeta(
                provider=self.provider_name,
                model_name=self.model_name,
                prompt_version=self.prompt_version,
                is_demo=True,
                latency_ms=latency_ms,
            ),
        )
