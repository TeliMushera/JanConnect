import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

ENCRYPTED_PREFIX = "enc:v1:"


def _cipher() -> Fernet:
    if not settings.CHANNEL_ENCRYPTION_KEY:
        raise RuntimeError(
            "CHANNEL_ENCRYPTION_KEY must be configured before storing channel credentials."
        )
    digest = hashlib.sha256(settings.CHANNEL_ENCRYPTION_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_config(config: dict, secret_fields: set[str]) -> dict:
    protected = dict(config)
    for field in secret_fields:
        value = protected.get(field)
        if not value or str(value).startswith(ENCRYPTED_PREFIX):
            continue
        token = _cipher().encrypt(str(value).encode()).decode()
        protected[field] = ENCRYPTED_PREFIX + token
    return protected


def decrypt_config(config: dict, secret_fields: set[str]) -> dict:
    decrypted = dict(config)
    cipher = None
    for field in secret_fields:
        value = decrypted.get(field)
        if not isinstance(value, str) or not value.startswith(ENCRYPTED_PREFIX):
            continue
        if cipher is None:
            cipher = _cipher()
        try:
            decrypted[field] = cipher.decrypt(
                value[len(ENCRYPTED_PREFIX):].encode()
            ).decode()
        except InvalidToken as exc:
            raise RuntimeError(
                "Unable to decrypt a channel credential; verify CHANNEL_ENCRYPTION_KEY."
            ) from exc
    return decrypted
