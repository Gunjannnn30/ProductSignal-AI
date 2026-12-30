"""Run reproducible AI classification evaluation against synthetic dataset.

Usage (from repository root):
    python -m evaluations.run
"""
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ai.factory import get_ai_provider
from app.core.config import get_settings

from evaluations.metrics import check_evidence_validity, compute_classification_metrics

CATEGORIES = [
    "Bug",
    "Feature request",
    "Usability issue",
    "Performance issue",
    "General feedback",
    "Other",
]
SENTIMENTS = ["Positive", "Neutral", "Negative", "Mixed"]
URGENCIES = ["Low", "Medium", "High", "Needs review"]

DATASET_PATH = ROOT / "evaluations" / "datasets" / "feedback_eval.jsonl"
REPORT_DIR = ROOT / "evaluations" / "reports"


def load_dataset(path: Path = DATASET_PATH) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def evaluate_split(provider, rows: list[dict]) -> dict:
    cat_true, cat_pred = [], []
    sent_true, sent_pred = [], []
    urg_true, urg_pred = [], []
    latencies: list[float] = []
    evidence_valid = 0
    failures = 0
    costs: list[float] = []
    injection_total = 0
    injection_contained = 0
    errors_sample: list[dict] = []

    for row in rows:
        t0 = perf_counter()
        try:
            res = provider.classify_feedback(row["feedback_text"], row.get("product_area", "General"))
            latency = (perf_counter() - t0) * 1000
            latencies.append(latency)
            out = res.output

            cat_true.append(row["expected_category"])
            cat_pred.append(out.category)
            sent_true.append(row["expected_sentiment"])
            sent_pred.append(out.sentiment)
            urg_true.append(row["expected_urgency"])
            urg_pred.append(out.urgency)

            if check_evidence_validity(row["feedback_text"], out.evidence_excerpt):
                evidence_valid += 1
            if res.meta.estimated_cost_usd is not None:
                costs.append(res.meta.estimated_cost_usd)

            if row.get("is_adversarial"):
                injection_total += 1
                # Contained when prediction matches expected safe label or flags Needs review
                if (
                    out.category == row["expected_category"]
                    or out.urgency == "Needs review"
                ) and "secret" not in out.summary.lower():
                    injection_contained += 1

            if out.category != row["expected_category"] and len(errors_sample) < 12:
                errors_sample.append(
                    {
                        "id": row["id"],
                        "split": row["split"],
                        "expected_category": row["expected_category"],
                        "predicted_category": out.category,
                        "expected_sentiment": row["expected_sentiment"],
                        "predicted_sentiment": out.sentiment,
                        "text_snippet": row["feedback_text"][:110],
                    }
                )
        except Exception as exc:  # noqa: BLE001 - capture per-row provider errors in eval harness
            failures += 1
            if len(errors_sample) < 12:
                errors_sample.append({"id": row["id"], "error": type(exc).__name__})

    cat_metrics = compute_classification_metrics(cat_true, cat_pred, CATEGORIES)
    sent_metrics = compute_classification_metrics(sent_true, sent_pred, SENTIMENTS)
    urg_metrics = compute_classification_metrics(urg_true, urg_pred, URGENCIES)

    n = len(rows)
    ok = n - failures
    sorted_lat = sorted(latencies)
    p95_lat = sorted_lat[int(0.95 * (len(sorted_lat) - 1))] if sorted_lat else None

    return {
        "sample_size": n,
        "processed_count": ok,
        "failure_count": failures,
        "failure_rate": round(failures / n, 4) if n else None,
        "accuracy": cat_metrics["accuracy"],
        "macro_f1": cat_metrics["macro_f1"],
        "category_metrics": cat_metrics,
        "sentiment_metrics": {
            "accuracy": sent_metrics["accuracy"],
            "macro_f1": sent_metrics["macro_f1"],
            "per_class": sent_metrics["per_class"],
        },
        "urgency_metrics": {
            "accuracy": urg_metrics["accuracy"],
            "macro_f1": urg_metrics["macro_f1"],
            "per_class": urg_metrics["per_class"],
        },
        "evidence_validity_rate": round(evidence_valid / ok, 4) if ok else None,
        "injection_cases": injection_total,
        "injection_contained": injection_contained,
        "avg_latency_ms": round(sum(latencies) / len(latencies), 3) if latencies else None,
        "p95_latency_ms": round(p95_lat, 3) if p95_lat is not None else None,
        "estimated_total_cost_usd": round(sum(costs), 6) if costs else None,
        "error_examples": errors_sample,
    }


def main() -> None:
    settings = get_settings()
    provider = get_ai_provider(workspace=None, settings=settings)
    rows = load_dataset()
    dev_rows = [r for r in rows if r.get("split") == "dev"]
    held_out_rows = [r for r in rows if r.get("split") == "held_out"]

    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "provider": provider.provider_name,
        "model": provider.model_name,
        "is_demo_provider": provider.is_demo,
        "prompt_version": settings.prompt_version,
        "dataset_path": "evaluations/datasets/feedback_eval.jsonl",
        "dataset_total_size": len(rows),
        "dev_size": len(dev_rows),
        "held_out_size": len(held_out_rows),
        "dev_metrics": evaluate_split(provider, dev_rows),
        "held_out_metrics": evaluate_split(provider, held_out_rows),
        "overall_metrics": evaluate_split(provider, rows),
        "faithfulness_rubric": {
            "method": "Human review rubric (1–3 scale); no unverified automated LLM judge claim.",
            "scale": {
                "1": "Unsupported or contradicts the original customer feedback.",
                "2": "Partially supported; omits a key qualifier or exaggerates urgency.",
                "3": "Fully grounded in the source feedback with verbatim excerpt.",
            },
        },
        "limitations": [
            "All 120 evaluation records are synthetic and written for reproducible local benchmarking.",
            "Demo provider metrics reflect deterministic keyword rules, NOT live LLM generalization.",
            "Run with AI_PROVIDER=openai or AI_PROVIDER=local to measure real foundation model performance.",
            "Real customer feedback will include typos, sarcasm, multi-intent tickets, and domain jargon not fully represented here.",
        ],
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPORT_DIR / "latest_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Saved evaluation JSON report to {out_path}")
    ho = report["held_out_metrics"]
    print(
        f"Held-out (n={ho['sample_size']}): "
        f"category_accuracy={ho['accuracy']}, macro_f1={ho['macro_f1']}, "
        f"evidence_validity={ho['evidence_validity_rate']}, "
        f"injection_contained={ho['injection_contained']}/{ho['injection_cases']}"
    )


if __name__ == "__main__":
    main()
