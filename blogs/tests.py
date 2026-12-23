from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import BlogPost

class BlogFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = get_user_model().objects.create_user(username='author', password='Local-test-9!Frost')
        cls.other = get_user_model().objects.create_user(username='other', password='Local-test-9!Frost')
        cls.post = BlogPost.objects.create(title='第一篇记录', text='今天开始写博客。', owner=cls.author)

    def test_index_and_detail_are_public(self):
        self.assertContains(self.client.get(reverse('blogs:index')), self.post.title)
        self.assertContains(self.client.get(self.post.get_absolute_url()), self.post.text)

    def test_empty_index(self):
        BlogPost.objects.all().delete()
        self.assertContains(self.client.get(reverse('blogs:index')), '这里还没有文章')

    def test_order_uses_creation_time_then_id(self):
        second = BlogPost.objects.create(title='实际更早的记录', text='正文', owner=self.author)
        BlogPost.objects.filter(pk=second.pk).update(date_added=timezone.now()-timedelta(days=1))
        self.assertEqual(list(self.client.get(reverse('blogs:index')).context['posts']), [second, self.post])
        BlogPost.objects.update(date_added=timezone.now())
        self.assertEqual(list(BlogPost.objects.values_list('pk', flat=True)), [self.post.pk, second.pk])

    def test_anonymous_writes_redirect_to_login(self):
        before = BlogPost.objects.count()
        for url in [reverse('blogs:new'), reverse('blogs:edit', args=[self.post.pk])]:
            for method in ['get', 'post']:
                with self.subTest(url=url, method=method):
                    response = getattr(self.client, method)(url)
                    self.assertEqual(response.status_code, 302)
                    self.assertTrue(response.url.startswith(reverse('accounts:login')+'?next='))
        self.assertEqual(BlogPost.objects.count(), before)

    def test_new_post_assigns_current_user(self):
        self.client.force_login(self.author)
        response = self.client.post(reverse('blogs:new'), {'title': '新的记录', 'text': '两段文字。\n第二段。', 'owner': self.other.pk})
        post = BlogPost.objects.get(title='新的记录')
        self.assertEqual(post.owner, self.author)
        self.assertRedirects(response, post.get_absolute_url())

    def test_author_can_edit_without_changing_owner_or_created_time(self):
        self.client.force_login(self.author)
        url = reverse('blogs:edit', args=[self.post.pk])
        self.assertContains(self.client.get(url), self.post.title)
        version = self.client.get(url).context['form']['version'].value()
        created = self.post.date_added
        response = self.client.post(url, {'title': '修改后的标题', 'text': '修改后的正文', 'owner': self.other.pk, 'version': version})
        self.assertRedirects(response, self.post.get_absolute_url())
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, '修改后的标题')
        self.assertEqual(self.post.owner, self.author)
        self.assertEqual(self.post.date_added, created)

    def test_other_user_cannot_get_or_post_edit(self):
        self.client.force_login(self.other)
        url = reverse('blogs:edit', args=[self.post.pk])
        for method in ['get', 'post']:
            with self.subTest(method=method):
                self.assertEqual(getattr(self.client, method)(url, {'title': '试图改写', 'text': '试图改写'}).status_code, 403)
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, '第一篇记录')
        self.assertEqual(self.post.text, '今天开始写博客。')

    def test_blank_and_long_inputs_do_not_create_posts(self):
        self.client.force_login(self.author)
        for data in [{'title': '   ', 'text': '正文'}, {'title': '标题', 'text': ' \n '},
                     {'title': '长'*161, 'text': '正文'}, {'title': '标题', 'text': '长'*20001}]:
            with self.subTest(field_lengths={k: len(v) for k,v in data.items()}):
                before = BlogPost.objects.count()
                response = self.client.post(reverse('blogs:new'), data)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context['form'].errors)
                self.assertEqual(BlogPost.objects.count(), before)

    def test_invalid_edit_keeps_existing_content(self):
        self.client.force_login(self.author)
        response = self.client.post(reverse('blogs:edit', args=[self.post.pk]), {'title': '', 'text': '替换正文'})
        self.assertTrue(response.context['form'].errors)
        self.post.refresh_from_db()
        self.assertEqual(self.post.text, '今天开始写博客。')

    def test_missing_post_returns_404(self):
        self.assertEqual(self.client.get(reverse('blogs:detail', args=[99999])).status_code, 404)
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(reverse('blogs:edit', args=[99999])).status_code, 404)

    def test_article_html_is_escaped(self):
        self.post.text = '<script>alert("test")</script>\n下一段'
        self.post.save()
        response = self.client.get(self.post.get_absolute_url())
        self.assertContains(response, '&lt;script&gt;')
        self.assertNotContains(response, '<script>')

    def test_admin_can_create_an_article(self):
        admin = get_user_model().objects.create_superuser(username='admin', password='Local-test-9!Frost')
        self.client.force_login(admin)
        response = self.client.post(reverse('admin:blogs_blogpost_add'), {
            'title': '从后台发布', 'text': '后台正文', 'owner': admin.pk, '_save': '保存'})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(BlogPost.objects.filter(title='从后台发布', owner=admin).exists())
