"""Fernet symmetric encryption for OAuth tokens stored at rest.

Derives a stable 32-byte key from SECRET_KEY via SHA-256 so no extra
ENCRYPTION_KEY environment variable is required.
"""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken


def _fernet() -> Fernet:
    from app.config.settings import settings  # lazy import avoids circular dep

    raw = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(raw))


def encrypt_token(plaintext: str) -> str:
    """Encrypt *plaintext* for DB storage; returns a URL-safe string."""
    return _fernet().encrypt(plaintext.encode()).decode()


def decrypt_token(ciphertext: str) -> str:
    """Decrypt a previously encrypted token.

    Raises ``ValueError`` when the ciphertext is invalid or tampered with.
    """
    try:
        return _fernet().decrypt(ciphertext.encode()).decode()
    except (InvalidToken, Exception) as exc:
        raise ValueError(
            "Token decryption failed — possibly tampered or wrong key."
        ) from exc
