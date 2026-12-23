"""
tests/routers/test_auth.py
--------------------------
Comprehensive tests for JWT authentication:
- Token issuance (POST /api/v1/auth/token)
- Valid token access to protected routes
- Missing token returns 401
- Expired token returns 401
- Tampered token returns 401
- Wrong algorithm token returns 401
- Startup validation in non-dev environment
- X-Token dev bypass in ENV=dev vs rejection in ENV=prod
"""

import os
from datetime import timedelta
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from jose import jwt

from app.main import app
from app.routers.auth import check_jwt_secret, create_access_token

client = TestClient(app)


def test_token_issuance():
    """Verify user registration + password verification + token issuance."""
    import uuid
    uname = f"alice_{uuid.uuid4().hex[:8]}"
    reg = client.post("/api/v1/auth/register", json={"username": uname, "password": "secretpassword"})
    assert reg.status_code == 201

    bad = client.post("/api/v1/auth/token", json={"username": uname, "password": "wrongpassword"})
    assert bad.status_code == 401

    response = client.post("/api/v1/auth/token", json={"username": uname, "password": "secretpassword"})
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["expires_in"] > 0


def test_protected_route_missing_token_returns_401():
    """Verify missing authorization header returns 401."""
    response = client.post("/api/v1/process/run", json={"session_id": "dummy"})
    assert response.status_code == 401
    assert "Missing authentication credentials" in response.json()["detail"]


def test_protected_route_valid_token_allowed():
    """Verify valid JWT token allows access."""
    token = create_access_token(data={"sub": "test_user"})
    response = client.post(
        "/api/v1/process/run",
        json={"session_id": "dummy-session-not-found", "stub_mode": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    # Token was accepted, route execution proceeded
    assert response.status_code == 200


def test_protected_route_expired_token_returns_401():
    """Verify expired token returns 401."""
    expired_token = create_access_token(
        data={"sub": "test_user"},
        expires_delta=timedelta(seconds=-10),
    )
    response = client.post(
        "/api/v1/process/run",
        json={"session_id": "dummy"},
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401
    assert "expired" in response.json()["detail"].lower()


def test_protected_route_tampered_token_returns_401():
    """Verify tampered token signature returns 401."""
    valid_token = create_access_token(data={"sub": "test_user"})
    # Tamper with the payload part
    parts = valid_token.split(".")
    tampered_token = f"{parts[0]}.eyJhZG1pbiI6IHRydWV9.{parts[2]}"

    response = client.post(
        "/api/v1/process/run",
        json={"session_id": "dummy"},
        headers={"Authorization": f"Bearer {tampered_token}"},
    )
    assert response.status_code == 401


def test_protected_route_wrong_algorithm_returns_401():
    """Verify token signed with an unsupported / wrong algorithm returns 401."""
    secret = os.getenv("JWT_SECRET") or os.getenv("SECRET_KEY") or "change-me-in-production"
    # Create token with "none" or different algo
    wrong_alg_token = jwt.encode({"sub": "test_user"}, "secret", algorithm="HS512")

    response = client.post(
        "/api/v1/process/run",
        json={"session_id": "dummy"},
        headers={"Authorization": f"Bearer {wrong_alg_token}"},
    )
    assert response.status_code == 401


def test_xtoken_dev_bypass_in_dev_env():
    """In ENV=dev, X-Token allows bypass with warning."""
    with patch.dict(os.environ, {"ENV": "dev"}):
        response = client.post(
            "/api/v1/process/run",
            json={"session_id": "dummy", "stub_mode": True},
            headers={"X-Token": "dev-token"},
        )
        assert response.status_code == 200


def test_xtoken_dev_bypass_rejected_in_prod():
    """In ENV=prod, X-Token header is strictly rejected with 401."""
    with patch.dict(os.environ, {"ENV": "prod"}):
        response = client.post(
            "/api/v1/process/run",
            json={"session_id": "dummy"},
            headers={"X-Token": "dev-token"},
        )
        assert response.status_code == 401
        assert "forbidden in non-dev" in response.json()["detail"].lower()


def test_check_jwt_secret_fails_in_production():
    """Startup check must fail if JWT_SECRET is default in production."""
    with patch.dict(os.environ, {"ENV": "production", "JWT_SECRET": "change-me-in-production"}):
        with pytest.raises(RuntimeError) as exc_info:
            check_jwt_secret()
        assert "Production environment requires a secure" in str(exc_info.value)
