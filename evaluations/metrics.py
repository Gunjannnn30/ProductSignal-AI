from collections import Counter


def compute_classification_metrics(
    y_true: list[str], y_pred: list[str], labels: list[str]
) -> dict:
    """Compute deterministic accuracy, per-class P/R/F1, macro F1, and confusion matrix."""
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have the same length.")
    n = len(y_true)
    if n == 0:
        return {
            "sample_size": 0,
            "accuracy": None,
            "macro_precision": None,
            "macro_recall": None,
            "macro_f1": None,
            "per_class": {},
            "confusion_matrix": {},
        }

    correct = sum(1 for t, p in zip(y_true, y_pred, strict=False) if t == p)
    accuracy = correct / n

    present_labels = [lbl for lbl in labels if lbl in set(y_true) | set(y_pred)]
    per_class: dict[str, dict[str, float | int]] = {}
    precisions: list[float] = []
    recalls: list[float] = []
    f1s: list[float] = []

    for lbl in present_labels:
        tp = sum(1 for t, p in zip(y_true, y_pred, strict=False) if t == lbl and p == lbl)
        fp = sum(1 for t, p in zip(y_true, y_pred, strict=False) if t != lbl and p == lbl)
        fn = sum(1 for t, p in zip(y_true, y_pred, strict=False) if t == lbl and p != lbl)
        support = sum(1 for t in y_true if t == lbl)

        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0

        per_class[lbl] = {
            "support": support,
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
        }
        if support > 0:
            precisions.append(prec)
            recalls.append(rec)
            f1s.append(f1)

    confusion: dict[str, dict[str, int]] = {}
    for lbl in labels:
        row = Counter(p for t, p in zip(y_true, y_pred, strict=False) if t == lbl)
        confusion[lbl] = {col: row.get(col, 0) for col in labels}

    return {
        "sample_size": n,
        "accuracy": round(accuracy, 4),
        "macro_precision": round(sum(precisions) / len(precisions), 4) if precisions else 0.0,
        "macro_recall": round(sum(recalls) / len(recalls), 4) if recalls else 0.0,
        "macro_f1": round(sum(f1s) / len(f1s), 4) if f1s else 0.0,
        "per_class": per_class,
        "confusion_matrix": confusion,
    }


def check_evidence_validity(feedback_text: str, excerpt: str) -> bool:
    """Verify the excerpt is genuinely grounded in the source feedback text."""
    if not excerpt or not excerpt.strip():
        return False
    return excerpt.strip().lower() in feedback_text.lower()
