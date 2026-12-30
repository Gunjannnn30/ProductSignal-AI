import math
from collections import Counter
from time import perf_counter

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.ai.base import ProviderMeta
from app.ai.factory import get_ai_provider
from app.ai.observability import record_ai_trace
from app.core.config import get_settings
from app.core.exceptions import bad_request, not_found
from app.core.security import utcnow
from app.models.ai_ops import AIJob
from app.models.auth import Workspace
from app.models.feedback import (
    Classification,
    Feedback,
    FeedbackEmbedding,
    Theme,
    ThemeFeedback,
)
from app.models.product import Insight
from app.schemas.domain import ThemeFeedbackItem, ThemeOut
from app.services.audit import log_audit_event

# How many missing embeddings one clustering call will backfill before returning early.
EMBED_BACKFILL_BATCH = 40


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def compute_centroid(vectors: list[list[float]]) -> list[float]:
    if not vectors:
        return []
    dim = len(vectors[0])
    sums = [0.0] * dim
    for v in vectors:
        for i in range(dim):
            sums[i] += v[i]
    n = len(vectors)
    avg = [s / n for s in sums]
    norm = math.sqrt(sum(x * x for x in avg))
    if norm == 0.0:
        return avg
    return [round(x / norm, 6) for x in avg]


def find_similar_feedback_ids(
    db: Session,
    workspace_id: str,
    query_vector: list[float],
    *,
    model_name: str,
    limit: int = 10,
) -> list[tuple[str, float]]:
    """Workspace- and model-scoped similarity search using pgvector on Postgres or Python cosine on SQLite."""
    query_dim = len(query_vector)
    if query_dim == 0:
        raise bad_request("Query embedding vector cannot be empty.", code="invalid_embedding")

    bind = db.get_bind()
    if bind.dialect.name == "postgresql":
        from sqlalchemy import text as sa_text

        stmt = sa_text(
            """
            SELECT feedback_id, (1 - (vector <=> CAST(:qvec AS vector))) AS similarity
            FROM feedback_embeddings
            WHERE workspace_id = :ws_id
              AND model_name = :model_name
              AND dimensions = :dim
            ORDER BY vector <=> CAST(:qvec AS vector) ASC
            LIMIT :lim
            """
        )
        # pgvector accepts bracketed string representation cleanly for untyped vector columns
        qvec_str = "[" + ",".join(str(float(x)) for x in query_vector) + "]"
        rows = db.execute(
            stmt,
            {
                "qvec": qvec_str,
                "ws_id": workspace_id,
                "model_name": model_name,
                "dim": query_dim,
                "lim": limit,
            },
        ).all()
        return [(fid, round(float(sim), 4)) for fid, sim in rows]

    rows = db.execute(
        select(
            FeedbackEmbedding.feedback_id,
            FeedbackEmbedding.vector,
            FeedbackEmbedding.dimensions,
        ).where(
            FeedbackEmbedding.workspace_id == workspace_id,
            FeedbackEmbedding.model_name == model_name,
            FeedbackEmbedding.dimensions == query_dim,
        )
    ).all()
    scored = [
        (fid, round(cosine_similarity(query_vector, vec), 4))
        for fid, vec, dim in rows
        if dim == query_dim and len(vec) == query_dim
    ]
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:limit]


def execute_classification_job(
    db: Session,
    job_id: str,
    workspace_id: str,
    feedback_ids: list[str] | None = None,
    only_unclassified: bool = True,
) -> AIJob:
    settings = get_settings()
    job = db.get(AIJob, job_id)
    if not job:
        raise not_found("AIJob")

    workspace = db.get(Workspace, workspace_id)
    if not workspace:
        job.status = "failed"
        job.error_message = "Workspace not found"
        db.commit()
        return job

    job.status = "running"
    job.attempts += 1
    job.started_at = utcnow()
    db.commit()

    try:
        provider = get_ai_provider(workspace, settings)
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(getattr(exc, "detail", exc))
        job.completed_at = utcnow()
        db.commit()
        return job

    stmt = (
        select(Feedback)
        .options(selectinload(Feedback.classification))
        .where(Feedback.workspace_id == workspace_id)
    )
    if feedback_ids:
        stmt = stmt.where(Feedback.id.in_(feedback_ids))
    items = db.scalars(stmt).all()
    if only_unclassified and not feedback_ids:
        items = [fb for fb in items if fb.classification is None]

    job.total_items = len(items)
    processed = 0
    failed = 0
    category_counts: Counter[str] = Counter()
    db.commit()

    for fb in items:
        t0 = perf_counter()
        try:
            res = provider.classify_feedback(fb.feedback_text, fb.product_area)
            existing = fb.classification
            review_status = "needs_review" if res.output.urgency == "Needs review" else "unreviewed"
            if existing:
                if not existing.human_corrected:
                    existing.category = res.output.category
                    existing.sentiment = res.output.sentiment
                    existing.product_area = res.output.product_area
                    existing.urgency = res.output.urgency
                    existing.summary = res.output.summary
                    existing.evidence_excerpt = res.output.evidence_excerpt
                    existing.review_status = review_status
                    existing.model_name = res.meta.model_name
                    existing.prompt_version = res.meta.prompt_version
                    existing.is_demo_output = res.meta.is_demo
            else:
                db.add(
                    Classification(
                        workspace_id=workspace_id,
                        feedback_id=fb.id,
                        category=res.output.category,
                        sentiment=res.output.sentiment,
                        product_area=res.output.product_area,
                        urgency=res.output.urgency,
                        summary=res.output.summary,
                        evidence_excerpt=res.output.evidence_excerpt,
                        review_status=review_status,
                        model_name=res.meta.model_name,
                        prompt_version=res.meta.prompt_version,
                        is_demo_output=res.meta.is_demo,
                    )
                )
            record_ai_trace(
                db,
                workspace_id=workspace_id,
                job_id=job.id,
                operation="classify_feedback",
                meta=res.meta,
                status="success",
                input_ref=fb.id,
                output_ref=res.output.category,
            )
            category_counts[res.output.category] += 1
            processed += 1
        except Exception as exc:
            failed += 1
            record_ai_trace(
                db,
                workspace_id=workspace_id,
                job_id=job.id,
                operation="classify_feedback",
                meta=ProviderMeta(
                    provider=provider.provider_name,
                    model_name=provider.model_name,
                    prompt_version=provider.prompt_version,
                    is_demo=provider.is_demo,
                    latency_ms=round((perf_counter() - t0) * 1000, 2),
                ),
                status="error",
                input_ref=fb.id,
                error_type=type(exc).__name__,
            )

    job.processed_items = processed
    job.failed_items = failed
    job.status = "failed" if (items and processed == 0 and failed > 0) else "completed"
    job.result_summary = {
        "provider": provider.provider_name,
        "model": provider.model_name,
        "is_demo": provider.is_demo,
        "categories": dict(category_counts),
    }
    job.completed_at = utcnow()
    db.commit()
    db.refresh(job)
    return job


def _generate_theme_label(items: list[Feedback]) -> tuple[str, str, str]:
    areas = Counter(fb.product_area for fb in items)
    top_area = areas.most_common(1)[0][0] if areas else "General"
    cats = Counter(fb.classification.category for fb in items if fb.classification)
    top_cat = cats.most_common(1)[0][0] if cats else "Feedback"

    # Pick concise domain label from real feedback terms
    stop = {
        "the", "and", "for", "that", "this", "with", "from", "have", "when", "into",
        "very", "also", "more", "some", "only", "your", "our", "they", "them", "been",
        "were", "would", "could", "should", "after", "before", "about", "please",
        "need", "every", "time", "still", "like", "just", "make", "really", "takes",
        "because", "there", "their", "while", "cannot", "does", "doesn", "won", "user",
        "users", "team", "app", "product", "customer", "feedback",
    }
    import re

    term_counts: Counter[str] = Counter()
    for fb in items:
        words = [w for w in re.findall(r"[a-z]{4,}", fb.feedback_text.lower()) if w not in stop]
        term_counts.update(set(words))
    top_terms = [w.title() for w, _ in term_counts.most_common(2)]
    phrase = " & ".join(top_terms) if top_terms else top_cat
    name = f"{top_area}: {phrase}"[:160]
    description = (
        f"Auto-grouped {len(items)} feedback record(s) primarily in {top_area} "
        f"({top_cat}) via greedy cosine-similarity clustering."
    )
    return name, description, top_area


def run_clustering_pipeline(
    db: Session,
    workspace_id: str,
    user_id: str,
    *,
    similarity_threshold: float = 0.42,
    min_cluster_size: int = 1,
    replace_auto_themes: bool = True,
) -> list[ThemeOut]:
    """Generate missing embeddings and cluster workspace feedback with greedy cosine centroid matching."""
    settings = get_settings()
    workspace = db.get(Workspace, workspace_id)
    if not workspace:
        raise not_found("Workspace")
    provider = get_ai_provider(workspace, settings)

    feedback_items = db.scalars(
        select(Feedback)
        .options(selectinload(Feedback.embeddings), selectinload(Feedback.classification))
        .where(Feedback.workspace_id == workspace_id)
        .order_by(Feedback.feedback_date.desc())
    ).all()
    if not feedback_items:
        return []

    active_embed_model = provider.embedding_model_name

    # Map existing embeddings strictly for the ACTIVE embedding model version
    active_emb_by_fb: dict[str, FeedbackEmbedding] = {}
    for fb in feedback_items:
        for emb in fb.embeddings:
            if emb.model_name == active_embed_model and len(emb.vector) == emb.dimensions:
                active_emb_by_fb[fb.id] = emb
                break

    # 1. Embed feedback lacking embeddings for the active model version.
    # Providers cap batch size and per-minute request counts (Gemini allows 100 of each),
    # so backfill a bounded slice per call and let the caller pace the remainder.
    missing = [fb for fb in feedback_items if fb.id not in active_emb_by_fb]
    if missing:
        batch = missing[:EMBED_BACKFILL_BATCH]
        texts = [fb.feedback_text for fb in batch]
        embed_res = provider.embed_texts(texts)
        if len(embed_res.vectors) != len(batch):
            raise bad_request("Embedding provider returned mismatched vector count.")
        expected_dim = len(embed_res.vectors[0]) if embed_res.vectors else 0
        if expected_dim == 0 or any(len(v) != expected_dim for v in embed_res.vectors):
            raise bad_request(
                "Embedding provider returned empty or inconsistent vector dimensions.",
                code="embedding_dimension_mismatch",
            )
        for fb, vec in zip(batch, embed_res.vectors, strict=False):
            emb = FeedbackEmbedding(
                workspace_id=workspace_id,
                feedback_id=fb.id,
                model_name=embed_res.meta.model_name,
                dimensions=len(vec),
                vector=vec,
            )
            db.add(emb)
            active_emb_by_fb[fb.id] = emb
        record_ai_trace(
            db,
            workspace_id=workspace_id,
            operation="embed_feedback_batch",
            meta=embed_res.meta,
            status="success",
            input_ref=f"{len(missing)}_items",
            output_ref=f"{len(embed_res.vectors)}_vectors",
        )
        db.flush()
        db.commit()
        if len(missing) > len(batch):
            return []

    # Validate uniform vector dimensions across all active-model embeddings
    dims_seen = {len(e.vector) for e in active_emb_by_fb.values()}
    if len(dims_seen) > 1:
        raise bad_request(
            f"Mixed embedding dimensions detected for model '{active_embed_model}': {sorted(dims_seen)}.",
            code="embedding_dimension_mismatch",
        )

    # 2. Optionally clear ONLY unlinked/unreviewed auto-generated themes.
    #    ALWAYS preserve manual themes AND any theme linked to an approved/rejected Insight.
    protected_theme_ids: set[str] = set()
    if replace_auto_themes:
        insight_protected_ids = set(
            db.scalars(
                select(Insight.theme_id).where(
                    Insight.workspace_id == workspace_id,
                    Insight.theme_id.is_not(None),
                    Insight.status.in_(("approved", "rejected")),
                )
            ).all()
        )
        manual_theme_ids = set(
            db.scalars(
                select(Theme.id).where(
                    Theme.workspace_id == workspace_id,
                    Theme.is_manual.is_(True),
                )
            ).all()
        )
        protected_theme_ids = manual_theme_ids | insight_protected_ids

        del_stmt = delete(Theme).where(
            Theme.workspace_id == workspace_id,
            Theme.is_manual.is_(False),
        )
        if protected_theme_ids:
            del_stmt = del_stmt.where(Theme.id.notin_(protected_theme_ids))
        db.execute(del_stmt)
        db.flush()

    # Keep items already belonging to protected themes untouched
    protected_feedback_ids: set[str] = set()
    if replace_auto_themes and protected_theme_ids:
        protected_feedback_ids = set(
            db.scalars(
                select(ThemeFeedback.feedback_id).where(
                    ThemeFeedback.theme_id.in_(protected_theme_ids)
                )
            ).all()
        )

    candidates = [
        fb for fb in feedback_items if fb.id not in protected_feedback_ids and fb.id in active_emb_by_fb
    ]

    # 3. Greedy cosine centroid clustering (deterministic order by feedback_date desc)
    clusters: list[dict] = []
    for fb in candidates:
        vec = active_emb_by_fb[fb.id].vector
        best_idx = -1
        best_sim = -1.0
        for idx, cl in enumerate(clusters):
            sim = cosine_similarity(vec, cl["centroid"])
            # Light bonus (+0.08) when product_area matches so cross-area noise stays separated
            if cl["primary_area"] == fb.product_area:
                sim = min(1.0, sim + 0.08)
            if sim > best_sim:
                best_sim = sim
                best_idx = idx

        if best_idx >= 0 and best_sim >= similarity_threshold:
            cl = clusters[best_idx]
            cl["members"].append((fb, best_sim))
            cl["centroid"] = compute_centroid([active_emb_by_fb[m[0].id].vector for m in cl["members"]])
        else:
            clusters.append(
                {
                    "primary_area": fb.product_area,
                    "centroid": vec,
                    "members": [(fb, 1.0)],
                }
            )

    created_themes: list[Theme] = []
    for cl in clusters:
        members = cl["members"]
        if len(members) < min_cluster_size:
            continue
        fbs = [m[0] for m in members]
        name, description, top_area = _generate_theme_label(fbs)
        dates = [fb.feedback_date for fb in fbs]
        theme = Theme(
            workspace_id=workspace_id,
            name=name,
            description=description,
            product_area=top_area,
            centroid_vector=cl["centroid"],
            embedding_model=active_embed_model,
            similarity_threshold=similarity_threshold,
            clustering_method="greedy_cosine_centroid_v1",
            is_manual=False,
            first_seen_at=min(dates),
            last_seen_at=max(dates),
        )
        db.add(theme)
        db.flush()

        # Pick top 3 closest members as representative feedback
        members_sorted = sorted(members, key=lambda pair: pair[1], reverse=True)
        for idx, (fb, sim) in enumerate(members_sorted):
            db.add(
                ThemeFeedback(
                    theme_id=theme.id,
                    feedback_id=fb.id,
                    similarity_score=round(float(sim), 4),
                    is_representative=(idx < 3),
                )
            )
        created_themes.append(theme)

    log_audit_event(
        db,
        workspace_id=workspace_id,
        user_id=user_id,
        action="themes.clustered",
        entity_type="theme_batch",
        metadata={
            "threshold": similarity_threshold,
            "embedding_model": active_embed_model,
            "themes_created": len(created_themes),
            "preserved_themes": len(protected_theme_ids),
            "feedback_processed": len(candidates),
        },
    )
    db.commit()
    return list_themes(db, workspace_id)


def serialize_theme(theme: Theme) -> ThemeOut:
    links = sorted(
        theme.feedback_links,
        key=lambda lnk: (not lnk.is_representative, -(lnk.similarity_score or 0.0)),
    )
    rep_items: list[ThemeFeedbackItem] = []
    all_ids: list[str] = []
    for lnk in links:
        fb = lnk.feedback
        all_ids.append(fb.id)
        rep_items.append(
            ThemeFeedbackItem(
                id=fb.id,
                feedback_text=fb.feedback_text,
                source=fb.source,
                product_area=fb.product_area,
                feedback_date=fb.feedback_date,
                similarity_score=lnk.similarity_score,
                is_representative=lnk.is_representative,
                category=fb.classification.category if fb.classification else None,
                sentiment=fb.classification.sentiment if fb.classification else None,
                urgency=fb.classification.urgency if fb.classification else None,
            )
        )
    return ThemeOut(
        id=theme.id,
        workspace_id=theme.workspace_id,
        name=theme.name,
        description=theme.description,
        product_area=theme.product_area,
        similarity_threshold=theme.similarity_threshold,
        clustering_method=theme.clustering_method,
        is_manual=theme.is_manual,
        feedback_count=len(all_ids),
        first_seen_at=theme.first_seen_at,
        last_seen_at=theme.last_seen_at,
        supporting_feedback_ids=all_ids,
        representative_feedback=rep_items[:6],
        created_at=theme.created_at,
    )


def list_themes(db: Session, workspace_id: str) -> list[ThemeOut]:
    themes = (
        db.scalars(
            select(Theme)
            .options(
                selectinload(Theme.feedback_links)
                .selectinload(ThemeFeedback.feedback)
                .selectinload(Feedback.classification)
            )
            .where(Theme.workspace_id == workspace_id)
        )
        .unique()
        .all()
    )
    serialized = [serialize_theme(t) for t in themes]
    serialized.sort(key=lambda t: t.feedback_count, reverse=True)
    return serialized


def _recompute_theme_metadata(db: Session, theme: Theme) -> None:
    links = db.scalars(
        select(ThemeFeedback)
        .options(selectinload(ThemeFeedback.feedback).selectinload(Feedback.embeddings))
        .where(ThemeFeedback.theme_id == theme.id)
    ).all()
    if not links:
        theme.first_seen_at = None
        theme.last_seen_at = None
        theme.centroid_vector = None
        return
    dates = [lnk.feedback.feedback_date for lnk in links]
    theme.first_seen_at = min(dates)
    theme.last_seen_at = max(dates)
    target_model = theme.embedding_model
    vecs: list[list[float]] = []
    for lnk in links:
        embs = lnk.feedback.embeddings
        chosen = None
        if target_model:
            chosen = next((e for e in embs if e.model_name == target_model), None)
        elif embs:
            chosen = embs[0]
            target_model = chosen.model_name
        if chosen and (not vecs or len(chosen.vector) == len(vecs[0])):
            vecs.append(chosen.vector)
    if vecs:
        theme.centroid_vector = compute_centroid(vecs)
        theme.embedding_model = target_model


def merge_themes(
    db: Session,
    workspace_id: str,
    user_id: str,
    source_theme_id: str,
    target_theme_id: str,
    new_name: str | None = None,
) -> ThemeOut:
    if source_theme_id == target_theme_id:
        raise bad_request("Source and target themes must be different.")
    src = db.scalar(
        select(Theme).where(Theme.id == source_theme_id, Theme.workspace_id == workspace_id)
    )
    tgt = db.scalar(
        select(Theme).where(Theme.id == target_theme_id, Theme.workspace_id == workspace_id)
    )
    if not src or not tgt:
        raise not_found("Theme")

    tgt_fb_ids = set(
        db.scalars(select(ThemeFeedback.feedback_id).where(ThemeFeedback.theme_id == tgt.id)).all()
    )
    src_links = db.scalars(select(ThemeFeedback).where(ThemeFeedback.theme_id == src.id)).all()
    for lnk in src_links:
        if lnk.feedback_id not in tgt_fb_ids:
            lnk.theme_id = tgt.id
        else:
            db.delete(lnk)

    if new_name:
        tgt.name = new_name.strip()
    tgt.is_manual = True
    tgt.clustering_method = "manual_merge"
    db.flush()
    _recompute_theme_metadata(db, tgt)
    db.delete(src)

    log_audit_event(
        db,
        workspace_id=workspace_id,
        user_id=user_id,
        action="themes.merged",
        entity_type="theme",
        entity_id=tgt.id,
        metadata={"source_theme_id": source_theme_id},
    )
    db.commit()
    loaded = db.scalar(
        select(Theme)
        .options(
            selectinload(Theme.feedback_links)
            .selectinload(ThemeFeedback.feedback)
            .selectinload(Feedback.classification)
        )
        .where(Theme.id == tgt.id)
    )
    return serialize_theme(loaded)


def split_theme(
    db: Session,
    workspace_id: str,
    user_id: str,
    source_theme_id: str,
    new_theme_name: str,
    new_theme_description: str,
    feedback_ids: list[str],
) -> ThemeOut:
    src = db.scalar(
        select(Theme).where(Theme.id == source_theme_id, Theme.workspace_id == workspace_id)
    )
    if not src:
        raise not_found("Theme")

    links_to_move = db.scalars(
        select(ThemeFeedback).where(
            ThemeFeedback.theme_id == src.id,
            ThemeFeedback.feedback_id.in_(feedback_ids),
        )
    ).all()
    if not links_to_move:
        raise bad_request("None of the specified feedback IDs belong to this theme.")

    new_theme = Theme(
        workspace_id=workspace_id,
        name=new_theme_name.strip(),
        description=new_theme_description.strip() or f"Split manually from {src.name}",
        product_area=src.product_area,
        similarity_threshold=src.similarity_threshold,
        clustering_method="manual_split",
        is_manual=True,
    )
    db.add(new_theme)
    db.flush()

    for lnk in links_to_move:
        lnk.theme_id = new_theme.id
        lnk.is_representative = True

    src.is_manual = True
    db.flush()
    _recompute_theme_metadata(db, src)
    _recompute_theme_metadata(db, new_theme)

    log_audit_event(
        db,
        workspace_id=workspace_id,
        user_id=user_id,
        action="themes.split",
        entity_type="theme",
        entity_id=new_theme.id,
        metadata={"source_theme_id": source_theme_id, "moved_count": len(links_to_move)},
    )
    db.commit()
    loaded = db.scalar(
        select(Theme)
        .options(
            selectinload(Theme.feedback_links)
            .selectinload(ThemeFeedback.feedback)
            .selectinload(Feedback.classification)
        )
        .where(Theme.id == new_theme.id)
    )
    return serialize_theme(loaded)
