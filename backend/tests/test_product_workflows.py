import pytest

from app.core.exceptions import AppError
from app.services.product_service import calculate_rice
from tests.conftest import register_and_headers


def test_rice_calculator_and_zero_effort_validation():
    assert calculate_rice(reach=1000, impact=2.0, confidence=0.8, effort=2.0) == 800.0
    assert calculate_rice(reach=500, impact=3.0, confidence=0.5, effort=1.5) == 500.0

    with pytest.raises(AppError):
        calculate_rice(reach=1000, impact=2.0, confidence=0.8, effort=0)
    with pytest.raises(AppError):
        calculate_rice(reach=1000, impact=2.0, confidence=0.8, effort=-1)
    with pytest.raises(AppError):
        calculate_rice(reach=0, impact=2.0, confidence=0.8, effort=1)
    with pytest.raises(AppError):
        calculate_rice(reach=100, impact=2.0, confidence=1.5, effort=1)


def test_full_end_to_end_workflow(client):
    data, headers = register_and_headers(client, "pm@example.com", "PM Workflow WS")
    ws_id = data["workspaces"][0]["id"]

    # 1. Create feedback items
    for text in [
        "Mobile login on iOS takes 18 seconds and times out after Face ID.",
        "Mobile login on Android keeps timing out after MFA.",
        "Authentication latency on mobile slows down our entire team.",
    ]:
        assert (
            client.post(
                f"/api/v1/feedback?workspace_id={ws_id}",
                headers=headers,
                json={"feedback_text": text, "product_area": "Authentication", "source": "Support ticket"},
            ).status_code
            == 201
        )

    # 2. Run classification synchronously
    job = client.post(
        f"/api/v1/classifications/run?workspace_id={ws_id}",
        headers=headers,
        json={"sync": True},
    )
    assert job.status_code == 202
    assert job.json()["status"] == "completed"
    assert job.json()["processed_items"] == 3

    # 3. Cluster into themes
    themes = client.post(
        f"/api/v1/themes/cluster?workspace_id={ws_id}",
        headers=headers,
        json={"similarity_threshold": 0.4, "min_cluster_size": 1},
    )
    assert themes.status_code == 200
    assert len(themes.json()) >= 1

    # 4. Generate insight and approve it
    insights = client.post(
        f"/api/v1/insights/generate?workspace_id={ws_id}",
        headers=headers,
        json={},
    )
    assert insights.status_code == 200
    ins_id = insights.json()[0]["id"]
    approved = client.post(
        f"/api/v1/insights/{ins_id}/approve?workspace_id={ws_id}",
        headers=headers,
        json={"review_note": "Confirmed by PM"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    # 5. Create feature proposal and score RICE
    feat = client.post(
        f"/api/v1/features?workspace_id={ws_id}",
        headers=headers,
        json={
            "title": "Mobile Login Latency Fix",
            "description": "Reduce token exchange round trips.",
            "product_area": "Authentication",
            "insight_id": ins_id,
        },
    )
    assert feat.status_code == 201
    feat_id = feat.json()["id"]

    scored = client.post(
        f"/api/v1/features/{feat_id}/rice?workspace_id={ws_id}",
        headers=headers,
        json={
            "reach": 1200,
            "impact": 3.0,
            "confidence": 0.85,
            "effort": 2.0,
            "assumptions": "Estimated mobile MAU",
            "rationale": "Highest urgency cluster",
        },
    )
    assert scored.status_code == 200
    assert scored.json()["latest_rice_score"] == 1530.0

    # Zero effort rejected via API
    zero = client.post(
        f"/api/v1/features/{feat_id}/rice?workspace_id={ws_id}",
        headers=headers,
        json={"reach": 100, "impact": 1.0, "confidence": 0.5, "effort": 0},
    )
    assert zero.status_code == 422

    # 6. Generate PRD, edit (creating v2), approve, export Markdown
    prd = client.post(
        f"/api/v1/prds/generate?workspace_id={ws_id}",
        headers=headers,
        json={"feature_id": feat_id, "insight_id": ins_id},
    )
    assert prd.status_code == 201
    prd_id = prd.json()["id"]
    assert prd.json()["current_version"] == 1

    edited = client.patch(
        f"/api/v1/prds/{prd_id}?workspace_id={ws_id}",
        headers=headers,
        json={
            "sections": {"goals": "Cut mobile p95 login latency by 60% after baseline measurement."},
            "change_summary": "Sharpened goals",
        },
    )
    assert edited.status_code == 200
    assert edited.json()["current_version"] == 2

    versions = client.get(f"/api/v1/prds/{prd_id}/versions?workspace_id={ws_id}", headers=headers)
    assert len(versions.json()) == 2

    prd_app = client.post(f"/api/v1/prds/{prd_id}/approve?workspace_id={ws_id}", headers=headers)
    assert prd_app.json()["status"] == "approved"

    md_export = client.get(f"/api/v1/prds/{prd_id}/export?workspace_id={ws_id}", headers=headers)
    assert md_export.status_code == 200
    assert "Cut mobile p95 login latency" in md_export.text

    # 7. Add to roadmap & move stage
    rm = client.post(
        f"/api/v1/roadmap?workspace_id={ws_id}",
        headers=headers,
        json={
            "title": "Mobile Login Latency Fix",
            "stage": "next",
            "feature_id": feat_id,
            "insight_id": ins_id,
            "owner": "Mobile Squad",
            "target_period": "Q1 2027",
        },
    )
    assert rm.status_code == 201
    rm_id = rm.json()["id"]
    assert rm.json()["priority_score"] == 1530.0

    moved = client.patch(
        f"/api/v1/roadmap/{rm_id}?workspace_id={ws_id}",
        headers=headers,
        json={"stage": "now", "status": "in_progress"},
    )
    assert moved.status_code == 200
    assert moved.json()["stage"] == "now"

    # 8. Analytics & AI Ops reflect real stored data
    overview = client.get(f"/api/v1/analytics/overview?workspace_id={ws_id}", headers=headers).json()
    assert overview["total_feedback"] == 3
    assert overview["insights_summary"]["approved"] == 1
    assert overview["roadmap_summary"]["now"] == 1

    ops = client.get(f"/api/v1/ai/metrics?workspace_id={ws_id}", headers=headers).json()
    assert ops["trace_sample_size"] >= 3
    assert ops["processing_success_rate"] == 1.0
