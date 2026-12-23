from io import StringIO
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from .models import BlogPost


class DemoArticleTests(TestCase):
    def setUp(self):
        self.author = get_user_model().objects.create_user('writer', password='Example-test-98!')

    def test_ordinary_article_is_not_a_demo_and_client_cannot_mark_it(self):
        self.client.force_login(self.author)
        response = self.client.post(reverse('blogs:new'), {
            'title': '我的文章', 'text': '普通文章正文', 'is_demo': 'on'})
        post = BlogPost.objects.get()
        self.assertRedirects(response, post.get_absolute_url())
        self.assertFalse(post.is_demo)
        self.assertNotContains(self.client.get(post.get_absolute_url()), '实验示例')

    def test_demo_label_is_consistent_on_index_and_detail(self):
        post = BlogPost.objects.create(title='示例', text='示例正文', owner=self.author, is_demo=True)
        ordinary = BlogPost.objects.create(title='普通', text='普通正文', owner=self.author)
        self.assertContains(self.client.get(reverse('blogs:index')), 'class="demo-label"', count=1)
        self.assertContains(self.client.get(post.get_absolute_url()), '实验示例', count=1)
        self.assertNotContains(self.client.get(ordinary.get_absolute_url()), '实验示例')

    def test_seed_marks_new_demos_without_reclassifying_existing_article(self):
        ordinary = BlogPost.objects.create(title='第一篇博文', text='用户自己写的正文', owner=self.author)
        for _ in range(2):
            call_command('seed_demo', username=self.author.username, stdout=StringIO())
        self.assertEqual(BlogPost.objects.count(), 2)
        ordinary.refresh_from_db()
        self.assertFalse(ordinary.is_demo)
        self.assertEqual(ordinary.text, '用户自己写的正文')
        self.assertTrue(BlogPost.objects.get(title='修改一篇博文').is_demo)

    def test_admin_can_mark_demo_but_frontend_cannot_remove_marker(self):
        admin = get_user_model().objects.create_superuser('admin', password='Example-test-98!')
        self.client.force_login(admin)
        response = self.client.post(reverse('admin:blogs_blogpost_add'), {
            'title': '后台示例', 'text': '后台正文', 'owner': self.author.pk, 'is_demo': 'on', '_save': '保存'})
        self.assertEqual(response.status_code, 302)
        post = BlogPost.objects.get()
        self.assertTrue(post.is_demo)
        self.client.force_login(self.author)
        response = self.client.post(reverse('blogs:edit', args=[post.pk]), {
            'title': '修改标题', 'text': '修改正文', 'is_demo': '',
            'version': self.client.get(reverse('blogs:edit', args=[post.pk])).context['form']['version'].value()})
        self.assertRedirects(response, post.get_absolute_url())
        post.refresh_from_db()
        self.assertTrue(post.is_demo)
