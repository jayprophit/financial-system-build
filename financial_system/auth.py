"""Authentication: password hashing (PBKDF2-SHA256), hashed bearer tokens, roles."""

from __future__ import annotations

import base64
import datetime as _dt
import hashlib
import hmac
import secrets
import struct
import threading
import time
from typing import Optional

from .store_audit import ApiError, audit, iso_now

ROLES = ("viewer", "trader", "admin")
ROLE_RANK = {"viewer": 1, "trader": 2, "admin": 3}
TOKEN_TTL_HOURS = 12
PBKDF2_ROUNDS = 120_000

_login_attempts = {}
_login_lock = threading.Lock()
LOGIN_WINDOW_S = 300
LOGIN_MAX = 10


def hash_password(password: str, salt: Optional[str] = None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ROUNDS)
    return digest.hex(), salt


def create_user(conn, email: str, password: str, role: str = "viewer", actor: str = "system") -> dict:
    email = (email or "").strip().lower()
    if "@" not in email or len(email) > 200:
        raise ApiError(422, "invalid_email", "a valid email address is required")
    if len(password or "") < 8:
        raise ApiError(422, "weak_password", "password must be at least 8 characters")
    if role not in ROLES:
        raise ApiError(422, "invalid_role", "role must be viewer, trader or admin")
    pw_hash, salt = hash_password(password)
    try:
        cur = conn.execute(
            "INSERT INTO users(email, password_hash, salt, role, created_at) VALUES (?,?,?,?,?)",
            (email, pw_hash, salt, role, iso_now()),
        )
    except Exception as exc:  # sqlite IntegrityError -> duplicate
        raise ApiError(409, "email_exists", "a user with that email already exists") from exc
    uid = int(cur.lastrowid)
    audit(conn, actor, "auth.user_created", {"user_id": uid, "email": email, "role": role})
    return {"id": uid, "email": email, "role": role}


def _check_rate(ip: str) -> None:
    now = time.time()
    with _login_lock:
        window = [t for t in _login_attempts.get(ip, []) if now - t < LOGIN_WINDOW_S]
        if len(window) >= LOGIN_MAX:
            raise ApiError(429, "rate_limited", "too many login attempts; try again later")
        window.append(now)
        _login_attempts[ip] = window


# ---------------------------------------------------------------- TOTP (RFC 6238)
TOTP_PERIOD = 30
TOTP_DIGITS = 6


def totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _totp_at(secret_b32: str, counter: int) -> str:
    padded = secret_b32 + "=" * ((8 - len(secret_b32) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % (10 ** TOTP_DIGITS)
    return str(code).zfill(TOTP_DIGITS)


def totp_code(secret_b32: str, at: Optional[float] = None) -> str:
    return _totp_at(secret_b32, int((at if at is not None else time.time()) // TOTP_PERIOD))


def verify_totp(secret_b32: str, code: str, window: int = 1, at: Optional[float] = None) -> bool:
    if not secret_b32 or not code:
        return False
    code = str(code).strip()
    if len(code) != TOTP_DIGITS or not code.isdigit():
        return False
    counter = int((at if at is not None else time.time()) // TOTP_PERIOD)
    for delta in range(-window, window + 1):
        if hmac.compare_digest(_totp_at(secret_b32, counter + delta), code):
            return True
    return False


def mfa_enroll(conn, session: dict) -> dict:
    row = conn.execute("SELECT * FROM users WHERE id = ?", (session["id"],)).fetchone()
    if row["totp_enabled"]:
        raise ApiError(409, "mfa_already_enabled", "MFA is already enabled for this account")
    secret = totp_secret()
    conn.execute("UPDATE users SET totp_secret = ?, totp_enabled = 0 WHERE id = ?", (secret, session["id"]))
    audit(conn, session["email"], "auth.mfa_enrolled", {"user_id": session["id"], "activated": False})
    uri = f"otpauth://totp/FinancialSystem:{session['email']}?secret={secret}&issuer=FinancialSystem&digits={TOTP_DIGITS}&period={TOTP_PERIOD}"
    return {"secret": secret, "otpauth_uri": uri, "note": "not active until /auth/mfa/activate is called with a valid code"}


def mfa_activate(conn, session: dict, code: str) -> dict:
    row = conn.execute("SELECT * FROM users WHERE id = ?", (session["id"],)).fetchone()
    if not row["totp_secret"]:
        raise ApiError(409, "mfa_not_enrolled", "call /auth/mfa/enroll first")
    if not verify_totp(row["totp_secret"], code):
        raise ApiError(401, "invalid_totp", "the verification code is not valid")
    conn.execute("UPDATE users SET totp_enabled = 1 WHERE id = ?", (session["id"],))
    audit(conn, session["email"], "auth.mfa_activated", {"user_id": session["id"]})
    return {"mfa_enabled": True}


def mfa_disable(conn, session: dict, code: str) -> dict:
    row = conn.execute("SELECT * FROM users WHERE id = ?", (session["id"],)).fetchone()
    if row["totp_enabled"] and not verify_totp(row["totp_secret"], code):
        raise ApiError(401, "invalid_totp", "the verification code is not valid")
    conn.execute("UPDATE users SET totp_secret = NULL, totp_enabled = 0 WHERE id = ?", (session["id"],))
    audit(conn, session["email"], "auth.mfa_disabled", {"user_id": session["id"]})
    return {"mfa_enabled": False}


def login(conn, email: str, password: str, ip: str = "unknown", totp_code: Optional[str] = None) -> dict:
    _check_rate(ip)
    email = (email or "").strip().lower()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not row:
        audit(conn, email or "unknown", "auth.login_failed", {"reason": "unknown_user", "ip": ip})
        raise ApiError(401, "invalid_credentials", "invalid email or password")
    if row["disabled"]:
        audit(conn, email, "auth.login_failed", {"reason": "account_disabled", "ip": ip})
        raise ApiError(403, "account_disabled", "this account is disabled")
    pw_hash, _ = hash_password(password or "", row["salt"])
    if not hmac.compare_digest(pw_hash, row["password_hash"]):
        audit(conn, email, "auth.login_failed", {"reason": "bad_password", "ip": ip})
        raise ApiError(401, "invalid_credentials", "invalid email or password")
    if row["totp_enabled"]:
        if not totp_code:
            audit(conn, email, "auth.mfa_required", {"ip": ip})
            raise ApiError(401, "mfa_required", "a TOTP verification code is required")
        if not verify_totp(row["totp_secret"], totp_code):
            audit(conn, email, "auth.login_failed", {"reason": "invalid_totp", "ip": ip})
            raise ApiError(401, "invalid_totp", "the verification code is not valid")
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    now = _dt.datetime.now(_dt.timezone.utc)
    expires = (now + _dt.timedelta(hours=TOKEN_TTL_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn.execute(
        "INSERT INTO sessions(token_hash, user_id, created_at, expires_at, revoked) VALUES (?,?,?,?,0)",
        (token_hash, row["id"], iso_now(), expires),
    )
    audit(conn, email, "auth.login", {"user_id": row["id"], "ip": ip})
    return {"token": token, "expires_at": expires, "user": {"id": row["id"], "email": row["email"], "role": row["role"]}}


def authenticate(conn, token: Optional[str]) -> Optional[dict]:
    if not token:
        return None
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    row = conn.execute(
        "SELECT s.*, u.email, u.role, u.disabled FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?",
        (token_hash,),
    ).fetchone()
    if not row or row["revoked"] or row["disabled"]:
        return None
    if row["expires_at"] < iso_now():
        return None
    return {"id": row["user_id"], "email": row["email"], "role": row["role"], "token_hash": token_hash}


def mfa_status(conn, session: dict) -> dict:
    row = conn.execute("SELECT totp_enabled, totp_secret FROM users WHERE id = ?", (session["id"],)).fetchone()
    return {"mfa_enabled": bool(row["totp_enabled"]), "mfa_pending": bool(row["totp_secret"]) and not bool(row["totp_enabled"])}


def logout(conn, session: dict) -> None:
    conn.execute("UPDATE sessions SET revoked = 1 WHERE token_hash = ?", (session["token_hash"],))
    audit(conn, session["email"], "auth.logout", {})


def require(session: Optional[dict], min_role: str) -> dict:
    if not session:
        raise ApiError(401, "unauthenticated", "login required")
    if ROLE_RANK[session["role"]] < ROLE_RANK[min_role]:
        raise ApiError(403, "forbidden", f"role '{session['role']}' cannot perform this action; '{min_role}' required")
    return session


# ------------------------------------------------------------------ user admin
def list_users(conn) -> list:
    return [{"id": r["id"], "email": r["email"], "role": r["role"], "disabled": bool(r["disabled"]),
             "created_at": r["created_at"]}
            for r in conn.execute("SELECT id, email, role, disabled, created_at FROM users ORDER BY id")]


def set_user_role(conn, session: dict, user_id: int, role: str) -> dict:
    if not session or session.get("role") != "admin":
        raise ApiError(403, "admin_required", "only an administrator may change roles")
    if role not in ROLES:
        raise ApiError(422, "invalid_role", "role must be viewer, trader or admin")
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise ApiError(404, "user_not_found", f"user {user_id} does not exist")
    if row["id"] == session["id"] and role != "admin":
        raise ApiError(409, "cannot_demote_self", "an administrator cannot demote their own account")
    conn.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
    audit(conn, session["email"], "auth.role_changed", {"user_id": user_id, "previous": row["role"], "role": role})
    return {"id": user_id, "email": row["email"], "role": role, "disabled": bool(row["disabled"])}


def set_user_disabled(conn, session: dict, user_id: int, disabled: bool) -> dict:
    if not session or session.get("role") != "admin":
        raise ApiError(403, "admin_required", "only an administrator may disable accounts")
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise ApiError(404, "user_not_found", f"user {user_id} does not exist")
    if row["id"] == session["id"] and disabled:
        raise ApiError(409, "cannot_disable_self", "an administrator cannot disable their own account")
    conn.execute("UPDATE users SET disabled = ? WHERE id = ?", (1 if disabled else 0, user_id))
    if disabled:
        conn.execute("UPDATE sessions SET revoked = 1 WHERE user_id = ?", (user_id,))
    audit(conn, session["email"], "auth.user_disabled" if disabled else "auth.user_enabled",
          {"user_id": user_id, "email": row["email"]})
    return {"id": user_id, "email": row["email"], "role": row["role"], "disabled": bool(disabled)}
