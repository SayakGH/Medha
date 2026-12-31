def test_login_admin_success(client, admin_user):
    response = client.post(
        "/auth/login",
        json={"email": "admin@test.com", "password": "AdminPass123!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert "hashed_password" not in data


def test_login_learner_success(client, learner_a):
    response = client.post(
        "/auth/login",
        json={"email": "learner_a@test.com", "password": "LearnerPass123!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data


def test_login_wrong_password_fails(client, admin_user):
    response = client.post(
        "/auth/login",
        json={"email": "admin@test.com", "password": "WrongPassword!"},
    )
    assert response.status_code in (400, 401)
    assert "access_token" not in response.json()


def test_login_unknown_email_fails(client):
    response = client.post(
        "/auth/login",
        json={"email": "nobody@test.com", "password": "SomePassword123!"},
    )
    assert response.status_code in (400, 401)


def test_login_missing_fields_returns_422(client):
    response = client.post("/auth/login", json={"email": "admin@test.com"})
    assert response.status_code == 422


def test_signup_creates_learner_and_rejects_duplicate(client):
    payload = {
        "username": "new_learner",
        "email": "new_learner@test.com",
        "password": "NewUserPass123!",
    }
    first = client.post("/auth/signup", json=payload)
    assert first.status_code in (200, 201)
    data = first.json()
    assert data["email"] == "new_learner@test.com"
    assert "hashed_password" not in data
    assert "password" not in data

    duplicate = client.post("/auth/signup", json=payload)
    assert duplicate.status_code in (400, 409)


def test_refresh_token_rotation(client, learner_a):
    login = client.post(
        "/auth/login",
        json={"email": "learner_a@test.com", "password": "LearnerPass123!"},
    )
    refresh_token = login.json()["refresh_token"]

    refreshed = client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert refreshed.status_code == 200
    assert "access_token" in refreshed.json()
    assert "refresh_token" in refreshed.json()

    reused = client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert reused.status_code in (400, 401)


def test_auth_me_requires_token_and_returns_user(client, learner_a_headers):
    no_token = client.get("/auth/me")
    assert no_token.status_code == 401

    bad_token = client.get("/auth/me", headers={"Authorization": "Bearer invalid.token.here"})
    assert bad_token.status_code == 401

    valid = client.get("/auth/me", headers=learner_a_headers)
    assert valid.status_code == 200
    assert valid.json()["email"] == "learner_a@test.com"


def test_users_list_admin_only(client, admin_headers, learner_a_headers):
    learner_resp = client.get("/users/", headers=learner_a_headers)
    assert learner_resp.status_code == 403

    admin_resp = client.get("/users/", headers=admin_headers)
    assert admin_resp.status_code == 200
    assert isinstance(admin_resp.json(), list)
