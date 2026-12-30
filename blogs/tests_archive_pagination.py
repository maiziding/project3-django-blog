from datetime import datetime, timezone

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import BlogPost


class ArchivePaginationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        author = get_user_model().objects.create_user("writer")
        cls.posts = BlogPost.objects.bulk_create([
            BlogPost(title=f"河岸 {number:02d}", text="正文", owner=author)
            for number in range(25)
        ])
        BlogPost.objects.update(date_added=datetime(2026, 12, 8, tzinfo=timezone.utc))

    def setUp(self):
        self.url = reverse("blogs:index")

    def test_equal_timestamps_keep_stable_order_across_all_pages(self):
        seen = []
        for page in range(1, 4):
            response = self.client.get(self.url, {"page": page})
            seen.extend(post.pk for post in response.context["posts"])
        self.assertEqual(seen, [post.pk for post in self.posts])

    def test_filtered_next_link_keeps_search_and_article_type(self):
        self.posts[0].is_demo = True
        self.posts[0].save()
        response = self.client.get(self.url, {"q": "河岸", "kind": "normal", "paging": "offset"})
        self.assertEqual(response.context["archive_page"].paginator.count, 24)
        self.assertContains(response, 'href="?q=%E6%B2%B3%E5%B2%B8&amp;kind=normal&amp;paging=offset&amp;page=2"')
        page_two = self.client.get(self.url, {"q": "河岸", "kind": "normal", "page": 2})
        self.assertEqual([p.pk for p in page_two.context["posts"]], [p.pk for p in self.posts[13:]])

    def test_invalid_and_out_of_range_page_numbers_have_usable_destinations(self):
        for value in ["bad", "0", "-2"]:
            with self.subTest(page=value):
                self.assertEqual(self.client.get(self.url, {"page": value}).context["archive_page"].number, 1)
        self.assertEqual(self.client.get(self.url, {"page": "999"}).context["archive_page"].number, 3)
