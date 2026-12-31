"""
routers/auth.py
----------------
Authentication router and JWT token handling.
Provides:
  - Token issuance (POST /auth/token and POST /api/v1/auth/token)
  - Token creation utility (create_access_token)
  - Security dependency (get_current_user)
  - Environment startup validation (check_jwt_secret)
"""

from __future__ import annotations

import hashlib
import hmac
import httpx
import json
import logging
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import ExpiredSignatureError, JWTError, jwt
from jose.exceptions import JWTClaimsError
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.models import Application, RevokedToken, User
from app.db.session import SessionLocal, get_db

logger = logging.getLogger(__name__)

router = APIRouter()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token", auto_error=False)
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,64}$")
_PBKDF2_ITERATIONS = 200_000


class TokenRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)


class RegisterResponse(BaseModel):
    username: str
    message: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    expires_in: int


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


class GoogleAuthRequest(BaseModel):
    credential: str = Field(..., min_length=10, description="Google Identity Services ID token (JWT)")


def hash_password(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    """Hash password using PBKDF2-HMAC-SHA256 with a random salt."""
    used_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        used_salt.encode("utf-8"),
        _PBKDF2_ITERATIONS,
    ).hex()
    return digest, used_salt


def verify_password(password: str, salt: str, expected_hash: str) -> bool:
    """Constant-time verification of a password against stored PBKDF2 hash."""
    if not password or not salt or not expected_hash:
        return False
    actual_hash, _ = hash_password(password, salt=salt)
    return hmac.compare_digest(actual_hash, expected_hash)


def _authenticate_from_env(username: str, password: str) -> bool:
    """Optional env-configured user store (`AUTH_USERS_JSON`), never hardcoded."""
    raw = os.getenv("AUTH_USERS_JSON", "").strip()
    if not raw:
        return False
    try:
        users_map = json.loads(raw)
        if isinstance(users_map, dict) and username in users_map:
            stored = str(users_map[username])
            return hmac.compare_digest(password, stored)
    except Exception:
        return False
    return False


def _is_dev_or_test() -> bool:
    """Return True only when explicitly in dev/test AND DEV_MODE is not set to false."""
    env = os.getenv("ENV", "dev").lower()
    dev_mode = os.getenv("DEV_MODE", "").lower()
    if dev_mode in ("false", "0", "no"):
        return False
    return env in ("dev", "test")


def _allow_anonymous_access() -> bool:
    """
    Allow optional sign-in (guest workspace) when explicitly enabled via
    ALLOW_ANONYMOUS_ACCESS=true, or in local ENV=dev mode by default.
    Remains strictly OFF in ENV=test and ENV=production unless opted in.
    """
    flag = os.getenv("ALLOW_ANONYMOUS_ACCESS", "").strip().lower()
    if flag in ("true", "1", "yes"):
        return True
    if flag in ("false", "0", "no"):
        return False
    if os.getenv("PYTEST_CURRENT_TEST"):
        return False
    return os.getenv("ENV", "dev").lower() == "dev" and os.getenv("DEV_MODE", "").lower() not in ("false", "0", "no")


def get_jwt_config() -> tuple[str, str, int]:
    """Retrieve secret, algorithm, and expiry minutes from env."""
    secret = (
        os.getenv("JWT_SECRET")
        or os.getenv("JWT_SECRET_KEY")
        or os.getenv("SECRET_KEY")
        or "change-me-in-production"
    )
    algorithm = (os.getenv("JWT_ALGORITHM") or os.getenv("ALGORITHM") or "HS256").upper()
    if algorithm not in ("HS256", "HS384", "HS512"):
        algorithm = "HS256"
    expire_minutes = int(os.getenv("JWT_EXPIRE_MINUTES") or os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES") or 60)
    return secret, algorithm, expire_minutes


def check_jwt_secret() -> None:
    """Fail startup in non-dev environments if JWT_SECRET is the default."""
    secret, _, _ = get_jwt_config()
    if not _is_dev_or_test() and secret in ("change-me-in-production", "secret", "", None):
        raise RuntimeError("Production environment requires a secure non-default JWT_SECRET!")


def create_access_token(
    data: dict[str, Any],
    expires_delta: Optional[timedelta] = None,
    algorithm: Optional[str] = None,
    secret_key: Optional[str] = None,
) -> str:
    """Create a signed JWT access token."""
    default_secret, default_alg, default_exp = get_jwt_config()
    secret = secret_key or default_secret
    alg = algorithm or default_alg

    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=default_exp)

    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, secret, algorithm=alg)


def create_refresh_token(data: dict[str, Any], days: int = 7) -> str:
    """Create a signed JWT refresh token (`token_type='refresh'`)."""
    to_encode = {**data, "token_type": "refresh"}
    return create_access_token(to_encode, expires_delta=timedelta(days=days))


def _token_hash(tok: str) -> str:
    return hashlib.sha256(tok.encode("utf-8")).hexdigest()


def _is_token_revoked(tok: str) -> bool:
    db_chk = SessionLocal()
    try:
        return db_chk.query(RevokedToken).filter_by(token_hash=_token_hash(tok)).first() is not None
    except Exception:
        return False
    finally:
        db_chk.close()


def _revoke_token_str(tok: str, username: Optional[str] = None) -> None:
    if not tok:
        return
    th = _token_hash(tok)
    db_chk = SessionLocal()
    try:
        if not db_chk.query(RevokedToken).filter_by(token_hash=th).first():
            db_chk.add(RevokedToken(token_hash=th, username=username))
            db_chk.commit()
    finally:
        db_chk.close()


def get_current_user(
    request: Request,
    token: Optional[str] = Depends(oauth2_scheme),
) -> dict[str, Any]:
    """
    Validates the JWT token from the Authorization header.
    Also accepts a 'token' query parameter for GET file download endpoints.
    Gates legacy X-Token bypass strictly behind ENV in ('dev', 'test').
    """
    env = os.getenv("ENV", "dev").lower()

    # 1. Dev-only X-Token bypass check
    x_token = request.headers.get("X-Token")
    if x_token:
        if _is_dev_or_test():
            logger.warning(
                "[SECURITY WARNING] Bypassing JWT auth via X-Token in dev/test mode. Never allow this in production!"
            )
            return {"sub": "dev-user", "username": "dev-user", "auth_method": "x-token-dev-bypass"}
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="X-Token bypass header is forbidden in non-dev environments",
                headers={"WWW-Authenticate": "Bearer"},
            )

    # 2. Extract Bearer token from header, oauth2_scheme, or GET media/download query param
    if not token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.lower().startswith("bearer "):
            token = auth_header.split(" ", 1)[1].strip()

    if not token and request.method == "GET":
        path_lower = request.url.path.lower()
        if any(seg in path_lower for seg in ("/download/", "/manifest/", "/preview/", "/screenshot/")):
            token = request.query_params.get("token")

    if not token:
        if _allow_anonymous_access():
            return {"sub": "guest-user", "username": "guest-user", "auth_method": "guest-optional"}
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 3. Validate token signature and claims
    if _is_token_revoked(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked (logged out)",
            headers={"WWW-Authenticate": "Bearer"},
        )
    secret, algorithm, _ = get_jwt_config()
    try:
        payload = jwt.decode(token, secret, algorithms=[algorithm])
        if payload.get("token_type") == "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token cannot be used as access token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        username: Optional[str] = payload.get("sub") or payload.get("username")
        if not username:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: missing subject claim",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return {"sub": username, "username": username, "payload": payload}
    except ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except JWTClaimsError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token claims: {e}",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not validate credentials: {e}",
            headers={"WWW-Authenticate": "Bearer"},
        )


def verify_session_access(
    db: Session,
    session_id: str,
    current_user: dict[str, Any],
) -> Optional[Application]:
    """Ensure the caller owns the requested session if an Application record exists."""
    app_record = db.query(Application).filter_by(session_id=session_id).first()
    if app_record and app_record.owner_username:
        caller = current_user.get("username")
        if app_record.owner_username != caller:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: session belongs to another user.",
            )
    return app_record


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register_user(req: RegisterRequest, db: Session = Depends(get_db)) -> RegisterResponse:
    """Register a new user with salted PBKDF2 password hashing."""
    username = req.username.strip()
    if username.lower() in ("dev-user", "guest-user", "admin", "root", "system"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This username is reserved and cannot be registered.",
        )
    if not _USERNAME_RE.match(username):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username must be 3-64 alphanumeric characters (._- allowed).",
        )
    existing = db.query(User).filter_by(username=username).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already registered.",
        )

    pw_hash, salt = hash_password(req.password)
    user = User(username=username, password_hash=pw_hash, salt=salt, is_active=True)
    db.add(user)
    db.commit()
    return RegisterResponse(username=username, message="User registered successfully.")


@router.post("/token", response_model=TokenResponse)
async def login_for_access_token(
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """
    Verify username and password and issue a signed JWT token.
    Accepts either JSON payload (username/password) or OAuth2 form data.
    """
    username = ""
    password = ""
    content_type = request.headers.get("content-type", "")

    if "application/json" in content_type:
        try:
            body = await request.json()
            username = str(body.get("username") or "").strip()
            password = str(body.get("password") or "")
        except Exception:
            pass
    elif "application/x-www-form-urlencoded" in content_type:
        try:
            form = await request.form()
            username = str(form.get("username") or "").strip()
            password = str(form.get("password") or "")
        except Exception:
            pass

    if not username or not password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    authenticated = False
    user = db.query(User).filter_by(username=username, is_active=True).first()
    if user and verify_password(password, user.salt, user.password_hash):
        authenticated = True
    elif _authenticate_from_env(username, password):
        authenticated = True

    if not authenticated:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    _, _, expire_minutes = get_jwt_config()
    token = create_access_token(
        data={"sub": username, "username": username},
        expires_delta=timedelta(minutes=expire_minutes),
    )
    refresh_tok = create_refresh_token({"sub": username, "username": username})
    return TokenResponse(
        access_token=token,
        refresh_token=refresh_tok,
        token_type="bearer",
        expires_in=expire_minutes * 60,
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_access_token(req: RefreshRequest) -> TokenResponse:
    """Issue a new access token from a valid, non-revoked refresh token."""
    if _is_token_revoked(req.refresh_token):
        raise HTTPException(status_code=401, detail="Refresh token has been revoked")
    secret, algorithm, expire_minutes = get_jwt_config()
    try:
        payload = jwt.decode(req.refresh_token, secret, algorithms=[algorithm])
        if payload.get("token_type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid refresh token type")
        username = payload.get("sub") or payload.get("username")
        if not username:
            raise HTTPException(status_code=401, detail="Invalid refresh token claims")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    new_access = create_access_token(
        data={"sub": username, "username": username},
        expires_delta=timedelta(minutes=expire_minutes),
    )
    return TokenResponse(
        access_token=new_access,
        refresh_token=req.refresh_token,
        token_type="bearer",
        expires_in=expire_minutes * 60,
    )


@router.post("/logout")
def logout_user(
    request: Request,
    body: Optional[LogoutRequest] = None,
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Revoke current access token (and optional refresh token) server-side."""
    uname = current_user.get("username")
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        _revoke_token_str(auth_header.split(" ", 1)[1].strip(), username=uname)
    if body and body.refresh_token:
        _revoke_token_str(body.refresh_token, username=uname)
    return {"message": "Logged out successfully", "username": uname}


@router.get("/me")
def get_my_profile(
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Return authenticated user's profile and application count."""
    uname = current_user.get("username")
    user = db.query(User).filter_by(username=uname).first()
    app_count = db.query(Application).filter_by(owner_username=uname).count()
    return {
        "username": uname,
        "is_active": bool(user.is_active) if user else True,
        "created_at": user.created_at.isoformat() if user and user.created_at else None,
        "application_count": app_count,
    }


def _get_google_client_id() -> str:
    return (os.getenv("GOOGLE_CLIENT_ID") or os.getenv("VITE_GOOGLE_CLIENT_ID") or "").strip()


def _verify_google_id_token(id_token: str, expected_client_id: str) -> dict[str, Any]:
    """
    Verify a Google Identity Services ID token against Google's tokeninfo endpoint.
    Checks HTTP 200, audience match, issuer, and email_verified=true.
    """
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": id_token},
            )
    except Exception as exc:
        logger.warning("Google tokeninfo request failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to reach Google token verification service. Please try again.",
        )

    if resp.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Google ID token",
        )

    claims = resp.json()
    aud = str(claims.get("aud") or "")
    iss = str(claims.get("iss") or "")
    email = str(claims.get("email") or "").strip().lower()
    email_verified = str(claims.get("email_verified") or "").lower() in ("true", "1")

    if not aud or not hmac.compare_digest(aud, expected_client_id):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google token audience mismatch",
        )
    if iss not in ("https://accounts.google.com", "accounts.google.com"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google token issuer",
        )
    if not email or not email_verified:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google account email is missing or not verified",
        )
    return claims


@router.get("/google/config")
def get_google_auth_config() -> dict[str, Any]:
    """Expose public Google OAuth Client ID (never secrets) for frontend sign-in button."""
    client_id = _get_google_client_id()
    return {
        "enabled": bool(client_id),
        "client_id": client_id or None,
    }


@router.post("/google", response_model=TokenResponse)
def login_with_google(
    req: GoogleAuthRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """
    Verify a Google ID token server-side, create/lookup the local user account,
    and issue application JWT access + refresh tokens.
    """
    client_id = _get_google_client_id()
    if not client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google Auth is not configured on this server. Set GOOGLE_CLIENT_ID in backend/.env.",
        )

    claims = _verify_google_id_token(req.credential, client_id)
    email = str(claims["email"]).strip().lower()
    # Map email safely into username format allowed by the DB (<= 128 chars)
    username = email[:128]

    user = db.query(User).filter_by(username=username).first()
    if not user:
        random_pw = secrets.token_urlsafe(32)
        pw_hash, salt = hash_password(random_pw)
        user = User(username=username, password_hash=pw_hash, salt=salt, is_active=True)
        db.add(user)
        db.commit()
    elif not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled")

    _, _, expire_minutes = get_jwt_config()
    access_tok = create_access_token(
        data={"sub": username, "username": username, "auth_provider": "google"},
        expires_delta=timedelta(minutes=expire_minutes),
    )
    refresh_tok = create_refresh_token({"sub": username, "username": username, "auth_provider": "google"})
    return TokenResponse(
        access_token=access_tok,
        refresh_token=refresh_tok,
        token_type="bearer",
        expires_in=expire_minutes * 60,
    )
