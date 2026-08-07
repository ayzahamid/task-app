from uuid6 import uuid7


def new_id():
    """Time ordered UUID.

    Rows written close together land close together in the index, and sorting
    by id gives chronological order, which is what keyset pagination needs.
    """
    return uuid7()
