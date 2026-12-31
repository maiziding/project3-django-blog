from datetime import datetime, timezone
from html import unescape
import re
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import BlogPost


class ArchiveContinuityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        author = get_user_model().objects.create_user("reader")
        cls.posts = BlogPost.objects.bulk_create([
            BlogPost(title=f"河岸记录 {i:02d}", text="正文", owner=author)
            for i in range(24)
        ])
        BlogPost.objects.update(date_added=datetime(2026, 12, 1, tzinfo=timezone.utc))

    def setUp(self):
        self.home = reverse("blogs:index")

    def archive_link(self, response, direction):
        html = response.content.decode()
        return unescape(re.search(fr'<a rel="{direction}" href="([^"]+)"', html)[1])

    def test_cursor_continues_when_boundary_article_is_deleted(self):
        first = self.client.get(self.home)
        next_query = self.archive_link(first, "next")
        self.posts[11].delete()
        following = self.client.get(self.home + next_query)
        self.assertEqual(list(following.context["posts"]), self.posts[12:])
        preceding = self.client.get(self.home + self.archive_link(following, "prev"))
        self.assertEqual(list(preceding.context["posts"]), self.posts[:11])

    def test_cursor_is_bound_to_its_filters(self):
        first = self.client.get(self.home)
        changed = self.client.get(self.home + self.archive_link(first, "next") + "&q=河岸")
        self.assertTrue(changed.context["invalid_cursor"])
        self.assertEqual(list(changed.context["posts"]), self.posts[:12])

    def test_month_search_uses_the_local_month_boundary(self):
        # 16:00 UTC corresponds to midnight of the next day in the blog timezone.
        BlogPost.objects.filter(pk=self.posts[0].pk).update(
            date_added=datetime(2026, 11, 30, 15, 59, tzinfo=timezone.utc))
        BlogPost.objects.filter(pk=self.posts[1].pk).update(
            date_added=datetime(2026, 11, 30, 16, 0, tzinfo=timezone.utc))
        BlogPost.objects.filter(pk=self.posts[2].pk).update(
            date_added=datetime(2026, 12, 31, 16, 0, tzinfo=timezone.utc))
        first = self.client.get(self.home, {"month": "2026-12"})
        next_link = self.archive_link(first, "next")
        self.assertIn("month=2026-12", next_link)
        following = self.client.get(self.home + next_link)
        self.assertEqual(list(first.context["posts"]) + list(following.context["posts"]),
                         [self.posts[1], *self.posts[3:]])

    def test_detail_returns_to_original_results_and_article_anchor(self):
        first = self.client.get(self.home, {"q": "河岸", "month": "2026-12"})
        query = urlsplit(self.archive_link(first, "next")).query
        post = self.posts[12]
        detail = self.client.get(post.get_absolute_url(), {"archive": query})
        self.assertEqual(detail.context["archive_return_url"], f"{self.home}?{query}#post-{post.pk}")
        self.assertContains(detail, "返回搜索结果")
        returned = self.client.get(self.home + "?" + query)
        self.assertContains(returned, f'id="post-{post.pk}" class="post-entry" tabindex="-1"')
        self.assertContains(returned, 'href="#archive-posts"')
        self.assertContains(returned, 'id="archive-posts" class="post-list" tabindex="-1"')

        # Adjacent articles may fall outside the current results. Return to the article
        # that the reader originally chose from that result page.
        next_article = self.posts[13]
        next_url = next_article.get_absolute_url() + "?" + detail.context["archive_neighbour_query"]
        self.assertContains(detail, f'href="{next_article.get_absolute_url()}?')
        neighbour = self.client.get(next_url)
        self.assertEqual(neighbour.context["archive_return_url"], detail.context["archive_return_url"])
