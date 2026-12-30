from datetime import datetime, timezone

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import BlogPost


class AdminBackfillTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser("admin")
        self.client.force_login(self.admin)
        self.form = {
            "title": "补录的文章", "text": "保留旧文的发布时间。",
            "owner": self.admin.pk, "_save": "保存",
        }

    def test_add_can_backdate_but_change_preserves_publication_time(self):
        response = self.client.post(reverse("admin:blogs_blogpost_add"), {
            **self.form, "archive_date_0": "2026-01-02", "archive_date_1": "12:30:00",
        })
        self.assertEqual(response.status_code, 302)
        article = BlogPost.objects.get(title=self.form["title"])
        self.assertEqual(article.date_added, datetime(2026, 1, 2, 4, 30, tzinfo=timezone.utc))
        change = reverse("admin:blogs_blogpost_change", args=[article.pk])
        self.assertNotContains(self.client.get(change), 'name="archive_date_0"')
        edited = self.client.post(change, {
            **self.form, "text": "修订正文", "archive_date_0": "2025-01-02",
            "archive_date_1": "12:30:00",
        })
        self.assertEqual(edited.status_code, 302)
        article.refresh_from_db()
        self.assertEqual(article.text, "修订正文")
        self.assertEqual(article.date_added, datetime(2026, 1, 2, 4, 30, tzinfo=timezone.utc))

    def test_future_backfill_is_rejected_and_field_is_optional(self):
        add = reverse("admin:blogs_blogpost_add")
        invalid = self.client.post(add, {
            **self.form, "archive_date_0": "2099-01-02", "archive_date_1": "12:30:00",
        })
        self.assertContains(invalid, "补录时间不能晚于现在。")
        self.assertFalse(BlogPost.objects.filter(title=self.form["title"]).exists())
        self.assertEqual(self.client.post(add, self.form).status_code, 302)
