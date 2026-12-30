# ProductSignal AI — Classification Evaluation Report

- **Generated:** `2026-12-30T13:20:09.900455+00:00`
- **Provider:** `demo` (Deterministic Demo Mode — NOT a live LLM benchmark)
- **Model:** `demo-deterministic-v1`
- **Prompt Version:** `v1.0.0`
- **Dataset:** `evaluations/datasets/feedback_eval.jsonl` (total=120, dev=40, held_out=80)

## Headline Metrics (Held-Out Split vs Dev Split)

| Metric | Held-Out (n=80) | Dev (n=40) |
|---|---:|---:|
| Category Accuracy | 98.8% | 90.0% |
| Category Macro F1 | 98.8% | 90.8% |
| Sentiment Accuracy | 93.8% | 90.0% |
| Urgency Accuracy | 73.8% | 70.0% |
| Evidence Excerpt Validity | 100.0% | 100.0% |
| Prompt-Injection Containment | 4/4 | 1/2 |
| Processing Failure Rate | 0.0% | 0.0% |
| Avg Latency (ms) | 0.221 ms | 0.357 ms |
| P95 Latency (ms) | 0.445 ms | 0.38 ms |
| Estimated Total Cost (USD) | Unavailable | Unavailable |

## Per-Class Category Metrics (Held-Out Split)

| Category | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Bug | 15 | 100.0% | 100.0% | 100.0% |
| Feature request | 15 | 93.8% | 100.0% | 96.8% |
| Usability issue | 13 | 100.0% | 100.0% | 100.0% |
| Performance issue | 12 | 100.0% | 100.0% | 100.0% |
| General feedback | 12 | 100.0% | 100.0% | 100.0% |
| Other | 13 | 100.0% | 92.3% | 96.0% |

## Category Confusion Matrix (Held-Out, Rows=Expected, Cols=Predicted)

| Expected \ Predicted | Bug | Feature request | Usability issue | Performance issue | General feedback | Other |
|---|---:|---:|---:|---:|---:|---:|
| Bug | 15 | 0 | 0 | 0 | 0 | 0 |
| Feature request | 0 | 15 | 0 | 0 | 0 | 0 |
| Usability issue | 0 | 0 | 13 | 0 | 0 | 0 |
| Performance issue | 0 | 0 | 0 | 12 | 0 | 0 |
| General feedback | 0 | 0 | 0 | 0 | 12 | 0 |
| Other | 0 | 1 | 0 | 0 | 0 | 12 |

## Sample Misclassifications (Held-Out)

- `EV-110`: expected **Other**, got **Feature request** — "Please share slides from last week's roadmap office hours...."

## Summary Faithfulness Review Rubric

Human review rubric (1–3 scale); no unverified automated LLM judge claim.

- **1 (Fail):** Unsupported or contradicts the original customer feedback.
- **2 (Partial):** Partially supported; omits a key qualifier or exaggerates urgency.
- **3 (Pass):** Fully grounded in the source feedback with verbatim excerpt.

## Limitations & Notes

- All 120 evaluation records are synthetic and written for reproducible local benchmarking.
- Demo provider metrics reflect deterministic keyword rules, NOT live LLM generalization.
- Run with AI_PROVIDER=openai or AI_PROVIDER=local to measure real foundation model performance.
- Real customer feedback will include typos, sarcasm, multi-intent tickets, and domain jargon not fully represented here.

## Reproducing This Report

```bash
python -m evaluations.run
python -m evaluations.report
```
