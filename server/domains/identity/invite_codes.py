import re
import secrets

# No I, O, 0 or 1, so a code read out loud does not come back wrong.
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
SUFFIX_LENGTH = 6


def make_code(slug: str) -> str:
    """Build a code like ACME-K7P2XM.

    The prefix tells someone which organisation they are joining before they
    type it. The six random characters are what make it hard to guess.
    """
    prefix = re.sub(r"[^A-Z0-9]", "", slug.upper())[:4] or "TEAM"
    suffix = "".join(secrets.choice(ALPHABET) for _ in range(SUFFIX_LENGTH))
    return f"{prefix}-{suffix}"


def normalise_code(raw: str) -> str:
    return re.sub(r"\s+", "", raw).upper()
