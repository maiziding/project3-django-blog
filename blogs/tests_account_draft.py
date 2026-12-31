from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import AccountDraft, BlogPost, PublishRequest


class AccountDraftTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.author = user_model.objects.create_user("writer")
        cls.other = user_model.objects.create_user("reader")

    def setUp(self):
        self.client.force_login(self.author)
        self.new_url = reverse("blogs:new")

    def create_draft(self):
        response = self.client.post(self.new_url, {"title": "半篇文章", "text": "", "save_account_draft": "1"})
        self.assertEqual(response.status_code, 302)
        draft = AccountDraft.objects.get(owner=self.author)
        return draft, reverse("blogs:account_draft", args=[draft.pk])

    def test_draft_can_be_resumed_in_another_session_and_is_private(self):
        draft, url = self.create_draft()
        self.assertContains(self.client.get(self.new_url), "继续编辑账号草稿")
        self.assertNotContains(self.client.get(reverse("blogs:index")), draft.title)

        another_device = Client()
        another_device.force_login(self.author)
        self.assertContains(another_device.get(url), draft.title)
        self.assertEqual(BlogPost.objects.count(), 0)

        another_device.logout()
        self.assertEqual(another_device.get(url).status_code, 302)
        another_device.force_login(self.other)
        self.assertEqual(another_device.get(url).status_code, 404)
        self.assertEqual(another_device.post(url, {
            "title": "更改", "text": "他人内容", "draft_revision": 1, "save_account_draft": "1",
        }).status_code, 404)
        draft.refresh_from_db()
        self.assertEqual(draft.title, "半篇文章")

    def test_stale_device_cannot_save_or_publish_over_a_current_draft(self):
        draft, url = self.create_draft()
        data = {"title": "更新的标题", "text": "当前正文", "draft_revision": 1, "save_account_draft": "1"}
        self.assertRedirects(self.client.post(url, data), url)
        stale = {"title": "旧的标题", "text": "旧正文", "draft_revision": 1}
        for extra in ({"save_account_draft": "1"}, {}, {"discard_account_draft": "1"}):
            response = self.client.post(url, stale | extra)
            self.assertContains(response, "旧正文", status_code=409)
        draft.refresh_from_db()
        self.assertEqual((draft.title, draft.text, draft.revision), ("更新的标题", "当前正文", 2))
        self.assertFalse(BlogPost.objects.exists())

    def test_draft_publication_can_be_retried_and_creates_one_article(self):
        draft, url = self.create_draft()
        response = self.client.post(url, {"title": "半篇文章", "text": "", "draft_revision": 1})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertTrue(AccountDraft.objects.filter(pk=draft.pk).exists())
        self.assertFalse(BlogPost.objects.exists())

        payload = {"title": "半篇文章", "text": "已完成的正文", "draft_revision": 1}
        response = self.client.post(url, payload)
        article = BlogPost.objects.get(owner=self.author)
        self.assertRedirects(response, article.get_absolute_url())
        self.assertFalse(AccountDraft.objects.filter(pk=draft.pk).exists())
        self.assertEqual(PublishRequest.objects.get(owner=self.author, key=draft.pk).post, article)
        self.assertRedirects(self.client.post(url, payload), article.get_absolute_url())
        self.assertEqual(BlogPost.objects.count(), 1)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(url, payload).status_code, 404)

    def test_new_input_does_not_replace_an_existing_draft(self):
        draft, url = self.create_draft()
        repeat = {"title": draft.title, "text": "", "save_account_draft": "1"}
        self.assertRedirects(self.client.post(self.new_url, repeat), url)
        response = self.client.post(self.new_url, repeat | {"title": "另一篇"})
        self.assertContains(response, "另一篇", status_code=409)
        draft.refresh_from_db()
        self.assertEqual(draft.title, "半篇文章")

    def test_author_can_discard_current_draft(self):
        draft, url = self.create_draft()
        self.assertRedirects(self.client.post(url, {
            "draft_revision": draft.revision, "discard_account_draft": "1",
        }), self.new_url)
        self.assertFalse(AccountDraft.objects.filter(pk=draft.pk).exists())
