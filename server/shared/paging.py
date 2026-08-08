from dataclasses import dataclass

DEFAULT_LIMIT = 50
MAX_LIMIT = 200


@dataclass(frozen=True)
class Window:
    """How much of a list the caller asked for, after being talked down to something sane."""

    limit: int
    offset: int

    @property
    def stop(self) -> int:
        return self.offset + self.limit


def window(limit: int | None, offset: int | None) -> Window:
    """Clamp what arrived on the query string.

    Anything is allowed to ask; nothing is allowed to ask for everything. A
    limit of zero or less would return an empty page forever, and a negative
    offset slices from the wrong end in Python and raises in SQL.
    """
    size = DEFAULT_LIMIT if not limit or limit < 1 else min(limit, MAX_LIMIT)
    return Window(limit=size, offset=max(offset or 0, 0))


@dataclass(frozen=True)
class Page:
    items: list
    total: int
    limit: int
    offset: int

    @property
    def has_more(self) -> bool:
        return self.offset + len(self.items) < self.total


def page(rows, at: Window, total: int | None = None) -> Page:
    """One slice of a queryset, and how much there was to slice.

    The count is a second query on purpose. Fetching everything to measure it
    would undo the point of asking for a page.
    """
    counted = rows.count() if total is None else total

    return Page(
        items=list(rows[at.offset : at.stop]),
        total=counted,
        limit=at.limit,
        offset=at.offset,
    )
