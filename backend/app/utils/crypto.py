"""Crittografia at-rest per dati sensibili (registry, profile_json).

AES-256-GCM con chiave server-side caricata da ENCRYPTION_KEY_BASE64 (.env).
Formato del ciphertext salvato in DB: nonce (12B) + tag (16B) + ciphertext (var).

Se ENCRYPTION_KEY_BASE64 non è configurata, viene generata una chiave on-the-fly
e scritta in un file persistente accanto al DB (storage/data/.encryption_key) per
non perdere accesso ai dati tra restart. In produzione la chiave deve essere
gestita esternamente (KMS, vault).
"""

import base64
import logging
import os
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.settings import settings

logger = logging.getLogger(__name__)

_NONCE_LEN = 12
_KEY_LEN = 32  # AES-256


def _key_file_path() -> Path:
    db_url = settings.database_url
    if db_url.startswith("sqlite"):
        db_path = db_url.split(":///")[-1]
        return Path(db_path).parent / ".encryption_key"
    return Path("./storage/data/.encryption_key")


def _load_or_create_key() -> bytes:
    if settings.encryption_key_base64:
        key = base64.b64decode(settings.encryption_key_base64)
        if len(key) != _KEY_LEN:
            raise ValueError(
                f"ENCRYPTION_KEY_BASE64 must decode to {_KEY_LEN} bytes (got {len(key)})"
            )
        return key

    path = _key_file_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        return base64.b64decode(path.read_text(encoding="utf-8").strip())

    key = AESGCM.generate_key(bit_length=256)
    path.write_text(base64.b64encode(key).decode("ascii"), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except (PermissionError, OSError):
        pass  # Windows può non supportare chmod
    logger.warning(
        "Encryption key auto-generated at %s. In production set ENCRYPTION_KEY_BASE64.",
        path,
    )
    return key


_KEY: bytes | None = None


def _aesgcm() -> AESGCM:
    global _KEY
    if _KEY is None:
        _KEY = _load_or_create_key()
    return AESGCM(_KEY)


def encrypt(plaintext: bytes) -> bytes:
    nonce = os.urandom(_NONCE_LEN)
    ct = _aesgcm().encrypt(nonce, plaintext, associated_data=None)
    return nonce + ct


def decrypt(blob: bytes) -> bytes:
    if len(blob) < _NONCE_LEN + 16:
        raise ValueError("Encrypted blob too short")
    nonce, ct = blob[:_NONCE_LEN], blob[_NONCE_LEN:]
    return _aesgcm().decrypt(nonce, ct, associated_data=None)


def encrypt_str(plaintext: str) -> bytes:
    return encrypt(plaintext.encode("utf-8"))


def decrypt_str(blob: bytes) -> str:
    return decrypt(blob).decode("utf-8")
