import json
import math
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ai_ops import AIJob, AITrace
from app.models.feedback import Classification, Feedback, Theme, ThemeFeedback
from app.models.product import Insight, RoadmapItem


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * pct
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(s[int(k)], 2)
    return round(s[f] * (c - k) + s[c] * (k - f), 2)


def get_analytics_overview(
    db: Session,
    workspace_id: str,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> dict[str, Any]:
    fb_stmt = select(Feedback).where(Feedback.workspace_id == workspace_id)
    if date_from:
        fb_stmt = fb_stmt.where(Feedback.feedback_date >= date_from)
    if date_to:
        fb_stmt = fb_stmt.where(Feedback.feedback_date <= date_to)
    feedback_rows = db.scalars(fb_stmt).all()
    fb_ids = [fb.id for fb in feedback_rows]

    cls_rows: list[Classification] = []
    if fb_ids:
        cls_rows = db.scalars(
            select(Classification).where(
                Classification.workspace_id == workspace_id,
                Classification.feedback_id.in_(fb_ids),
            )
        ).all()

    cat_counts = Counter(c.category for c in cls_rows)
    sent_counts = Counter(c.sentiment for c in cls_rows)
    urg_counts = Counter(c.urgency for c in cls_rows)
    area_counts = Counter(fb.product_area for fb in feedback_rows)
    source_counts = Counter(fb.source for fb in feedback_rows)

    cls_by_fb = {c.feedback_id: c for c in cls_rows}
    high_urgency_items = [
        {
            "id": fb.id,
            "summary": cls_by_fb[fb.id].summary,
            "product_area": fb.product_area,
            "source": fb.source,
            "category": cls_by_fb[fb.id].category,
            "feedback_date": fb.feedback_date.isoformat(),
        }
        for fb in sorted(feedback_rows, key=lambda x: x.feedback_date, reverse=True)
        if fb.id in cls_by_fb and cls_by_fb[fb.id].urgency == "High"
    ][:8]

    top_feature_requests = [
        {
            "id": fb.id,
            "summary": cls_by_fb[fb.id].summary,
            "product_area": fb.product_area,
            "urgency": cls_by_fb[fb.id].urgency,
            "feedback_date": fb.feedback_date.isoformat(),
        }
        for fb in sorted(feedback_rows, key=lambda x: x.feedback_date, reverse=True)
        if fb.id in cls_by_fb and cls_by_fb[fb.id].category == "Feature request"
    ][:8]

    # Themes sorted by count
    theme_rows = db.execute(
        select(Theme.id, Theme.name, Theme.product_area, func.count(ThemeFeedback.id).label("cnt"))
        .outerjoin(ThemeFeedback, Theme.id == ThemeFeedback.theme_id)
        .where(Theme.workspace_id == workspace_id)
        .group_by(Theme.id, Theme.name, Theme.product_area)
        .order_by(func.count(ThemeFeedback.id).desc())
        .limit(8)
    ).all()

    insights = db.scalars(select(Insight).where(Insight.workspace_id == workspace_id)).all()
    insight_counts = Counter(i.status for i in insights)

    roadmap_items = db.scalars(
        select(RoadmapItem).where(RoadmapItem.workspace_id == workspace_id)
    ).all()
    roadmap_stage_counts = Counter(r.stage for r in roadmap_items)
    roadmap_status_counts = Counter(r.status for r in roadmap_items)

    return {
        "total_feedback": len(feedback_rows),
        "classified_feedback": len(cls_rows),
        "unclassified_feedback": max(0, len(feedback_rows) - len(cls_rows)),
        "high_urgency_count": urg_counts.get("High", 0),
        "theme_count": db.scalar(select(func.count(Theme.id)).where(Theme.workspace_id == workspace_id)) or 0,
        "category_distribution": [{"name": k, "value": v} for k, v in cat_counts.most_common()],
        "sentiment_distribution": [{"name": k, "value": v} for k, v in sent_counts.most_common()],
        "urgency_distribution": [{"name": k, "value": v} for k, v in urg_counts.most_common()],
        "product_area_breakdown": [{"name": k, "value": v} for k, v in area_counts.most_common()],
        "source_breakdown": [{"name": k, "value": v} for k, v in source_counts.most_common()],
        "top_themes": [
            {"id": tid, "name": tname, "product_area": tarea, "count": cnt}
            for tid, tname, tarea, cnt in theme_rows
        ],
        "high_urgency_issues": high_urgency_items,
        "most_requested_features": top_feature_requests,
        "insights_summary": {
            "pending": insight_counts.get("pending", 0),
            "approved": insight_counts.get("approved", 0),
            "rejected": insight_counts.get("rejected", 0),
            "total": len(insights),
        },
        "roadmap_summary": {
            "now": roadmap_stage_counts.get("now", 0),
            "next": roadmap_stage_counts.get("next", 0),
            "later": roadmap_stage_counts.get("later", 0),
            "completed": roadmap_status_counts.get("completed", 0),
            "in_progress": roadmap_status_counts.get("in_progress", 0),
            "planned": roadmap_status_counts.get("planned", 0),
            "total": len(roadmap_items),
        },
    }


def get_analytics_trends(
    db: Session,
    workspace_id: str,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> dict[str, Any]:
    stmt = (
        select(Feedback.feedback_date, Classification.sentiment)
        .outerjoin(Classification, Classification.feedback_id == Feedback.id)
        .where(Feedback.workspace_id == workspace_id)
    )
    if date_from:
        stmt = stmt.where(Feedback.feedback_date >= date_from)
    if date_to:
        stmt = stmt.where(Feedback.feedback_date <= date_to)
    rows = db.execute(stmt.order_by(Feedback.feedback_date.asc())).all()

    buckets: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"date": "", "total": 0, "positive": 0, "negative": 0, "neutral": 0, "mixed": 0}
    )
    for dt, sentiment in rows:
        day = dt.strftime("%Y-%m-%d")
        b = buckets[day]
        b["date"] = day
        b["total"] += 1
        if sentiment:
            key = sentiment.lower()
            if key in b:
                b[key] += 1

    return {"series": [buckets[k] for k in sorted(buckets.keys())]}


def _load_latest_eval_report() -> dict[str, Any] | None:
    candidates = [
        Path("evaluations/reports/latest_report.json"),
        Path("../evaluations/reports/latest_report.json"),
    ]
    for path in candidates:
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                return None
    return None


def get_ai_operations_metrics(db: Session, workspace_id: str) -> dict[str, Any]:
    settings = get_settings()
    traces = db.scalars(
        select(AITrace)
        .where(AITrace.workspace_id == workspace_id)
        .order_by(AITrace.created_at.desc())
    ).all()
    jobs = db.scalars(
        select(AIJob)
        .where(AIJob.workspace_id == workspace_id)
        .order_by(AIJob.created_at.desc())
        .limit(30)
    ).all()
    classifications = db.scalars(
        select(Classification).where(Classification.workspace_id == workspace_id)
    ).all()

    total_traces = len(traces)
    success_traces = sum(1 for t in traces if t.status == "success")
    failed_traces = sum(1 for t in traces if t.status == "error")
    latencies = [t.latency_ms for t in traces if t.latency_ms is not None]

    input_tokens_list = [t.input_tokens for t in traces if t.input_tokens is not None]
    output_tokens_list = [t.output_tokens for t in traces if t.output_tokens is not None]
    costs = [t.estimated_cost_usd for t in traces if t.estimated_cost_usd is not None]

    total_cls = len(classifications)
    corrected_cls = sum(1 for c in classifications if c.human_corrected)
    failed_jobs = sum(1 for j in jobs if j.status == "failed")

    eval_report = _load_latest_eval_report()
    eval_accuracy = None
    eval_macro_f1 = None
    eval_sample_size = None
    eval_provider = None
    eval_timestamp = None
    if eval_report:
        summary = eval_report.get("held_out_metrics") or eval_report.get("overall_metrics") or {}
        eval_accuracy = summary.get("accuracy")
        eval_macro_f1 = summary.get("macro_f1")
        eval_sample_size = summary.get("sample_size")
        eval_provider = eval_report.get("provider")
        eval_timestamp = eval_report.get("generated_at")

    return {
        "prompt_version": settings.prompt_version,
        "configured_provider": settings.ai_provider,
        "configured_model": settings.active_model_name,
        "langfuse_enabled": settings.langfuse_enabled,
        "trace_sample_size": total_traces,
        "processing_success_rate": round(success_traces / total_traces, 4) if total_traces else None,
        "failed_trace_count": failed_traces,
        "avg_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else None,
        "p95_latency_ms": _percentile(latencies, 0.95),
        "total_input_tokens": sum(input_tokens_list) if input_tokens_list else None,
        "total_output_tokens": sum(output_tokens_list) if output_tokens_list else None,
        "estimated_cost_usd": round(sum(costs), 6) if costs else None,
        "classification_sample_size": total_cls,
        "human_correction_count": corrected_cls,
        "human_correction_rate": round(corrected_cls / total_cls, 4) if total_cls else None,
        "failed_jobs_count": failed_jobs,
        "evaluation": {
            "available": eval_report is not None,
            "accuracy": eval_accuracy,
            "macro_f1": eval_macro_f1,
            "sample_size": eval_sample_size,
            "provider": eval_provider,
            "generated_at": eval_timestamp,
        },
        "recent_jobs": [
            {
                "id": j.id,
                "job_type": j.job_type,
                "status": j.status,
                "attempts": j.attempts,
                "total_items": j.total_items,
                "processed_items": j.processed_items,
                "failed_items": j.failed_items,
                "error_message": j.error_message,
                "result_summary": j.result_summary,
                "created_at": j.created_at.isoformat(),
                "completed_at": j.completed_at.isoformat() if j.completed_at else None,
            }
            for j in jobs[:15]
        ],
        "recent_traces": [
            {
                "id": t.id,
                "operation": t.operation,
                "provider": t.provider,
                "model_name": t.model_name,
                "prompt_version": t.prompt_version,
                "status": t.status,
                "latency_ms": t.latency_ms,
                "input_tokens": t.input_tokens,
                "output_tokens": t.output_tokens,
                "estimated_cost_usd": t.estimated_cost_usd,
                "error_type": t.error_type,
                "created_at": t.created_at.isoformat(),
            }
            for t in traces[:25]
        ],
    }
