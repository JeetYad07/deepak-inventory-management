from fastapi.testclient import TestClient
from app.models.user import User


def test_health_check(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_swagger_docs(client: TestClient):
    response = client.get("/docs")
    assert response.status_code == 200
    assert "Swagger UI" in response.text

    openapi_res = client.get("/api/v1/openapi.json")
    assert openapi_res.status_code == 200
    schema = openapi_res.json()
    assert schema["info"]["title"] == "Manufacturing Production & Worker Management System"


def test_login_success(client: TestClient, test_owner: User):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": test_owner.email, "password": "SecretPassword123!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == test_owner.email
    assert data["user"]["role"] == "OWNER"


def test_login_invalid_password(client: TestClient, test_owner: User):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": test_owner.email, "password": "IncorrectPassword"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_login_unknown_user(client: TestClient):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "AnyPassword"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_get_me_authenticated(client: TestClient, owner_headers: dict, test_owner: User):
    response = client.get("/api/v1/auth/me", headers=owner_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(test_owner.id)
    assert data["email"] == test_owner.email
    assert data["role"] == "OWNER"


def test_get_me_unauthorized(client: TestClient):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_owner_can_register_user(client: TestClient, owner_headers: dict):
    response = client.post(
        "/api/v1/auth/register",
        headers=owner_headers,
        json={
            "email": "new_supervisor@example.com",
            "full_name": "New Supervisor",
            "password": "StrongPassword123!",
            "role": "SUPERVISOR",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "new_supervisor@example.com"
    assert data["role"] == "SUPERVISOR"


def test_supervisor_cannot_register_user(client: TestClient, supervisor_headers: dict):
    response = client.post(
        "/api/v1/auth/register",
        headers=supervisor_headers,
        json={
            "email": "another@example.com",
            "full_name": "Another User",
            "password": "StrongPassword123!",
            "role": "SUPERVISOR",
        },
    )
    assert response.status_code == 403
