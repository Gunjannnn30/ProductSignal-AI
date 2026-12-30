from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.ai.factory import get_ai_provider
from app.ai.observability import record_ai_trace
from app.core.config import get_settings
from app.core.exceptions import bad_request, not_found
from app.models.auth import Workspace
from app.models.feedback import Feedback, Theme, ThemeFeedback
from app.models.product import (
    PRD,
    FeatureProposal,
    Insight,
    InsightEvidence,
    PRDVersion,
    RICEScore,
    RoadmapItem,
)
from app.schemas import PRD_SECTION_LABELS
from app.schemas.domain import (
    FeatureCreate,
    FeatureOut,
    InsightEvidenceOut,
    InsightOut,
    PRDGenerateRequest,
    PRDOut,
    PRDUpdate,
    RICEScoreInput,
    RICEScoreOut,
    RoadmapItemCreate,
    RoadmapItemOut,
    RoadmapItemUpdate,
)
from app.services.audit import log_audit_event


def calculate_rice(reach: float, impact: float, confidence: float, effort: float) -> float:
    """Compute RICE = (Reach * Impact * Confidence) / Effort with zero-effort guard."""
    if effort <= 0:
        raise bad_request("Effort must be greater than zero.", code="zero_effort")
    if reach <= 0:
        raise bad_request("Reach must be greater than zero.", code="invalid_reach")
    if not (0 < confidence <= 1.0):
        raise bad_request("Confidence must be between 0 and 1.0 (e.g. 0.8 for 80%).", code="invalid_confidence")
    if not (0.25 <= impact <= 3.0):
        raise bad_request("Impact must be between 0.25 and 3.0.", code="invalid_impact")
    return round((reach * impact * confidence) / effort, 2)


def _evidence_coverage_and_confidence(count: int, reviewed_count: int) -> tuple[str, str]:
    if count < 3:
        return "low", "needs_review"
    if count >= 8 and reviewed_count >= 1:
        return "high", "high"
    if count >= 5:
        return "medium", "medium"
    return "medium", "needs_review"


def serialize_insight(ins: Insight) -> InsightOut:
    ev_out = [
        InsightEvidenceOut(
            id=e.id,
            feedback_id=e.feedback_id,
            excerpt=e.excerpt,
            source=e.feedback.source if e.feedback else None,
            feedback_text=e.feedback.feedback_text if e.feedback else None,
            feedback_date=e.feedback.feedback_date if e.feedback else None,
        )
        for e in ins.evidence_items
    ]
    return InsightOut(
        id=ins.id,
        workspace_id=ins.workspace_id,
        theme_id=ins.theme_id,
        theme_name=ins.theme.name if ins.theme else None,
        title=ins.title,
        problem_statement=ins.problem_statement,
        observed_facts=ins.observed_facts,
        ai_suggestion=ins.ai_suggestion,
        affected_segment=ins.affected_segment,
        evidence_count=ins.evidence_count,
        evidence_coverage=ins.evidence_coverage,
        confidence_label=ins.confidence_label,
        status=ins.status,
        review_note=ins.review_note,
        is_demo_output=ins.is_demo_output,
        model_name=ins.model_name,
        prompt_version=ins.prompt_version,
        reviewed_at=ins.reviewed_at,
        evidence_items=ev_out,
        created_at=ins.created_at,
        updated_at=ins.updated_at,
    )


def generate_insights_from_themes(
    db: Session,
    workspace_id: str,
    user_id: str,
    theme_ids: list[str] | None = None,
) -> list[InsightOut]:
    workspace = db.get(Workspace, workspace_id)
    if not workspace:
        raise not_found("Workspace")
    provider = get_ai_provider(workspace, get_settings())

    stmt = (
        select(Theme)
        .options(
            selectinload(Theme.feedback_links)
            .selectinload(ThemeFeedback.feedback)
            .selectinload(Feedback.classification)
        )
        .where(Theme.workspace_id == workspace_id)
    )
    if theme_ids:
        stmt = stmt.where(Theme.id.in_(theme_ids))
    themes = db.scalars(stmt).unique().all()

    created_or_updated: list[str] = []
    for theme in themes:
        links = theme.feedback_links
        if not links:
            continue
        samples = [
            {
                "id": lnk.feedback.id,
                "source": lnk.feedback.source,
                "customer_segment": lnk.feedback.customer_segment,
                "feedback_text": lnk.feedback.feedback_text,
                "sentiment": lnk.feedback.classification.sentiment if lnk.feedback.classification else None,
                "urgency": lnk.feedback.classification.urgency if lnk.feedback.classification else None,
            }
            for lnk in links[:10]
        ]
        reviewed = sum(
            1
            for lnk in links
            if lnk.feedback.classification and lnk.feedback.classification.review_status in ("approved", "corrected")
        )
        coverage, conf = _evidence_coverage_and_confidence(len(links), reviewed)

        draft_res = provider.generate_insight(
            theme_name=theme.name,
            theme_description=theme.description,
            product_area=theme.product_area,
            feedback_samples=samples,
            evidence_count=len(links),
        )
        record_ai_trace(
            db,
            workspace_id=workspace_id,
            operation="generate_insight",
            meta=draft_res.meta,
            status="success",
            input_ref=theme.id,
            output_ref=draft_res.draft.title[:80],
        )

        # Skip overwriting already approved/rejected insights unless explicitly requested
        existing = db.scalar(
            select(Insight).where(
                Insight.workspace_id == workspace_id,
                Insight.theme_id == theme.id,
                Insight.status == "pending",
            )
        )
        if existing:
            ins = existing
            ins.title = draft_res.draft.title
            ins.problem_statement = draft_res.draft.problem_statement
            ins.observed_facts = draft_res.draft.observed_facts
            ins.ai_suggestion = draft_res.draft.ai_suggestion
            ins.affected_segment = draft_res.draft.affected_segment
            ins.evidence_count = len(links)
            ins.evidence_coverage = coverage
            ins.confidence_label = conf
            ins.is_demo_output = draft_res.meta.is_demo
            ins.model_name = draft_res.meta.model_name
            ins.prompt_version = draft_res.meta.prompt_version
            # Refresh evidence links
            existing_ev_ids = {
                e.feedback_id
                for e in db.scalars(select(InsightEvidence).where(InsightEvidence.insight_id == ins.id)).all()
            }
        else:
            ins = Insight(
                workspace_id=workspace_id,
                theme_id=theme.id,
                title=draft_res.draft.title,
                problem_statement=draft_res.draft.problem_statement,
                observed_facts=draft_res.draft.observed_facts,
                ai_suggestion=draft_res.draft.ai_suggestion,
                affected_segment=draft_res.draft.affected_segment,
                evidence_count=len(links),
                evidence_coverage=coverage,
                confidence_label=conf,
                status="pending",
                is_demo_output=draft_res.meta.is_demo,
                model_name=draft_res.meta.model_name,
                prompt_version=draft_res.meta.prompt_version,
            )
            db.add(ins)
            db.flush()
            existing_ev_ids = set()

        for lnk in links[:12]:
            if lnk.feedback_id not in existing_ev_ids:
                excerpt = (
                    lnk.feedback.classification.evidence_excerpt
                    if lnk.feedback.classification
                    else lnk.feedback.feedback_text[:260]
                )
                db.add(
                    InsightEvidence(
                        insight_id=ins.id,
                        feedback_id=lnk.feedback_id,
                        excerpt=excerpt,
                    )
                )
        created_or_updated.append(ins.id)

    log_audit_event(
        db,
        workspace_id=workspace_id,
        user_id=user_id,
        action="insights.generated",
        entity_type="insight_batch",
        metadata={"count": len(created_or_updated)},
    )
    db.commit()
    return list_insights(db, workspace_id)


def list_insights(db: Session, workspace_id: str, status_filter: str | None = None) -> list[InsightOut]:
    stmt = (
        select(Insight)
        .options(
            selectinload(Insight.theme),
            selectinload(Insight.evidence_items).selectinload(InsightEvidence.feedback),
        )
        .where(Insight.workspace_id == workspace_id)
    )
    if status_filter:
        stmt = stmt.where(Insight.status == status_filter)
    rows = db.scalars(stmt.order_by(Insight.evidence_count.desc(), Insight.created_at.desc())).unique().all()
    return [serialize_insight(r) for r in rows]


def serialize_feature(feat: FeatureProposal) -> FeatureOut:
    return FeatureOut(
        id=feat.id,
        workspace_id=feat.workspace_id,
        insight_id=feat.insight_id,
        insight_title=feat.insight.title if feat.insight else None,
        title=feat.title,
        description=feat.description,
        product_area=feat.product_area,
        status=feat.status,
        latest_rice_score=feat.latest_rice_score,
        rice_scores=[RICEScoreOut.model_validate(s) for s in feat.rice_scores],
        created_at=feat.created_at,
        updated_at=feat.updated_at,
    )


def create_feature_proposal(
    db: Session, workspace_id: str, user_id: str, payload: FeatureCreate
) -> FeatureOut:
    if payload.insight_id:
        ins = db.scalar(
            select(Insight).where(Insight.id == payload.insight_id, Insight.workspace_id == workspace_id)
        )
        if not ins:
            raise not_found("Insight")
    feat = FeatureProposal(
        workspace_id=workspace_id,
        insight_id=payload.insight_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        product_area=payload.product_area.strip(),
    )
    db.add(feat)
    db.flush()
    log_audit_event(
        db,
        workspace_id=workspace_id,
        user_id=user_id,
        action="feature.created",
        entity_type="feature_proposal",
        entity_id=feat.id,
    )
    db.commit()
    loaded = db.scalar(
        select(FeatureProposal)
        .options(selectinload(FeatureProposal.insight), selectinload(FeatureProposal.rice_scores))
        .where(FeatureProposal.id == feat.id)
    )
    return serialize_feature(loaded)


def add_rice_score(
    db: Session, workspace_id: str, user_id: str, feature_id: str, payload: RICEScoreInput
) -> FeatureOut:
    feat = db.scalar(
        select(FeatureProposal).where(
            FeatureProposal.id == feature_id, FeatureProposal.workspace_id == workspace_id
        )
    )
    if not feat:
        raise not_found("FeatureProposal")
    score_val = calculate_rice(payload.reach, payload.impact, payload.confidence, payload.effort)
    score = RICEScore(
        workspace_id=workspace_id,
        feature_id=feat.id,
        reach=payload.reach,
        impact=payload.impact,
        confidence=payload.confidence,
        effort=payload.effort,
        score=score_val,
        assumptions=payload.assumptions.strip(),
        rationale=payload.rationale.strip(),
        is_ai_estimate=payload.is_ai_estimate,
        created_by_user_id=user_id,
    )
    db.add(score)
    feat.latest_rice_score = score_val
    log_audit_event(
        db,
        workspace_id=workspace_id,
        user_id=user_id,
        action="feature.rice_scored",
        entity_type="feature_proposal",
        entity_id=feat.id,
        metadata={"score": score_val, "is_ai_estimate": payload.is_ai_estimate},
    )
    db.commit()
    loaded = db.scalar(
        select(FeatureProposal)
        .options(selectinload(FeatureProposal.insight), selectinload(FeatureProposal.rice_scores))
        .where(FeatureProposal.id == feat.id)
    )
    return serialize_feature(loaded)


def serialize_prd(db: Session, prd: PRD) -> PRDOut:
    evidence_details = []
    if prd.linked_feedback_ids:
        fbs = db.scalars(
            select(Feedback).where(
                Feedback.workspace_id == prd.workspace_id,
                Feedback.id.in_(prd.linked_feedback_ids),
            )
        ).all()
        for fb in fbs:
            evidence_details.append(
                {
                    "id": fb.id,
                    "source": fb.source,
                    "product_area": fb.product_area,
                    "excerpt": fb.feedback_text[:280],
                    "feedback_date": fb.feedback_date.isoformat(),
                }
            )
    return PRDOut(
        id=prd.id,
        workspace_id=prd.workspace_id,
        insight_id=prd.insight_id,
        feature_id=prd.feature_id,
        title=prd.title,
        status=prd.status,
        current_version=prd.current_version,
        sections=prd.sections,
        linked_feedback_ids=prd.linked_feedback_ids,
        linked_evidence=evidence_details,
        is_ai_generated=prd.is_ai_generated,
        is_demo_output=prd.is_demo_output,
        model_name=prd.model_name,
        prompt_version=prd.prompt_version,
        approved_at=prd.approved_at,
        created_at=prd.created_at,
        updated_at=prd.updated_at,
    )


def generate_prd_draft(
    db: Session, workspace_id: str, user_id: str, payload: PRDGenerateRequest
) -> PRDOut:
    workspace = db.get(Workspace, workspace_id)
    if not workspace:
        raise not_found("Workspace")
    provider = get_ai_provider(workspace, get_settings())

    insight: Insight | None = None
    feature: FeatureProposal | None = None
    if payload.insight_id:
        insight = db.scalar(
            select(Insight)
            .options(selectinload(Insight.evidence_items))
            .where(Insight.id == payload.insight_id, Insight.workspace_id == workspace_id)
        )
        if not insight:
            raise not_found("Insight")
    if payload.feature_id:
        feature = db.scalar(
            select(FeatureProposal).where(
                FeatureProposal.id == payload.feature_id,
                FeatureProposal.workspace_id == workspace_id,
            )
        )
        if not feature:
            raise not_found("FeatureProposal")
        if not insight and feature.insight_id:
            insight = db.scalar(
                select(Insight)
                .options(selectinload(Insight.evidence_items))
                .where(Insight.id == feature.insight_id, Insight.workspace_id == workspace_id)
            )

    if not insight and not feature and not payload.title:
        raise bad_request("Provide an insight_id, feature_id, or title to generate a PRD.")

    title = payload.title or (feature.title if feature else insight.title)  # type: ignore[union-attr]
    problem = insight.problem_statement if insight else (feature.description if feature else title)  # type: ignore[union-attr]
    observed = insight.observed_facts if insight else "No linked insight yet — attach feedback evidence before approval."
    suggestion = insight.ai_suggestion if insight else "Review scope and link supporting evidence."
    segment = insight.affected_segment if insight else "To be determined"
    excerpts = [ev.excerpt for ev in insight.evidence_items] if insight else []
    linked_fb_ids = [ev.feedback_id for ev in insight.evidence_items] if insight else []

    res = provider.generate_prd(
        title=title,
        problem_statement=problem,
        observed_facts=observed,
        ai_suggestion=suggestion,
        affected_segment=segment,
        evidence_excerpts=excerpts,
        additional_context=payload.additional_context,
    )
    record_ai_trace(
        db,
        workspace_id=workspace_id,
        operation="generate_prd",
        meta=res.meta,
        status="success",
        input_ref=insight.id if insight else (feature.id if feature else None),
        output_ref=res.title[:80],
    )

    prd = PRD(
        workspace_id=workspace_id,
        insight_id=insight.id if insight else None,
        feature_id=feature.id if feature else None,
        title=res.title,
        status="draft",
        current_version=1,
        sections=res.sections,
        linked_feedback_ids=linked_fb_ids,
        is_ai_generated=True,
        is_demo_output=res.meta.is_demo,
        model_name=res.meta.model_name,
        prompt_version=res.meta.prompt_version,
    )
    db.add(prd)
    db.flush()

    db.add(
        PRDVersion(
            prd_id=prd.id,
            version_number=1,
            title=prd.title,
            sections=prd.sections,
            change_summary="Initial AI-generated draft",
            created_by_user_id=user_id,
        )
    )
    log_audit_event(
        db,
        workspace_id=workspace_id,
        user_id=user_id,
        action="prd.generated",
        entity_type="prd",
        entity_id=prd.id,
        metadata={"is_demo": res.meta.is_demo},
    )
    db.commit()
    db.refresh(prd)
    return serialize_prd(db, prd)


def update_prd(
    db: Session, workspace_id: str, user_id: str, prd_id: str, payload: PRDUpdate
) -> PRDOut:
    prd = db.scalar(select(PRD).where(PRD.id == prd_id, PRD.workspace_id == workspace_id))
    if not prd:
        raise not_found("PRD")

    if payload.title is not None:
        prd.title = payload.title.strip()
    if payload.sections is not None:
        merged = dict(prd.sections)
        merged.update(payload.sections)
        prd.sections = merged

    prd.current_version += 1
    db.add(
        PRDVersion(
            prd_id=prd.id,
            version_number=prd.current_version,
            title=prd.title,
            sections=prd.sections,
            change_summary=payload.change_summary,
            created_by_user_id=user_id,
        )
    )
    log_audit_event(
        db,
        workspace_id=workspace_id,
        user_id=user_id,
        action="prd.updated",
        entity_type="prd",
        entity_id=prd.id,
        metadata={"version": prd.current_version},
    )
    db.commit()
    db.refresh(prd)
    return serialize_prd(db, prd)


def export_prd_markdown(prd: PRD) -> str:
    label_mode = "Demo AI Draft" if prd.is_demo_output else "AI-Generated Draft"
    lines = [
        f"# {prd.title}",
        "",
        f"> **Status:** {prd.status.upper()} | **Version:** v{prd.current_version} | "
        f"**Origin:** {label_mode} (`{prd.model_name}`, prompt `{prd.prompt_version}`)",
        "",
    ]
    for key, label in PRD_SECTION_LABELS.items():
        content = prd.sections.get(key, "").strip() or "_Not specified yet._"
        lines.extend([f"## {label}", "", content, ""])
    if prd.linked_feedback_ids:
        lines.extend(["## Linked Feedback Record IDs", ""])
        for fid in prd.linked_feedback_ids:
            lines.append(f"- `{fid}`")
        lines.append("")
    return "\n".join(lines)


def serialize_roadmap_item(item: RoadmapItem) -> RoadmapItemOut:
    return RoadmapItemOut(
        id=item.id,
        workspace_id=item.workspace_id,
        insight_id=item.insight_id,
        insight_title=item.insight.title if item.insight else None,
        feature_id=item.feature_id,
        feature_title=item.feature.title if item.feature else None,
        title=item.title,
        description=item.description,
        stage=item.stage,
        position=item.position,
        priority_score=item.priority_score,
        owner=item.owner,
        status=item.status,
        dependencies=item.dependencies,
        target_period=item.target_period,
        rationale=item.rationale,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def create_roadmap_item(
    db: Session, workspace_id: str, user_id: str, payload: RoadmapItemCreate
) -> RoadmapItemOut:
    priority = payload.priority_score
    if payload.feature_id:
        feat = db.scalar(
            select(FeatureProposal).where(
                FeatureProposal.id == payload.feature_id,
                FeatureProposal.workspace_id == workspace_id,
            )
        )
        if not feat:
            raise not_found("FeatureProposal")
        if priority is None:
            priority = feat.latest_rice_score
    if payload.insight_id:
        ins = db.scalar(
            select(Insight).where(
                Insight.id == payload.insight_id,
                Insight.workspace_id == workspace_id,
            )
        )
        if not ins:
            raise not_found("Insight")

    item = RoadmapItem(
        workspace_id=workspace_id,
        insight_id=payload.insight_id,
        feature_id=payload.feature_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        stage=payload.stage,
        priority_score=priority,
        owner=payload.owner.strip() or "Unassigned",
        status=payload.status.strip() or "planned",
        dependencies=payload.dependencies.strip(),
        target_period=payload.target_period.strip() or "TBD",
        rationale=payload.rationale.strip(),
    )
    db.add(item)
    db.flush()
    log_audit_event(
        db,
        workspace_id=workspace_id,
        user_id=user_id,
        action="roadmap.created",
        entity_type="roadmap_item",
        entity_id=item.id,
        metadata={"stage": item.stage},
    )
    db.commit()
    loaded = db.scalar(
        select(RoadmapItem)
        .options(selectinload(RoadmapItem.insight), selectinload(RoadmapItem.feature))
        .where(RoadmapItem.id == item.id)
    )
    return serialize_roadmap_item(loaded)


def update_roadmap_item(
    db: Session, workspace_id: str, user_id: str, item_id: str, payload: RoadmapItemUpdate
) -> RoadmapItemOut:
    item = db.scalar(
        select(RoadmapItem).where(
            RoadmapItem.id == item_id, RoadmapItem.workspace_id == workspace_id
        )
    )
    if not item:
        raise not_found("RoadmapItem")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(item, k, v)
    log_audit_event(
        db,
        workspace_id=workspace_id,
        user_id=user_id,
        action="roadmap.updated",
        entity_type="roadmap_item",
        entity_id=item.id,
        metadata=data,
    )
    db.commit()
    loaded = db.scalar(
        select(RoadmapItem)
        .options(selectinload(RoadmapItem.insight), selectinload(RoadmapItem.feature))
        .where(RoadmapItem.id == item.id)
    )
    return serialize_roadmap_item(loaded)
