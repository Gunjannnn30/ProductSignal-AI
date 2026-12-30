"""Real PostgreSQL + pgvector integration tests.

Uses `TEST_POSTGRES_URL` (separate from `DATABASE_URL` so conftest.py's SQLite
override for unit tests never masks PostgreSQL verification).

Set `REQUIRE_POSTGRES_TESTS=1` (used in CI) to FAIL instead of skipping when
`TEST_POSTGRES_URL` is missing or unreachable.
"""
import os
import subprocess
import sys
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

from app.ai.demo_provider import DemoAIProvider
from app.core.database import Base
from app.models.auth import User, Workspace, WorkspaceMembership
from app.models.feedback import Feedback, FeedbackEmbedding, Theme
from app.models.product import Insight, InsightEvidence
from app.services.feedback_service import compute_content_hash
from app.services.pipeline_service import find_similar_feedback_ids, run_clustering_pipeline
from app.services.product_service import generate_insights_from_themes

TEST_PG_URL = os.getenv("TEST_POSTGRES_URL", "").strip()
REQUIRE_PG = os.getenv("REQUIRE_POSTGRES_TESTS", "").strip() in ("1", "true", "yes")


def _normalize_pg(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def _require_or_skip(reason: str) -> None:
    if REQUIRE_PG:
        pytest.fail(f"REQUIRE_POSTGRES_TESTS=1 but PostgreSQL test cannot run: {reason}")
    pytest.skip(reason)


@pytest.mark.pgvector
def test_pgvector_migrations_isolation_models_and_reclustering():
    if not TEST_PG_URL:
        _require_or_skip("TEST_POSTGRES_URL is not set.")

    pg_url = _normalize_pg(TEST_PG_URL)
    if not pg_url.startswith("postgresql"):
        _require_or_skip("TEST_POSTGRES_URL must point to PostgreSQL.")

    eng = create_engine(pg_url, future=True)
    with eng.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        ext = conn.execute(
            text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
        ).first()
        assert ext is not None

    # Verify fresh Alembic migration upgrade cleanly on the disposable test DB
    backend_dir = Path(__file__).resolve().parent.parent
    env = os.environ.copy()
    env["DATABASE_URL"] = pg_url
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(backend_dir),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"alembic upgrade head failed:\n{proc.stderr}\n{proc.stdout}"

    Base.metadata.create_all(bind=eng)
    Session = sessionmaker(bind=eng, future=True)
    db = Session()

    tag = uuid.uuid4().hex[:8]
    user = User(
        email=f"pg.{tag}@example.com",
        full_name="PG Tester",
        password_hash="not-used-in-direct-db-test",
        is_active=True,
    )
    ws_a = Workspace(name=f"PG WS A {tag}", slug=f"pg-a-{tag}", description="", is_demo=False)
    ws_b = Workspace(name=f"PG WS B {tag}", slug=f"pg-b-{tag}", description="", is_demo=False)
    db.add_all([user, ws_a, ws_b])
    db.flush()
    db.add(WorkspaceMembership(workspace_id=ws_a.id, user_id=user.id, role="owner"))
    db.flush()

    try:
        fb_a1 = Feedback(
            workspace_id=ws_a.id,
            feedback_text="Mobile login latency issue on iOS",
            product_area="Authentication",
            content_hash=compute_content_hash("Mobile login latency issue on iOS", f"a1-{tag}"),
        )
        fb_a2 = Feedback(
            workspace_id=ws_a.id,
            feedback_text="Billing invoice duplicate charge",
            product_area="Billing",
            content_hash=compute_content_hash("Billing invoice duplicate charge", f"a2-{tag}"),
        )
        fb_b1 = Feedback(
            workspace_id=ws_b.id,
            feedback_text="Mobile login latency issue other workspace",
            product_area="Authentication",
            content_hash=compute_content_hash("Mobile login latency issue other", f"b1-{tag}"),
        )
        db.add_all([fb_a1, fb_a2, fb_b1])
        db.flush()

        # Store 4d embeddings for model_v1 AND 8d embeddings for model_v2 on the SAME feedback
        db.add_all(
            [
                FeedbackEmbedding(
                    workspace_id=ws_a.id,
                    feedback_id=fb_a1.id,
                    model_name="provider-a/test-4d",
                    dimensions=4,
                    vector=[1.0, 0.0, 0.0, 0.0],
                ),
                FeedbackEmbedding(
                    workspace_id=ws_a.id,
                    feedback_id=fb_a2.id,
                    model_name="provider-a/test-4d",
                    dimensions=4,
                    vector=[0.0, 1.0, 0.0, 0.0],
                ),
                FeedbackEmbedding(
                    workspace_id=ws_b.id,
                    feedback_id=fb_b1.id,
                    model_name="provider-a/test-4d",
                    dimensions=4,
                    vector=[1.0, 0.0, 0.0, 0.0],
                ),
                FeedbackEmbedding(
                    workspace_id=ws_a.id,
                    feedback_id=fb_a1.id,
                    model_name="provider-b/test-8d",
                    dimensions=8,
                    vector=[1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
                ),
            ]
        )
        db.commit()

        # Real pgvector CAST(:qvec AS vector) cosine similarity + workspace + model isolation
        results_4d = find_similar_feedback_ids(
            db, ws_a.id, [0.99, 0.01, 0.0, 0.0], model_name="provider-a/test-4d", limit=10
        )
        assert [r[0] for r in results_4d] == [fb_a1.id, fb_a2.id]
        assert results_4d[0][1] > results_4d[1][1]
        assert fb_b1.id not in {r[0] for r in results_4d}

        results_8d = find_similar_feedback_ids(
            db,
            ws_a.id,
            [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            model_name="provider-b/test-8d",
            limit=10,
        )
        assert [r[0] for r in results_8d] == [fb_a1.id]

        # Reclustering with approved insight preserves theme & InsightEvidence on PostgreSQL
        p_demo = DemoAIProvider(embedding_dim=16)
        with patch("app.services.pipeline_service.get_ai_provider", return_value=p_demo):
            themes = run_clustering_pipeline(db, ws_a.id, user.id, similarity_threshold=0.4)
            assert len(themes) >= 1
        with patch("app.services.product_service.get_ai_provider", return_value=p_demo):
            insights = generate_insights_from_themes(db, ws_a.id, user.id, [themes[0].id])
            assert len(insights) == 1
        ins_obj = db.get(Insight, insights[0].id)
        assert ins_obj is not None
        ins_obj.status = "approved"
        protected_theme_id = ins_obj.theme_id
        ev_before = {
            e.feedback_id
            for e in db.scalars(
                select(InsightEvidence).where(InsightEvidence.insight_id == ins_obj.id)
            ).all()
        }
        db.commit()

        with patch("app.services.pipeline_service.get_ai_provider", return_value=p_demo):
            run_clustering_pipeline(
                db, ws_a.id, user.id, similarity_threshold=0.1, replace_auto_themes=True
            )
        assert db.get(Theme, protected_theme_id) is not None
        ins_after = db.get(Insight, ins_obj.id)
        assert ins_after is not None and ins_after.theme_id == protected_theme_id
        ev_after = {
            e.feedback_id
            for e in db.scalars(
                select(InsightEvidence).where(InsightEvidence.insight_id == ins_obj.id)
            ).all()
        }
        assert ev_after == ev_before
    finally:
        db.delete(ws_a)
        db.delete(ws_b)
        db.delete(user)
        db.commit()
        db.close()
        eng.dispose()
