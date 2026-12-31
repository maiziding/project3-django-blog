from uuid import uuid4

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

    def create_draft(self, title="半篇文章", *, key=None):
        response = self.client.post(self.new_url, {
            "title": title, "text": "", "publish_key": key or uuid4(), "save_account_draft": "1",
        })
        self.assertEqual(response.status_code, 302)
        draft = AccountDraft.objects.get(owner=self.author, title=title)
        return draft, reverse("blogs:account_draft", args=[draft.pk])

    def test_draft_can_be_resumed_in_another_session_and_is_private(self):
        draft, url = self.create_draft()
        self.assertContains(self.client.get(self.new_url), "查看账号草稿列表")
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

    def test_repeating_one_new_form_does_not_duplicate_or_overwrite_its_draft(self):
        key = uuid4()
        draft, url = self.create_draft(key=key)
        repeat = {"title": draft.title, "text": "", "publish_key": key, "save_account_draft": "1"}
        self.assertRedirects(self.client.post(self.new_url, repeat), url)
        self.assertContains(self.client.post(self.new_url, repeat | {"title": "修改中的标题"}),
                            "修改中的标题", status_code=409)
        self.assertEqual(AccountDraft.objects.filter(owner=self.author).count(), 1)
        draft.refresh_from_db()
        self.assertEqual(draft.title, "半篇文章")

    def test_multiple_drafts_stay_independent_through_publication(self):
        first_key = uuid4()
        first, first_url = self.create_draft("第一篇草稿", key=first_key)
        second, second_url = self.create_draft("第二篇草稿", key=uuid4())
        list_url = reverse("blogs:account_drafts")
        response = self.client.get(list_url)
        self.assertEqual(list(response.context["draft_page"]), [second, first])
        self.assertContains(response, "最后保存于", count=2)
        self.assertContains(response, first.title)
        self.assertContains(response, second.title)

        other = Client()
        other.force_login(self.other)
        other.post(self.new_url, {"title": "另一账号草稿", "text": "", "save_account_draft": "1"})
        other_list = other.get(list_url)
        self.assertContains(other_list, "另一账号草稿")
        self.assertNotContains(other_list, first.title)
        self.assertNotContains(other_list, second.title)
        self.assertNotContains(self.client.get(list_url), "另一账号草稿")
        self.assertEqual(other.get(second_url).status_code, 404)
        self.assertEqual(other.post(second_url, {
            "title": "无权修改", "text": "正文", "draft_revision": 1, "save_account_draft": "1",
        }).status_code, 404)

        self.client.post(first_url, {"title": first.title, "text": "第一篇完成的正文", "draft_revision": 1})
        response = self.client.get(list_url)
        self.assertNotContains(response, first.title)
        self.assertContains(response, second.title)
        self.assertFalse(AccountDraft.objects.filter(pk=first.pk).exists())
        published = BlogPost.objects.get(title=first.title, owner=self.author)
        retry = self.client.post(self.new_url, {
            "title": first.title, "text": "", "publish_key": first_key, "save_account_draft": "1",
        })
        self.assertRedirects(retry, published.get_absolute_url())
        self.assertEqual(AccountDraft.objects.filter(owner=self.author).count(), 1)

        edit = self.client.get(second_url)
        self.assertEqual(edit.status_code, 200)
        self.assertRedirects(self.client.post(second_url, {
            "title": second.title, "text": "第二篇仍可续写", "draft_revision": 1, "save_account_draft": "1",
        }), second_url)
        second.refresh_from_db()
        self.assertEqual(second.text, "第二篇仍可续写")
        self.assertEqual(second.revision, 2)
        self.assertFalse(BlogPost.objects.filter(title=second.title).exists())

    def test_author_can_discard_current_draft(self):
        draft, url = self.create_draft()
        self.assertRedirects(self.client.post(url, {
            "draft_revision": draft.revision, "discard_account_draft": "1",
        }), reverse("blogs:account_drafts"))
        self.assertFalse(AccountDraft.objects.filter(pk=draft.pk).exists())
