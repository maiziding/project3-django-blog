"""Navigation for an ascending, live archive ordered by date and primary key."""

from django.core import signing
from django.db.models import Q
from django.utils.dateparse import parse_datetime

CURSOR_SALT = "blogs.archive.cursor.v1"


def before_position(date, pk):
    return Q(date_added__lt=date) | Q(date_added=date, pk__lt=pk)


def after_position(date, pk):
    return Q(date_added__gt=date) | Q(date_added=date, pk__gt=pk)


def read_cursor(token, scope):
    if len(token) > 1024:
        raise ValueError("Cursor exceeds the maximum length")
    data = signing.loads(token, salt=CURSOR_SALT)
    if data["scope"] != scope or data["direction"] not in ("before", "after"):
        raise ValueError("Cursor does not match the archive query")
    date = parse_datetime(data["date"])
    pk = data["pk"]
    if date is None or date.tzinfo is None or type(pk) is not int or pk < 1:
        raise ValueError("Invalid cursor position")
    return data["direction"], date, pk


def cursor_page(posts, token, scope, page_size, params):
    invalid = False
    position = None
    if token:
        try:
            position = read_cursor(token, scope)
        except (signing.BadSignature, ValueError, OverflowError, TypeError, KeyError):
            invalid = True

    reverse = bool(position and position[0] == "before")
    if reverse:
        window = posts.filter(before_position(*position[1:])).order_by("-date_added", "-pk")
    elif position:
        window = posts.filter(after_position(*position[1:])).order_by("date_added", "pk")
    else:
        window = posts.order_by("date_added", "pk")
    selected = list(window[:page_size + 1])
    has_extra = len(selected) > page_size
    selected = selected[:page_size]
    if reverse:
        selected.reverse()

    def link(direction, article):
        query = params.copy()
        query["cursor"] = signing.dumps({
            "direction": direction, "date": article.date_added.isoformat(), "pk": article.pk,
            "scope": scope,
        }, salt=CURSOR_SALT)
        return "?" + query.urlencode()

    previous_url = next_url = None
    if selected:
        first, last = selected[0], selected[-1]
        has_previous = has_extra if reverse else bool(position and posts.filter(
            before_position(first.date_added, first.pk)).exists())
        has_next = bool(posts.filter(after_position(last.date_added, last.pk)).exists()) if reverse else has_extra
        if has_previous:
            previous_url = link("before", first)
        if has_next:
            next_url = link("after", last)
    return selected, previous_url, next_url, invalid
