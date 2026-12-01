"""
Firebase ID Token Verification Helper.
Verifies Firebase Auth JWTs against Google's public x509 certificates for project
`travel-advisor-42afa` without requiring heavy firebase-admin dependencies.
"""
from __future__ import annotations

import logging
import time
from typing import Any

import requests
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from cryptography.x509 import load_pem_x509_certificate
from jose import jwt

logger = logging.getLogger(__name__)

FIREBASE_PROJECT_ID = "travel-advisor-42afa"
GOOGLE_CERTS_URL = (
    "https://www.googleapis.com/robot/v1/metadata/x509/"
    "securetoken@system.gserviceaccount.com"
)

_cached_certs: dict[str, str] = {}
_certs_expire_at: float = 0.0


def _get_google_public_keys(force_refresh: bool = False) -> dict[str, str]:
    """Fetches and caches Google's x509 certificates mapped by key id (kid)."""
    global _cached_certs, _certs_expire_at

    now = time.time()
    if not force_refresh and _cached_certs and now < _certs_expire_at:
        return _cached_certs

    resp = requests.get(GOOGLE_CERTS_URL, timeout=10)
    resp.raise_for_status()
    certs_json = resp.json()

    pem_keys: dict[str, str] = {}
    for kid, cert_pem in certs_json.items():
        cert = load_pem_x509_certificate(cert_pem.encode("utf-8"))
        pub_pem = cert.public_key().public_bytes(
            encoding=Encoding.PEM,
            format=PublicFormat.SubjectPublicKeyInfo,
        ).decode("utf-8")
        pem_keys[kid] = pub_pem

    # Respect Cache-Control max-age if present, default to 1 hour
    max_age = 3600
    cache_ctrl = resp.headers.get("Cache-Control", "")
    for part in cache_ctrl.split(","):
        part = part.strip()
        if part.startswith("max-age="):
            try:
                max_age = int(part.split("=", 1)[1])
            except ValueError:
                pass

    _cached_certs = pem_keys
    _certs_expire_at = now + max(60, max_age - 30)
    return _cached_certs


def verify_firebase_id_token(id_token: str) -> dict[str, Any]:
    """
    Validates a Firebase ID token signature, issuer, audience, and expiry.
    Returns decoded claims on success; raises ValueError on invalid token.
    """
    if not id_token or not id_token.strip():
        raise ValueError("Missing Firebase ID token.")

    token = id_token.strip()
    try:
        header = jwt.get_unverified_header(token)
    except Exception as exc:
        raise ValueError(f"Malformed Firebase ID token header: {exc}") from exc

    kid = header.get("kid")
    if not kid:
        raise ValueError("Firebase ID token missing key ID (kid).")

    keys = _get_google_public_keys()
    if kid not in keys:
        keys = _get_google_public_keys(force_refresh=True)
    if kid not in keys:
        raise ValueError("Unknown Firebase signing key ID.")

    public_key_pem = keys[kid]
    issuer = f"https://securetoken.google.com/{FIREBASE_PROJECT_ID}"

    try:
        claims = jwt.decode(
            token,
            public_key_pem,
            algorithms=["RS256"],
            audience=FIREBASE_PROJECT_ID,
            issuer=issuer,
            options={"verify_at_hash": False},
        )
    except Exception as exc:
        raise ValueError(f"Invalid Firebase ID token: {exc}") from exc

    if not claims.get("sub"):
        raise ValueError("Firebase token missing subject claim.")

    return claims
