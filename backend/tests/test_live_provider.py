"""Opt-in live AI provider verification tests.

Cleanly skipped unless OPENAI_API_KEY (or local AI_BASE_URL) is configured.
Run explicitly with: pytest backend/tests/test_live_provider.py -m live_ai -v
"""
import os

import pytest

from app.ai.openai_provider import OpenAICompatibleProvider

HAS_OPENAI = bool(os.getenv("OPENAI_API_KEY"))
HAS_LOCAL = bool(os.getenv("AI_BASE_URL"))


@pytest.mark.live_ai
@pytest.mark.skipif(not (HAS_OPENAI or HAS_LOCAL), reason="No live OPENAI_API_KEY or AI_BASE_URL configured")
def test_live_provider_classify_and_embed():
    provider = OpenAICompatibleProvider(
        provider_name="openai" if HAS_OPENAI else "local",
        api_key=os.getenv("OPENAI_API_KEY", "local-key"),
        model_name=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        embedding_model_name=os.getenv("EMBEDDING_MODEL", "text-embedding-3-small"),
        base_url=os.getenv("AI_BASE_URL") or None,
    )
    sample = "Mobile login on iOS takes 18 seconds and times out after Face ID verification."
    cls_res = provider.classify_feedback(sample, "Authentication")
    assert cls_res.output.category in ("Bug", "Performance issue")
    assert cls_res.output.evidence_excerpt.lower() in sample.lower()
    assert cls_res.meta.is_demo is False

    emb_res = provider.embed_texts([sample, "We were double charged on our invoice."])
    assert len(emb_res.vectors) == 2
    assert len(emb_res.vectors[0]) == len(emb_res.vectors[1]) > 0
