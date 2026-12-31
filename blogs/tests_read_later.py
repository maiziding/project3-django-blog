from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import BlogPost, SavedArticle


class ReadLaterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.alice = users.objects.create_user('alice')
        cls.bob = users.objects.create_user('bob')
        cls.article = BlogPost.objects.create(title='河岸旧文', text='正文', owner=cls.bob)

    def setUp(self):
        self.saved_url = reverse('blogs:read_later')
        self.update_url = reverse('blogs:update_read_later', args=[self.article.pk])

    def test_saved_article_is_available_from_another_session(self):
        self.client.force_login(self.alice)
        self.assertRedirects(self.client.post(self.update_url, {'action': 'save'}),
                             self.article.get_absolute_url())
        other_device = Client()
        other_device.force_login(self.alice)
        saved_page = other_device.get(self.saved_url)
        self.assertContains(saved_page, self.article.title)
        self.assertIn('no-store', saved_page.headers['Cache-Control'])
        self.assertContains(other_device.get(self.article.get_absolute_url()), '已加入稍后读')

    def test_accounts_read_and_remove_only_their_own_entries(self):
        SavedArticle.objects.create(reader=self.alice, article=self.article)
        self.client.force_login(self.bob)
        self.assertNotContains(self.client.get(self.saved_url), self.article.title)
        self.client.post(self.update_url, {'action': 'remove', 'from_list': '1'})
        self.assertTrue(SavedArticle.objects.filter(reader=self.alice, article=self.article).exists())
        self.client.post(self.update_url, {'action': 'save'})
        self.assertEqual(SavedArticle.objects.filter(article=self.article).count(), 2)
        self.assertRedirects(self.client.post(self.update_url, {'action': 'remove', 'from_list': '1'}),
                             self.saved_url)
        self.assertEqual(list(SavedArticle.objects.values_list('reader_id', flat=True)), [self.alice.pk])

    def test_repeat_saves_keep_one_entry_and_the_original_time(self):
        self.client.force_login(self.alice)
        self.client.post(self.update_url, {'action': 'save'})
        before = SavedArticle.objects.get()
        self.client.post(self.update_url, {'action': 'save'})
        self.assertEqual(SavedArticle.objects.count(), 1)
        self.assertEqual(SavedArticle.objects.get().saved_at, before.saved_at)

    def test_anonymous_reading_remains_public_and_saving_requires_login(self):
        self.assertContains(self.client.get(self.article.get_absolute_url()), self.article.title)
        self.assertEqual(self.client.get(self.saved_url).status_code, 302)
        self.assertEqual(self.client.post(self.update_url, {'action': 'save'}).status_code, 302)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.alice)
        self.assertEqual(strict.get(self.update_url).status_code, 405)
        self.assertEqual(strict.post(self.update_url, {'action': 'save'}).status_code, 403)
        self.assertFalse(SavedArticle.objects.exists())

    def test_detail_keeps_archive_return_after_saving(self):
        self.client.force_login(self.alice)
        detail = self.client.get(self.article.get_absolute_url(), {'archive': 'q=river&month=2026-12'})
        trail = detail.context['archive_neighbour_query']
        saved = self.client.post(f'{self.update_url}?{trail}', {'action': 'save'}, follow=True)
        self.assertEqual(saved.context['archive_return_url'], detail.context['archive_return_url'])
