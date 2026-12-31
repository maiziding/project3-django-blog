"""Navigation for an ascending, live archive ordered by date and primary key."""

from dataclasses import dataclass
from uuid import UUID, uuid4

from django.core import signing
from django.db import IntegrityError, transaction
from django.db.models import Q, QuerySet
from django.utils.dateparse import parse_datetime

from .models import ArchiveSupplement, BlogPost

CURSOR_SALT = "blogs.archive.cursor.v1"


def before_position(date, pk):
    return Q(date_added__lt=date) | Q(date_added=date, pk__lt=pk)


def after_position(date, pk):
    return Q(date_added__gt=date) | Q(date_added=date, pk__gt=pk)


def read_cursor(token, scope, reader=None):
    if len(token) > 1024:
        raise ValueError("Cursor exceeds the maximum length")
    data = signing.loads(token, salt=CURSOR_SALT)
    if data["scope"] != scope or data["direction"] not in ("before", "after"):
        raise ValueError("Cursor does not match the archive query")
    date = parse_datetime(data["date"])
    pk = data["pk"]
    watermark = data.get("start_pk")
    if (date is None or date.tzinfo is None or type(pk) is not int or pk < 1
            or (watermark is not None and (type(watermark) is not int or watermark < 0))):
        raise ValueError("Invalid cursor position")
    start = data.get("start_position")
    if start is not None:
        start_date, start_pk = start
        start_date = parse_datetime(start_date)
        if start_date is None or start_date.tzinfo is None or type(start_pk) is not int or start_pk < 1:
            raise ValueError("Invalid starting position")
        start = (start_date, start_pk)
    page_watermark = data.get("page_pk")
    if page_watermark is not None and (type(page_watermark) is not int or page_watermark < 0):
        raise ValueError("Invalid page watermark")
    trail = UUID(data["trail"]) if reader and data.get("reader") == reader and data.get("trail") else None
    return data["direction"], date, pk, watermark, start, page_watermark, trail


@dataclass
class CursorWindow:
    articles: list[BlogPost]
    previous_url: str | None
    next_url: str | None
    invalid: bool
    backfill: QuerySet | None = None
    trail: UUID | None = None


def cursor_page(posts, token, scope, page_size, params, *, notice_enabled, reader=None):
    invalid = False
    position = None
    if token:
        try:
            position = read_cursor(token, scope, reader)
        except (signing.BadSignature, ValueError, OverflowError, TypeError, KeyError):
            invalid = True

    watermark = position[3] if position else None
    page_watermark = None
    if notice_enabled:
        # Capture the insertion boundary before selecting the articles for this page.
        page_watermark = BlogPost.objects.order_by("-pk").values_list("pk", flat=True).first() or 0
        if watermark is None:
            watermark = page_watermark

    trail = (position[6] if position else None) or (uuid4() if reader and notice_enabled else None)
    starting_position = position[4] if position else None
    reverse = bool(position and position[0] == "before")
    if reverse:
        window = posts.filter(before_position(*position[1:3])).order_by("-date_added", "-pk")
    elif position:
        window = posts.filter(after_position(*position[1:3])).order_by("date_added", "pk")
    else:
        # A record created between the watermark query and the first-page query
        # must not be shown on page one and then announced as a new backfill.
        window = posts.order_by("date_added", "pk")
    if page_watermark is not None:
        window = window.filter(pk__lte=page_watermark)
    selected = list(window[:page_size + 1])
    has_extra = len(selected) > page_size
    selected = selected[:page_size]
    if reverse:
        selected.reverse()

    def link(direction, article):
        query = params.copy()
        data = {
            "direction": direction, "date": article.date_added.isoformat(), "pk": article.pk,
            "scope": scope, "start_pk": watermark, "page_pk": page_watermark,
            "start_position": ([starting_position[0].isoformat(), starting_position[1]]
                               if starting_position else None),
        }
        if trail is not None:
            data.update(trail=trail.hex, reader=reader)
        query["cursor"] = signing.dumps(data, salt=CURSOR_SALT)
        return "?" + query.urlencode()

    previous_url = next_url = None
    if selected:
        first, last = selected[0], selected[-1]
        if starting_position is None and not position and notice_enabled:
            starting_position = (last.date_added, last.pk)
        has_previous = has_extra if reverse else bool(position and posts.filter(
            before_position(first.date_added, first.pk)).exists())
        has_next = bool(posts.filter(after_position(last.date_added, last.pk)).exists()) if reverse else has_extra
        if has_previous:
            previous_url = link("before", first)
        if has_next:
            next_url = link("after", last)

    backfill = None
    discovered = None
    if notice_enabled and starting_position and position and not reverse:
        # Also include rows inserted after the page we just crossed was selected.
        # Its watermark excludes rows already eligible for that page.
        earlier = Q(pk__gt=watermark) & ~after_position(*starting_position)
        if position[5] is not None:
            earlier |= Q(pk__gt=position[5]) & ~after_position(*position[1:3])
        discovered = posts.filter(earlier).order_by("date_added", "pk")
    if trail and position:
        marks = ArchiveSupplement.objects.filter(trail=trail)
        if discovered is not None:
            candidates = discovered.exclude(pk__in=marks.values("article_id")).values_list("pk", flat=True)
            additions = [ArchiveSupplement(trail=trail, article_id=pk) for pk in candidates]
            if additions:
                try:
                    with transaction.atomic():
                        ArchiveSupplement.objects.bulk_create(additions, ignore_conflicts=True)
                except IntegrityError:
                    # A concurrent article deletion can invalidate the candidate list.
                    # The next request can discover remaining candidates again.
                    pass
        backfill = posts.filter(pk__in=marks.filter(opened=False).values("article_id")).order_by("date_added", "pk")
    else:
        backfill = discovered
    return CursorWindow(selected, previous_url, next_url, invalid, backfill, trail)
