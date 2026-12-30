from tests.conftest import register_and_headers


def test_health_and_ready(client):
    assert client.get("/health").status_code == 200
    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json()["status"] == "ready"


def test_register_login_invalid_credentials_logout(client):
    data, headers = register_and_headers(client, "alice@example.com", "Alice WS")
    assert data["user"]["email"] == "alice@example.com"
    assert len(data["workspaces"]) == 1

    # Duplicate register blocked
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "full_name": "Alice Two",
            "password": "StrongPassword123!",
            "workspace_name": "Dup WS",
        },
    )
    assert dup.status_code == 409

    # Bad password rejected
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert bad.status_code == 401

    # Valid login succeeds
    ok = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert ok.status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

    # Logout revokes session
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_unauthenticated_access_denied(client):
    assert client.get("/api/v1/feedback").status_code == 401
    assert client.get("/api/v1/workspaces").status_code == 401
    assert client.get("/api/v1/analytics/overview").status_code == 401


def test_cross_workspace_isolation(client):
    alice_data, alice_headers = register_and_headers(client, "alice.iso@example.com", "Alice Team")
    bob_data, bob_headers = register_and_headers(client, "bob.iso@example.com", "Bob Team")

    alice_ws = alice_data["workspaces"][0]["id"]
    bob_ws = bob_data["workspaces"][0]["id"]

    # Alice creates feedback
    fb_resp = client.post(
        f"/api/v1/feedback?workspace_id={alice_ws}",
        headers=alice_headers,
        json={
            "feedback_text": "Private enterprise feedback belonging only to Alice workspace.",
            "source": "Support ticket",
            "product_area": "Authentication",
        },
    )
    assert fb_resp.status_code == 201
    fb_id = fb_resp.json()["id"]

    # Bob cannot read Alice's workspace list or feedback
    r_ws = client.get(f"/api/v1/feedback?workspace_id={alice_ws}", headers=bob_headers)
    assert r_ws.status_code == 403

    r_item = client.get(
        f"/api/v1/feedback/{fb_id}?workspace_id={bob_ws}", headers=bob_headers
    )
    assert r_item.status_code == 404

    r_del = client.delete(
        f"/api/v1/feedback/{fb_id}?workspace_id={alice_ws}", headers=bob_headers
    )
    assert r_del.status_code == 403


def test_cookie_csrf_protection(client):
    register_and_headers(client, "csrf@example.com", "CSRF WS")
    # Clear bearer header; rely only on cookie set during register, omit X-CSRF-Token
    r = client.post(
        "/api/v1/feedback",
        json={"feedback_text": "Should be blocked without CSRF token header."},
    )
    assert r.status_code == 403
