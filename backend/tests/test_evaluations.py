from evaluations.metrics import check_evidence_validity, compute_classification_metrics


def test_compute_classification_metrics_exact():
    labels = ["Bug", "Feature request", "Other"]
    y_true = ["Bug", "Bug", "Feature request", "Other"]
    y_pred = ["Bug", "Feature request", "Feature request", "Other"]
    m = compute_classification_metrics(y_true, y_pred, labels)
    assert m["sample_size"] == 4
    assert m["accuracy"] == 0.75
    assert m["per_class"]["Bug"]["precision"] == 1.0
    assert m["per_class"]["Bug"]["recall"] == 0.5
    assert m["per_class"]["Feature request"]["precision"] == 0.5
    assert m["per_class"]["Feature request"]["recall"] == 1.0
    assert m["confusion_matrix"]["Bug"]["Feature request"] == 1


def test_compute_classification_metrics_empty():
    m = compute_classification_metrics([], [], ["Bug"])
    assert m["sample_size"] == 0
    assert m["accuracy"] is None


def test_check_evidence_validity():
    text = "The dashboard takes 20 seconds to load on Safari."
    assert check_evidence_validity(text, "takes 20 seconds to load") is True
    assert check_evidence_validity(text, "completely invented excerpt") is False
    assert check_evidence_validity(text, "") is False
