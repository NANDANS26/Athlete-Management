"""
Athlete Management Platform - Integration Token Cryptography
Provides authenticated encryption at rest for external OAuth access and refresh tokens.
Uses Fernet (AES-128-CBC + HMAC-SHA256 authenticated encryption).
"""

import base64
import hashlib
from typing import Optional
from cryptography.fernet import Fernet
from backend.app.core.config import settings


def _get_fernet() -> Fernet:
    """
    Derive a 32-byte URL-safe base64 key from configured integration encryption key
    or fall back to the platform SECRET_KEY.
    """
    secret = settings.INTEGRATION_TOKEN_ENCRYPTION_KEY or settings.SECRET_KEY
    # Hash to standard 32 bytes and base64-encode for Fernet compatibility
    derived_key = base64.urlsafe_b64encode(hashlib.sha256(secret.encode("utf-8")).digest())
    return Fernet(derived_key)


def encrypt_token(raw_token: Optional[str]) -> Optional[str]:
    """Encrypt a plaintext OAuth token for database persistence."""
    if not raw_token:
        return None
    fernet = _get_fernet()
    encrypted_bytes = fernet.encrypt(raw_token.encode("utf-8"))
    return encrypted_bytes.decode("utf-8")


def decrypt_token(encrypted_token: Optional[str]) -> Optional[str]:
    """Decrypt an encrypted OAuth token from the database."""
    if not encrypted_token:
        return None
    try:
        fernet = _get_fernet()
        decrypted_bytes = fernet.decrypt(encrypted_token.encode("utf-8"))
        return decrypted_bytes.decode("utf-8")
    except Exception:
        return None
