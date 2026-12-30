from datetime import datetime, timedelta, timezone
from html import unescape
import re

from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import BlogPost


def next_link(response):
    return unescape(re.search(r'<a rel="next" href="([^"]+)"', response.content.decode())[1])


class BackfillNoticeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = get_user_model().objects.create_user("archivist")
        cls.date = datetime(2026, 12, 18, 2, tzinfo=timezone.utc)
        cls.items = BlogPost.objects.bulk_create([
            BlogPost(owner=cls.author, title=f"河岸记录 {i:02d}", text="原文")
            for i in range(24)
        ])
        BlogPost.objects.update(date_added=cls.date)

    def insert(self, title, date):
        post = BlogPost.objects.create(owner=self.author, title=title, text="新整理")
        BlogPost.objects.filter(pk=post.pk).update(date_added=date)
        return post

    def test_notice_surfaces_earlier_insert_without_changing_main_page(self):
        first = self.client.get("/", {"q": "河岸"})
        forward = "/" + next_link(first)
        item = self.insert("河岸补录 X", self.date - timedelta(days=1))
        continued = self.client.get(forward)
        self.assertEqual(list(continued.context["posts"]), self.items[12:])
        self.assertEqual(continued.context["backfill_count"], 1)
        self.assertContains(continued, "查看补录")
        shown = self.client.get("/" + continued.context["backfill_url"].split("#")[0])
        self.assertEqual(list(shown.context["backfill_page"]), [item])
        self.assertEqual(list(shown.context["posts"]), self.items[12:])
        detail = self.client.get(item.get_absolute_url(), {"archive": shown.context["backfill_query"]})
        self.assertIn("backfill=1", detail.context["archive_return_url"])
        self.assertTrue(detail.context["archive_return_url"].endswith(f"#post-{item.pk}"))

    def test_same_timestamp_larger_pk_follows_boundary_in_main(self):
        forward = "/" + next_link(self.client.get("/"))
        item = self.insert("同一时刻新增", self.date)
        continued = self.client.get(forward)
        self.assertEqual(continued.context["backfill_count"], 0)
        last_page = self.client.get("/" + next_link(continued))
        self.assertEqual(list(last_page.context["posts"]), [item])
        self.assertEqual(last_page.context["backfill_count"], 0)

    def test_nonmatching_archive_insert_is_excluded_from_notice(self):
        forward = "/" + next_link(self.client.get("/", {"q": "河岸"}))
        self.insert("山顶补录", self.date - timedelta(days=1))
        continued = self.client.get(forward)
        self.assertEqual(continued.context["backfill_count"], 0)
        self.assertEqual(list(continued.context["posts"]), self.items[12:])

    def test_supplementary_pages_keep_the_main_cursor(self):
        forward = "/" + next_link(self.client.get("/"))
        inserts = [self.insert(f"追加 {i}", self.date - timedelta(days=1)) for i in range(13)]
        notice = self.client.get(forward)
        shown = self.client.get("/" + notice.context["backfill_url"].split("#")[0])
        self.assertEqual(list(shown.context["backfill_page"]), inserts[:12])
        remaining = self.client.get(forward + "&backfill=2")
        self.assertEqual(list(remaining.context["backfill_page"]), inserts[12:])
        self.assertEqual(list(remaining.context["posts"]), self.items[12:])
