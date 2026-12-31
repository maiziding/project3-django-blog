from datetime import timedelta
from urllib.parse import parse_qs, urlsplit
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import BlogPost
from .templatetags.blog_extras import article_excerpt


class ReadingAndSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = get_user_model().objects.create_user('alice', password='Feature-test-987!')
        cls.bob = get_user_model().objects.create_user('bob', password='Feature-test-987!')
        cls.first = BlogPost.objects.create(title='Search 标题', text='第一段正文。', owner=cls.alice)
        cls.second = BlogPost.objects.create(title='实验记录', text='正文含 SEARCH 关键词。', owner=cls.bob, is_demo=True)
        cls.third = BlogPost.objects.create(title='其他标题', text='另外的内容。', owner=cls.alice)

    def posts(self, **query):
        return list(self.client.get(reverse('blogs:index'), query).context['posts'])

    def test_search_matches_title_or_body_and_preserves_order(self):
        self.assertEqual(self.posts(q='  search  '), [self.first, self.second])

    def test_type_filter_and_keyword_can_be_combined(self):
        self.assertEqual(self.posts(q='search', kind='demo'), [self.second])
        self.assertEqual(self.posts(kind='normal'), [self.first, self.third])

    def test_mine_only_returns_authenticated_authors_posts(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.posts(scope='mine'), [self.first, self.third])
        self.assertEqual(self.posts(scope='mine', kind='demo'), [])

    def test_anonymous_mine_shows_login_instead_of_other_authors_posts(self):
        response = self.client.get(reverse('blogs:index'), {'scope': 'mine'})
        self.assertTrue(response.context['needs_login'])
        self.assertEqual(list(response.context['posts']), [])
        self.assertContains(response, '登录后可查看我的文章')

    def test_invalid_type_or_overlong_query_does_not_fall_back_to_all_posts(self):
        for data in [{'kind': 'unknown'}, {'scope': 'unknown'}, {'q': 'x'*101}]:
            with self.subTest(data=data):
                response = self.client.get(reverse('blogs:index'), data)
                self.assertTrue(response.context['filter_form'].errors)
                self.assertEqual(list(response.context['posts']), [])

    def test_search_text_is_escaped_in_the_form(self):
        response = self.client.get(reverse('blogs:index'), {'q': '<script>alert(1)</script>'})
        self.assertNotContains(response, '<script>alert(1)</script>')
        self.assertContains(response, '没有找到匹配的文章')


    def test_filter_summary_removes_only_one_filter_and_restarts_offset(self):
        month = timezone.localdate().strftime('%Y-%m')
        response = self.client.get(reverse('blogs:index'), {
            'q': 'search', 'month': month, 'kind': 'demo', 'page': 2, 'paging': 'offset',
        })
        filters = response.context['active_filters']
        self.assertEqual(len(filters), 3)
        self.assertContains(response, '移除筛选')
        month_filter = next(item for item in filters if item['label'].endswith('月'))
        dropped = self.client.get(month_filter['remove_url'])
        self.assertEqual(dropped.wsgi_request.GET.dict(), {'q': 'search', 'kind': 'demo', 'paging': 'offset'})
        self.assertEqual(list(dropped.context['posts']), [self.second])
        self.assertContains(response, 'href="/?paging=offset#archive"')

    def test_public_filter_link_uses_cleaned_values_without_navigation_state(self):
        response = self.client.get(reverse('blogs:index'), {
            'q': '  search  ', 'kind': 'demo', 'cursor': 'invalid-cursor', 'backfill': '2',
        })
        shared = urlsplit(response.context['share_filters_url'])
        self.assertContains(response, '分享筛选')
        self.assertEqual(parse_qs(shared.query), {'q': ['search'], 'kind': ['demo']})
        from_link = self.client.get(shared.path + '?' + shared.query)
        self.assertEqual(list(from_link.context['posts']), [self.second])

    def test_my_articles_and_invalid_filters_hide_share_link(self):
        self.client.force_login(self.alice)
        for filters in ({'scope': 'mine'}, {'q': 'search', 'month': 'invalid'}):
            with self.subTest(filters=filters):
                response = self.client.get(reverse('blogs:index'), filters)
                self.assertNotContains(response, '分享筛选')
                self.assertEqual(response.context['share_filters_url'], '')

    def test_neighbours_use_id_when_creation_times_match(self):
        BlogPost.objects.update(date_added=timezone.now())
        response = self.client.get(self.second.get_absolute_url())
        self.assertEqual(response.context['previous_post'], self.first)
        self.assertEqual(response.context['next_post'], self.third)

    def test_neighbours_use_creation_time_even_when_ids_differ(self):
        BlogPost.objects.filter(pk=self.third.pk).update(date_added=timezone.now()-timedelta(days=1))
        response = self.client.get(self.first.get_absolute_url())
        self.assertEqual(response.context['previous_post'], self.third)
        self.assertEqual(response.context['next_post'], self.second)

    def test_first_and_last_neighbours_and_single_post(self):
        self.assertIsNone(self.client.get(self.first.get_absolute_url()).context['previous_post'])
        self.assertIsNone(self.client.get(self.third.get_absolute_url()).context['next_post'])
        BlogPost.objects.exclude(pk=self.first.pk).delete()
        response = self.client.get(self.first.get_absolute_url())
        self.assertIsNone(response.context['previous_post'])
        self.assertIsNone(response.context['next_post'])

    def test_excerpt_keeps_short_text_and_complete_paragraphs(self):
        short = '短文。\n\n第二段。'
        self.assertEqual(article_excerpt(short), short)
        long = '第一段完整。\n\n' + '长'*300
        self.assertEqual(article_excerpt(long), '第一段完整。')

    def test_excerpt_fallback_prefers_sentence_boundary(self):
        long = '甲'*90+'。'+'乙'*250
        self.assertEqual(article_excerpt(long), '甲'*90+'。')
        self.assertEqual(article_excerpt('甲'*300), '甲'*200+'…')

    def test_success_message_marks_only_the_saved_draft_and_snapshot_is_owner_only(self):
        self.client.force_login(self.alice)
        response = self.client.post(reverse('blogs:new'), {'title': '新文章', 'text': '新正文'}, follow=True)
        self.assertContains(response, 'data-saved-draft="draft-saved-new"')
        self.assertContains(response, 'id="draft-saved-info"')
        created = BlogPost.objects.get(title='新文章')
        self.client.force_login(self.bob)
        self.assertNotContains(self.client.get(created.get_absolute_url()), 'id="draft-saved-info"')
