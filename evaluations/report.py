"""Generate human-readable Markdown report from latest evaluation JSON.

Usage (from repository root):
    python -m evaluations.report
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT_JSON = ROOT / "evaluations" / "reports" / "latest_report.json"
REPORT_MD = ROOT / "evaluations" / "reports" / "latest_report.md"


def _fmt_pct(val):
    if val is None:
        return "Unavailable"
    return f"{val * 100:.1f}%"


def _fmt_num(val, suffix=""):
    if val is None:
        return "Unavailable"
    return f"{val}{suffix}"


def build_markdown(data: dict) -> str:
    ho = data["held_out_metrics"]
    dev = data["dev_metrics"]
    cat_pc = ho["category_metrics"]["per_class"]
    cm = ho["category_metrics"]["confusion_matrix"]
    labels = list(cm.keys())

    lines = [
        "# ProductSignal AI — Classification Evaluation Report",
        "",
        f"- **Generated:** `{data['generated_at']}`",
        f"- **Provider:** `{data['provider']}` ({'Deterministic Demo Mode — NOT a live LLM benchmark' if data['is_demo_provider'] else 'Live Model Provider'})",
        f"- **Model:** `{data['model']}`",
        f"- **Prompt Version:** `{data['prompt_version']}`",
        f"- **Dataset:** `{data['dataset_path']}` (total={data['dataset_total_size']}, dev={data['dev_size']}, held_out={data['held_out_size']})",
        "",
        "## Headline Metrics (Held-Out Split vs Dev Split)",
        "",
        "| Metric | Held-Out (n=" + str(ho["sample_size"]) + ") | Dev (n=" + str(dev["sample_size"]) + ") |",
        "|---|---:|---:|",
        f"| Category Accuracy | {_fmt_pct(ho['accuracy'])} | {_fmt_pct(dev['accuracy'])} |",
        f"| Category Macro F1 | {_fmt_pct(ho['macro_f1'])} | {_fmt_pct(dev['macro_f1'])} |",
        f"| Sentiment Accuracy | {_fmt_pct(ho['sentiment_metrics']['accuracy'])} | {_fmt_pct(dev['sentiment_metrics']['accuracy'])} |",
        f"| Urgency Accuracy | {_fmt_pct(ho['urgency_metrics']['accuracy'])} | {_fmt_pct(dev['urgency_metrics']['accuracy'])} |",
        f"| Evidence Excerpt Validity | {_fmt_pct(ho['evidence_validity_rate'])} | {_fmt_pct(dev['evidence_validity_rate'])} |",
        f"| Prompt-Injection Containment | {ho['injection_contained']}/{ho['injection_cases']} | {dev['injection_contained']}/{dev['injection_cases']} |",
        f"| Processing Failure Rate | {_fmt_pct(ho['failure_rate'])} | {_fmt_pct(dev['failure_rate'])} |",
        f"| Avg Latency (ms) | {_fmt_num(ho['avg_latency_ms'], ' ms')} | {_fmt_num(dev['avg_latency_ms'], ' ms')} |",
        f"| P95 Latency (ms) | {_fmt_num(ho['p95_latency_ms'], ' ms')} | {_fmt_num(dev['p95_latency_ms'], ' ms')} |",
        f"| Estimated Total Cost (USD) | {_fmt_num(ho['estimated_total_cost_usd'])} | {_fmt_num(dev['estimated_total_cost_usd'])} |",
        "",
        "## Per-Class Category Metrics (Held-Out Split)",
        "",
        "| Category | Support | Precision | Recall | F1 |",
        "|---|---:|---:|---:|---:|",
    ]
    for lbl, m in cat_pc.items():
        lines.append(
            f"| {lbl} | {m['support']} | {_fmt_pct(m['precision'])} | {_fmt_pct(m['recall'])} | {_fmt_pct(m['f1'])} |"
        )

    lines.extend(["", "## Category Confusion Matrix (Held-Out, Rows=Expected, Cols=Predicted)", ""])
    header = "| Expected \\ Predicted | " + " | ".join(labels) + " |"
    sep = "|---|" + "|".join(["---:"] * len(labels)) + "|"
    lines.extend([header, sep])
    for r_lbl in labels:
        vals = " | ".join(str(cm[r_lbl].get(c_lbl, 0)) for c_lbl in labels)
        lines.append(f"| {r_lbl} | {vals} |")

    if ho.get("error_examples"):
        lines.extend(["", "## Sample Misclassifications (Held-Out)", ""])
        for err in ho["error_examples"][:8]:
            if "error" in err:
                lines.append(f"- `{err['id']}`: Error `{err['error']}`")
            else:
                lines.append(
                    f"- `{err['id']}`: expected **{err['expected_category']}**, got **{err['predicted_category']}** — \"{err['text_snippet']}...\""
                )

    lines.extend(
        [
            "",
            "## Summary Faithfulness Review Rubric",
            "",
            data["faithfulness_rubric"]["method"],
            "",
            "- **1 (Fail):** Unsupported or contradicts the original customer feedback.",
            "- **2 (Partial):** Partially supported; omits a key qualifier or exaggerates urgency.",
            "- **3 (Pass):** Fully grounded in the source feedback with verbatim excerpt.",
            "",
            "## Limitations & Notes",
            "",
        ]
    )
    for lim in data["limitations"]:
        lines.append(f"- {lim}")

    lines.extend(
        [
            "",
            "## Reproducing This Report",
            "",
            "```bash",
            "python -m evaluations.run",
            "python -m evaluations.report",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    if not REPORT_JSON.exists():
        raise SystemExit("Run `python -m evaluations.run` first to generate latest_report.json.")
    data = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
    md = build_markdown(data)
    REPORT_MD.write_text(md, encoding="utf-8")
    print(f"Saved evaluation Markdown report to {REPORT_MD}")


if __name__ == "__main__":
    main()
