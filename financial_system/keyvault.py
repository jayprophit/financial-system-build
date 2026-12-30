"""Provider API-key vault with versioned rotation.

At-rest protection uses stdlib primitives only: a SHA-256 counter-mode keystream
plus HMAC-SHA256 authentication (encrypt-then-MAC), keyed from the master secret
in env FIN_MASTER_KEY (base64, >= 16 bytes). This is a pragmatic stdlib
construction, not an audited cipher suite - in production back it with a KMS/HSM.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets

from .store_audit import ApiError, audit, iso_now


def _master() -> bytes:
    raw = os.environ.get("FIN_MASTER_KEY", "")
    if not raw:
        raise ApiError(503, "vault_not_configured", "set FIN_MASTER_KEY (base64, >=16 bytes) to use the provider key vault")
    try:
        key = base64.b64decode(raw)
    except Exception as exc:  # noqa: BLE001
        raise ApiError(500, "vault_bad_key", "FIN_MASTER_KEY is not valid base64") from exc
    if len(key) < 16:
        raise ApiError(500, "vault_bad_key", "FIN_MASTER_KEY must decode to at least 16 bytes")
    return key


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = b""
    counter = 0
    while len(out) < length:
        out += hashlib.sha256(key + nonce + counter.to_bytes(8, "big")).digest()
        counter += 1
    return out[:length]


def _subkeys(master: bytes):
    return hashlib.sha256(b"enc" + master).digest(), hashlib.sha256(b"mac" + master).digest()


def encrypt_secret(plaintext: str, master: bytes | None = None):
    master = master or _master()
    enc, mac = _subkeys(master)
    nonce = secrets.token_bytes(16)
    data = plaintext.encode("utf-8")
    ct = bytes(a ^ b for a, b in zip(data, _keystream(enc, nonce, len(data))))
    tag = hmac.new(mac, nonce + ct, hashlib.sha256).hexdigest()
    return base64.b64encode(ct).decode(), base64.b64encode(nonce).decode(), tag


def decrypt_secret(cipher_b64: str, nonce_b64: str, tag: str, master: bytes | None = None) -> str:
    master = master or _master()
    enc, mac = _subkeys(master)
    ct = base64.b64decode(cipher_b64)
    nonce = base64.b64decode(nonce_b64)
    expect = hmac.new(mac, nonce + ct, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expect, tag):
        raise ApiError(500, "vault_tampered", "vault entry failed authentication")
    data = bytes(a ^ b for a, b in zip(ct, _keystream(enc, nonce, len(ct))))
    return data.decode("utf-8")


def store_key(conn, session: dict, provider: str, api_key: str, api_secret: str | None = None) -> dict:
    if not session or session.get("role") != "admin":
        raise ApiError(403, "admin_required", "only an administrator may manage provider keys")
    provider = str(provider or "").strip().lower()[:40]
    if not provider or not api_key:
        raise ApiError(422, "invalid_key", "provider and api_key are required")
    payload = api_key + ("\n" + api_secret if api_secret else "")
    c, n, t = encrypt_secret(payload)
    prev = conn.execute("SELECT COALESCE(MAX(version),0) AS v FROM provider_keys WHERE provider = ?", (provider,)).fetchone()["v"] or 0
    conn.execute("UPDATE provider_keys SET active = 0 WHERE provider = ?", (provider,))
    conn.execute("INSERT INTO provider_keys(provider, version, ciphertext, nonce, tag, active, rotated_at, created_by) VALUES (?,?,?,?,?,1,?,?)",
                 (provider, prev + 1, c, n, t, iso_now(), session["email"]))
    audit(conn, session["email"], "vault.key_stored", {"provider": provider, "version": prev + 1})
    return {"provider": provider, "version": prev + 1, "active": True}


def list_keys(conn, session: dict) -> list:
    if not session or session.get("role") != "admin":
        raise ApiError(403, "admin_required", "only an administrator may list provider keys")
    return [{"provider": r["provider"], "version": r["version"], "active": bool(r["active"]), "rotated_at": r["rotated_at"]}
            for r in conn.execute("SELECT provider, version, active, rotated_at FROM provider_keys ORDER BY provider, version")]


def get_active_key(conn, provider: str) -> str:
    row = conn.execute("SELECT * FROM provider_keys WHERE provider = ? AND active = 1 ORDER BY version DESC LIMIT 1",
                       (provider.lower(),)).fetchone()
    if not row:
        env_key = os.environ.get("FIN_%s_API_KEY" % provider.upper())
        env_secret = os.environ.get("FIN_%s_API_SECRET" % provider.upper())
        if env_key:
            return env_key + ("\n" + env_secret if env_secret else "")
        raise ApiError(404, "provider_key_missing", f"no active vault key or env credentials for provider '{provider}'")
    return decrypt_secret(row["ciphertext"], row["nonce"], row["tag"])


def rotate_key(conn, session: dict, provider: str, api_key: str, api_secret: str | None = None) -> dict:
    return store_key(conn, session, provider, api_key, api_secret)
