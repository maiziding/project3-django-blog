from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import BlogPost, PublishRequest


class WritingFlowTests(TestCase):
    def setUp(self):
        self.author = get_user_model().objects.create_user('author')
        self.client.force_login(self.author)
        self.new_url = reverse('blogs:new')

    def test_repeat_publish_returns_same_post_even_if_the_body_differs(self):
        key = self.client.get(self.new_url).context['form']['publish_key'].value()
        first = self.client.post(self.new_url, {'title': '标题', 'text': '第一份', 'publish_key': key})
        second = self.client.post(self.new_url, {'title': '标题', 'text': '第二份', 'publish_key': key})
        self.assertEqual((first.status_code, second.status_code), (302, 302))
        self.assertEqual(first.url, second.url)
        self.assertEqual(BlogPost.objects.get().text, '第一份')
        self.assertEqual(PublishRequest.objects.count(), 1)
        BlogPost.objects.all().delete()
        self.assertEqual(self.client.post(self.new_url, {
            'title': '重试', 'text': '正文', 'publish_key': key,
        }).status_code, 410)
        self.assertFalse(BlogPost.objects.exists())

    def test_invalid_submission_does_not_consume_publish_key(self):
        key = self.client.get(self.new_url).context['form']['publish_key'].value()
        self.assertEqual(self.client.post(self.new_url, {'text': '保留正文', 'publish_key': key}).status_code, 200)
        self.assertFalse(PublishRequest.objects.exists())
        self.assertEqual(self.client.post(self.new_url, {
            'title': '补上标题', 'text': '保留正文', 'publish_key': key,
        }).status_code, 302)

    def test_conflict_confirmation_applies_only_to_reviewed_revision(self):
        article = BlogPost.objects.create(owner=self.author, title='记录', text='原始正文')
        url = reverse('blogs:edit', args=[article.pk])
        old_version = self.client.get(url).context['form']['version'].value()
        article.text = '第一处已保存'
        article.save()
        data = {'title': '记录', 'text': '保留这次输入', 'version': old_version}
        conflict = self.client.post(url, data)
        self.assertEqual(conflict.status_code, 409)
        self.assertContains(conflict, '第一处已保存', status_code=409)
        article.text = '又有更新'
        article.save()
        conflict = self.client.post(url, {**data, 'reviewed_version': conflict.context['reviewed_version']})
        self.assertEqual(conflict.status_code, 409)
        self.assertContains(conflict, '又有更新', status_code=409)
        article.refresh_from_db()
        self.assertEqual(article.text, '又有更新')
        final = self.client.post(url, {**data, 'reviewed_version': conflict.context['reviewed_version']})
        self.assertEqual(final.status_code, 302)
        article.refresh_from_db()
        self.assertEqual(article.text, data['text'])
