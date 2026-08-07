import hashlib
import secrets

TOKEN_BYTES = 32


def new_token() -> str:
    """A long random string, only ever seen by the person it was emailed to."""
    return secrets.token_urlsafe(TOKEN_BYTES)


def hash_token(token: str) -> str:
    """What gets stored.

    Unlike an invite code, which is short so it can be read out, a reset token
    is secret. Keeping only the hash means a copy of the database does not hand
    somebody a working link into every account.
    """
    return hashlib.sha256(token.encode()).hexdigest()
