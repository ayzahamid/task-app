import re

# @kate, @kate.ellis, @kate-e. Stops at whitespace or punctuation that is not
# part of an address, so "@kate," and "@kate." at the end of a sentence work.
PATTERN = re.compile(r"@([A-Za-z0-9][A-Za-z0-9._-]*[A-Za-z0-9]|[A-Za-z0-9])")


def handle_for(member) -> str:
    """What somebody is called in a comment.

    The part of their address before the @, which is short, already unique in
    almost every organisation, and something they will recognise as theirs.
    """
    return member.user.email.split("@")[0].lower().rstrip(".-_")


def unique_handles(among) -> dict:
    """The handle each person answers to, keyed by member id.

    Anybody sharing a handle with somebody else is left out, because a comment
    naming them resolves to nobody. Offering the name anyway would be a lie the
    composer tells once and the reader finds out about later.
    """
    by_handle: dict[str, list] = {}
    for member in among:
        by_handle.setdefault(handle_for(member), []).append(member)

    return {people[0].pk: handle for handle, people in by_handle.items() if len(people) == 1}


def find_mentions(body: str, among) -> list:
    """Everybody the text names, resolved against the people it could mean.

    The body is the only source of truth. A client that sent a list of ids
    alongside could drift from what the text says after an edit, and then the
    two disagree about who was named.

    A handle shared by two people names nobody. Guessing which of them was
    meant would send somebody a notification about work they cannot see.
    """
    wanted = {match.group(1).lower() for match in PATTERN.finditer(body)}
    if not wanted:
        return []

    among = list(among)
    handles = unique_handles(among)
    return [member for member in among if handles.get(member.pk) in wanted]
