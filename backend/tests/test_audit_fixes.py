from unittest.mock import patch

import pytest
from sqlalchemy import select

from app.ai.base import EmbeddingResult, ProviderMeta
from app.ai.demo_provider import DemoAIProvider
from app.ai.factory import get_ai_provider
from app.core.config import Settings
from app.core.database import SessionLocal
from app.core.exceptions import AppError
from app.models.auth import Workspace
from app.models.feedback import Feedback, FeedbackEmbedding, Theme
from app.models.product import Insight, InsightEvidence
from app.services.pipeline_service import find_similar_feedback_ids, run_clustering_pipeline
from tests.conftest import register_and_headers


def test_embedding_model_version_isolation_and_similarity_scoping(client):
    owner, headers = register_and_headers(client, "embed.owner@example.com", "Embed WS")
    other, other_headers = register_and_headers(client, "embed.other@example.com", "Other WS")
    ws_id = owner["workspaces"][0]["id"]
    other_ws = other["workspaces"][0]["id"]

    # Seed feedback in both workspaces
    r1 = client.post(
        f"/api/v1/feedback?workspace_id={ws_id}",
        headers=headers,
        json={"feedback_text": "Mobile login on iOS takes 18 seconds and times out.", "product_area": "Authentication"},
    )
    r2 = client.post(
        f"/api/v1/feedback?workspace_id={ws_id}",
        headers=headers,
        json={"feedback_text": "Mobile login on Android keeps timing out after MFA.", "product_area": "Authentication"},
    )
    r_other = client.post(
        f"/api/v1/feedback?workspace_id={other_ws}",
        headers=other_headers,
        json={"feedback_text": "Mobile login on iOS takes 18 seconds and times out.", "product_area": "Authentication"},
    )
    assert r1.status_code == r2.status_code == r_other.status_code == 201
    fb1_id = r1.json()["id"]
    other_fb_id = r_other.json()["id"]

    db = SessionLocal()
    try:
        # Cluster with 128d demo model
        run_clustering_pipeline(db, ws_id, owner["user"]["id"], similarity_threshold=0.4)
        run_clustering_pipeline(db, other_ws, other["user"]["id"], similarity_threshold=0.4)

        # Now switch to a 64d model version — MUST isolate embeddings without overwriting 128d rows
        provider_64 = DemoAIProvider(embedding_dim=64)
        with patch("app.services.pipeline_service.get_ai_provider", return_value=provider_64):
            themes_64 = run_clustering_pipeline(db, ws_id, owner["user"]["id"], similarity_threshold=0.4)
            assert len(themes_64) >= 1

        embs_fb1 = db.scalars(
            select(FeedbackEmbedding).where(FeedbackEmbedding.feedback_id == fb1_id)
        ).all()
        model_dims = {e.model_name: e.dimensions for e in embs_fb1}
        assert model_dims["demo-hash-embed-128d"] == 128
        assert model_dims["demo-hash-embed-64d"] == 64

        # Similarity search strictly scoped by workspace_id AND model_name
        q128 = next(e.vector for e in embs_fb1 if e.model_name == "demo-hash-embed-128d")
        hits_128 = find_similar_feedback_ids(db, ws_id, q128, model_name="demo-hash-embed-128d", limit=10)
        hit_ids = {h[0] for h in hits_128}
        assert fb1_id in hit_ids
        assert other_fb_id not in hit_ids  # cross-workspace denied!

        # Querying 64d model with a 128d vector returns zero mismatched hits
        hits_cross_model = find_similar_feedback_ids(
            db, ws_id, q128, model_name="demo-hash-embed-64d", limit=10
        )
        assert hits_cross_model == []
    finally:
        db.close()


def test_embedding_dimension_mismatch_rejected(client):
    owner, headers = register_and_headers(client, "dim.err@example.com", "Dim Error WS")
    ws_id = owner["workspaces"][0]["id"]
    for t in [
        "First feedback item about billing invoice issue.",
        "Second feedback item about dashboard load latency.",
    ]:
        client.post(
            f"/api/v1/feedback?workspace_id={ws_id}",
            headers=headers,
            json={"feedback_text": t, "product_area": "Billing"},
        )

    bad_provider = DemoAIProvider(embedding_dim=128)
    bad_provider.embed_texts = lambda texts: EmbeddingResult(  # type: ignore[method-assign]
        vectors=[[0.1, 0.2], [0.1, 0.2, 0.3]],
        meta=ProviderMeta(
            provider="demo",
            model_name="broken-embed-model",
            prompt_version="v1.0.0",
            is_demo=True,
            latency_ms=1.0,
        ),
    )

    db = SessionLocal()
    try:
        with (
            patch("app.services.pipeline_service.get_ai_provider", return_value=bad_provider),
            pytest.raises(AppError) as exc_info,
        ):
            run_clustering_pipeline(db, ws_id, owner["user"]["id"])
        assert exc_info.value.status_code == 400
    finally:
        db.close()


def test_reclustering_preserves_approved_insight_theme_and_evidence(client):
    owner, headers = register_and_headers(client, "preserve@example.com", "Preserve WS")
    ws_id = owner["workspaces"][0]["id"]

    # Create two distinct topic groups
    for area, text in [
        ("Authentication", "Mobile login on iOS takes 18 seconds and times out."),
        ("Authentication", "Android mobile login timed out after MFA prompt."),
        ("Billing", "Our billing invoice showed a duplicate charge yesterday."),
        ("Billing", "We were double charged for three seats on our invoice."),
    ]:
        assert (
            client.post(
                f"/api/v1/feedback?workspace_id={ws_id}",
                headers=headers,
                json={"feedback_text": text, "product_area": area, "source": "Support ticket"},
            ).status_code
            == 201
        )

    # Cluster -> generate insights -> approve ONLY the first insight
    themes_before = client.post(
        f"/api/v1/themes/cluster?workspace_id={ws_id}",
        headers=headers,
        json={"similarity_threshold": 0.45, "min_cluster_size": 1},
    ).json()
    assert len(themes_before) >= 2

    insights = client.post(
        f"/api/v1/insights/generate?workspace_id={ws_id}",
        headers=headers,
        json={},
    ).json()
    approved_ins = insights[0]
    protected_theme_id = approved_ins["theme_id"]
    evidence_ids_before = {ev["feedback_id"] for ev in approved_ins["evidence_items"]}

    client.post(
        f"/api/v1/insights/{approved_ins['id']}/approve?workspace_id={ws_id}",
        headers=headers,
        json={"review_note": "Approved evidence snapshot"},
    )

    # Add new feedback and recluster with a completely different threshold
    client.post(
        f"/api/v1/feedback?workspace_id={ws_id}",
        headers=headers,
        json={
            "feedback_text": "Please add scheduled weekly CSV export reports for execs.",
            "product_area": "Analytics & Reporting",
            "source": "Survey",
        },
    )
    client.post(
        f"/api/v1/themes/cluster?workspace_id={ws_id}",
        headers=headers,
        json={"similarity_threshold": 0.25, "min_cluster_size": 1, "replace_auto_themes": True},
    )

    db = SessionLocal()
    try:
        # Protected theme MUST still exist, approved insight MUST remain linked, evidence immutable
        assert db.get(Theme, protected_theme_id) is not None
        ins_after = db.get(Insight, approved_ins["id"])
        assert ins_after is not None
        assert ins_after.status == "approved"
        assert ins_after.theme_id == protected_theme_id

        ev_after = {
            e.feedback_id
            for e in db.scalars(
                select(InsightEvidence).where(InsightEvidence.insight_id == approved_ins["id"])
            ).all()
        }
        assert ev_after == evidence_ids_before
    finally:
        db.close()


def test_external_ai_consent_blocks_openai_and_remote_local_urls():
    ws_unconsented = Workspace(
        name="Private WS",
        slug="private-ws",
        description="",
        is_demo=False,
        allow_external_ai=False,
    )
    ws_consented = Workspace(
        name="Consented WS",
        slug="consented-ws",
        description="",
        is_demo=False,
        allow_external_ai=True,
    )

    cfg_openai = Settings(ai_provider="openai", openai_api_key="sk-test-fake-key-for-unit-test")
    with pytest.raises(AppError) as exc1:
        get_ai_provider(ws_unconsented, cfg_openai)
    assert exc1.value.status_code == 400
    assert "external_ai_not_authorized" in str(exc1.value.detail)

    # Consented workspace is allowed to instantiate OpenAI provider
    provider = get_ai_provider(ws_consented, cfg_openai)
    assert provider.provider_name == "openai"

    # Remote non-local AI_BASE_URL also requires consent!
    cfg_remote = Settings(ai_provider="local", ai_base_url="https://api.external-llm.example.com/v1")
    with pytest.raises(AppError) as exc2:
        get_ai_provider(ws_unconsented, cfg_remote)
    assert "external_ai_not_authorized" in str(exc2.value.detail)

    # True loopback localhost URL is allowed without external AI consent
    cfg_loopback = Settings(ai_provider="local", ai_base_url="http://localhost:11434/v1")
    local_p = get_ai_provider(ws_unconsented, cfg_loopback)
    assert local_p.provider_name == "local"
    # Embedding model identity is namespaced by provider name
    assert local_p.embedding_model_name == "local/text-embedding-3-small"
    assert provider.embedding_model_name == "openai/text-embedding-3-small"

    # Untrusted .local / .internal wildcard domains are NOT treated as loopback
    cfg_fake_local = Settings(ai_provider="local", ai_base_url="https://proxy.attacker.local/v1")
    with pytest.raises(AppError) as exc3:
        get_ai_provider(ws_unconsented, cfg_fake_local)
    assert "external_ai_not_authorized" in str(exc3.value.detail)


def test_production_config_validation_rejects_insecure_defaults():
    insecure = Settings(
        app_env="production",
        secret_key="dev-only-short",
        cookie_secure=False,
        database_url="sqlite:///./prod.db",
        allowed_origins="http://localhost:3000",
    )
    with pytest.raises(RuntimeError, match="Insecure production configuration"):
        insecure.validate_production_settings()

    secure = Settings(
        app_env="production",
        secret_key="a-very-long-random-production-secret-key-over-32-chars",
        cookie_secure=True,
        database_url="postgres://user:pass@db.example.com:5432/productsignal",
        allowed_origins="https://app.example.com",
    )
    # Normalizes postgres:// to postgresql+psycopg:// and disables auto schema creation
    assert secure.database_url.startswith("postgresql+psycopg://")
    assert secure.should_auto_create_schema is False
    assert secure.is_demo_public_enabled is False
    secure.validate_production_settings()


def test_viewer_role_cannot_mutate_workspace_data(client):
    owner, owner_headers = register_and_headers(client, "owner.rbac@example.com", "RBAC WS")
    ws_id = owner["workspaces"][0]["id"]
    _viewer, viewer_headers = register_and_headers(client, "viewer.rbac@example.com", "Viewer Own")

    # Add viewer to owner's workspace
    add_res = client.post(
        f"/api/v1/workspaces/{ws_id}/members",
        headers=owner_headers,
        json={"email": "viewer.rbac@example.com", "role": "viewer"},
    )
    assert add_res.status_code == 201

    # Viewer CAN read feedback and analytics
    assert client.get(f"/api/v1/feedback?workspace_id={ws_id}", headers=viewer_headers).status_code == 200
    assert client.get(f"/api/v1/analytics/overview?workspace_id={ws_id}", headers=viewer_headers).status_code == 200

    # Viewer CANNOT create feedback, run classification, cluster, create features, or add roadmap items
    assert (
        client.post(
            f"/api/v1/feedback?workspace_id={ws_id}",
            headers=viewer_headers,
            json={"feedback_text": "Unauthorized viewer write attempt."},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/classifications/run?workspace_id={ws_id}",
            headers=viewer_headers,
            json={"sync": True},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/themes/cluster?workspace_id={ws_id}",
            headers=viewer_headers,
            json={"similarity_threshold": 0.45},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/features?workspace_id={ws_id}",
            headers=viewer_headers,
            json={"title": "Viewer Feature Attempt"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/roadmap?workspace_id={ws_id}",
            headers=viewer_headers,
            json={"title": "Viewer Roadmap Attempt", "stage": "now"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/workspaces/{ws_id}",
            headers=viewer_headers,
            json={"allow_external_ai": True},
        ).status_code
        == 403
    )
    db = SessionLocal()
    try:
        assert len(db.scalars(select(Feedback).where(Feedback.workspace_id == ws_id)).all()) == 0
    finally:
        db.close()
