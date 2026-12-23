import io
import json
import logging
from unittest.mock import patch
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from Blog.logging import EventFormatter
from blogs.models import BlogPost

PASSWORD = 'Temporary-check-9!Birch'

class SecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = get_user_model().objects.create_user(username='security_author', password=PASSWORD)
        cls.other = get_user_model().objects.create_user(username='security_other', password=PASSWORD)
        cls.post = BlogPost.objects.create(title='专项检查文章', text='原始正文', owner=cls.author)

    def setUp(self):
        self.edit = reverse('blogs:edit', args=[self.post.pk])
        self.new = reverse('blogs:new')
        self.login = reverse('accounts:login')

    def csrf_client(self, user=None):
        client = Client(enforce_csrf_checks=True)
        if user:
            client.force_login(user)
        client.get(self.new if user else self.login)
        return client, client.cookies[settings.CSRF_COOKIE_NAME].value

    def assert_unchanged(self):
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, '专项检查文章')
        self.assertEqual(self.post.text, '原始正文')

    def test_other_user_rejected_before_form_binding(self):
        self.client.force_login(self.other)
        with patch('blogs.views.BlogPostForm') as form:
            self.assertEqual(self.client.get(self.edit).status_code, 403)
            self.assertEqual(self.client.post(self.edit, {'title':'越权','text':'改写'}).status_code, 403)
            form.assert_not_called()
        self.assert_unchanged()

    def test_missing_csrf_new(self):
        client, token = self.csrf_client(self.author)
        before = BlogPost.objects.count()
        response = client.post(self.new, {'title':'请求','text':'没有令牌'})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(BlogPost.objects.count(), before)

    def test_missing_csrf_edit(self):
        client, token = self.csrf_client(self.author)
        self.assertEqual(client.post(self.edit, {'title':'改写','text':'没有令牌'}).status_code, 403)
        self.assert_unchanged()

    def test_invalid_csrf_edit(self):
        client, token = self.csrf_client(self.author)
        self.assertEqual(client.post(self.edit, {'title':'改写','text':'错误令牌','csrfmiddlewaretoken':'wrong-token'}).status_code, 403)
        self.assert_unchanged()

    def test_valid_csrf_allows_owner_write(self):
        client, token = self.csrf_client(self.author)
        response = client.post(self.edit, {'title':'合法修改','text':'令牌通过','csrfmiddlewaretoken':token,
            'version': client.get(self.edit).context['form']['version'].value()})
        self.assertEqual(response.status_code, 302)
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, '合法修改')

    def test_old_csrf_rejected_after_login(self):
        client, old = self.csrf_client()
        response = client.post(self.login, {'username':self.author.username,'password':PASSWORD,'csrfmiddlewaretoken':old})
        self.assertEqual(response.status_code, 302)
        new = client.cookies[settings.CSRF_COOKIE_NAME].value
        self.assertNotEqual(old, new)
        self.assertEqual(client.post(self.new, {'title':'过期提交','text':'正文','csrfmiddlewaretoken':old}).status_code, 403)
        self.assertEqual(BlogPost.objects.count(), 1)

    def test_foreign_origin_rejected(self):
        client, token = self.csrf_client(self.author)
        response = client.post(self.edit, {'title':'改写','text':'跨站','csrfmiddlewaretoken':token}, HTTP_ORIGIN='https://untrusted.example')
        self.assertEqual(response.status_code, 403)
        self.assert_unchanged()

    def test_logout_requires_post_and_csrf(self):
        client, token = self.csrf_client(self.author)
        url = reverse('accounts:logout')
        self.assertEqual(client.get(url).status_code, 405)
        self.assertIn('_auth_user_id', client.session)
        self.assertEqual(client.post(url).status_code, 403)
        self.assertIn('_auth_user_id', client.session)
        self.assertEqual(client.post(url, {'csrfmiddlewaretoken':token}).status_code, 302)
        self.assertNotIn('_auth_user_id', client.session)

    def test_logged_out_session_cannot_write(self):
        self.client.force_login(self.author)
        old = self.client.cookies[settings.SESSION_COOKIE_NAME].value
        self.client.post(reverse('accounts:logout'))
        stale = Client()
        stale.cookies[settings.SESSION_COOKIE_NAME] = old
        self.assertEqual(stale.post(self.edit, {'title':'改写','text':'旧会话'}).status_code, 302)
        self.assert_unchanged()

    def test_deleted_article_returns_404_before_form_binding(self):
        self.client.force_login(self.author)
        self.post.delete()
        with patch('blogs.views.BlogPostForm') as form:
            self.assertEqual(self.client.post(self.edit, {'title':'旧页面','text':'已删除'}).status_code, 404)
            form.assert_not_called()

    def test_duplicate_username_does_not_register_or_login(self):
        before = get_user_model().objects.count()
        response = self.client.post(reverse('accounts:signup'), {'username':self.author.username,'password1':PASSWORD,'password2':PASSWORD})
        self.assertIn('username', response.context['form'].errors)
        self.assertEqual(get_user_model().objects.count(), before)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_mismatched_passwords_do_not_create_user(self):
        response = self.client.post(reverse('accounts:signup'), {'username':'unused_name','password1':PASSWORD,'password2':PASSWORD+'X'})
        self.assertIn('password2', response.context['form'].errors)
        self.assertFalse(get_user_model().objects.filter(username='unused_name').exists())

    def test_login_returns_to_internal_edit_page(self):
        response = self.client.post(self.login, {'username':self.author.username,'password':PASSWORD,'next':self.edit})
        self.assertRedirects(response, self.edit)

    def test_external_login_redirect_is_rejected(self):
        for target in ['https://untrusted.example/steal','//untrusted.example/steal','https://testserver.untrusted.example/']:
            with self.subTest(target=target):
                client = Client()
                response = client.post(self.login, {'username':self.author.username,'password':PASSWORD,'next':target})
                self.assertRedirects(response, reverse('blogs:index'))

    def test_login_rotates_session_id(self):
        session = self.client.session
        session['temporary'] = 'kept'
        session.save()
        old = session.session_key
        self.client.post(self.login, {'username':self.author.username,'password':PASSWORD})
        self.assertNotEqual(self.client.session.session_key, old)
        self.assertEqual(self.client.session['temporary'], 'kept')

    def test_login_does_not_grant_ownership(self):
        self.assertEqual(self.client.get(self.edit).status_code, 302)
        response = self.client.post(self.login, {'username':self.other.username,'password':PASSWORD,'next':self.edit}, follow=True)
        self.assertEqual(response.status_code, 403)
        self.assert_unchanged()

    def test_invalid_form_log_identifies_fields_without_content(self):
        self.client.force_login(self.author)
        marker = 'body-sentinel-947dd'
        with self.assertLogs('blog.events', level='WARNING') as captured:
            self.client.post(self.new, {'title':'   ','text':marker})
        record = next(r for r in captured.records if r.getMessage()=='post.form_invalid')
        row = json.loads(EventFormatter().format(record))
        self.assertEqual(row.get('invalid_fields'), ['title'])
        self.assertEqual(row.get('method'), 'POST')
        self.assertEqual(row.get('route'), 'blogs:new')
        self.assertNotIn(marker, json.dumps(row))

    def test_permission_log_identifies_method_and_route(self):
        self.client.force_login(self.other)
        with self.assertLogs('blog.events', level='WARNING') as captured:
            self.client.post(self.edit, {'title':'secret-title-sentinel','text':'secret-body-sentinel'})
        row = json.loads(EventFormatter().format(captured.records[0]))
        self.assertEqual(row.get('method'), 'POST')
        self.assertEqual(row.get('route'), 'blogs:edit')
        self.assertEqual(row['user_id'], self.other.pk)
        self.assertEqual(row['post_id'], self.post.pk)
        self.assertNotIn('secret-body-sentinel', json.dumps(row))

    def test_failed_login_has_audit_event_without_password(self):
        marker = 'wrong-password-sentinel-28'
        with self.assertLogs('blog.events', level='WARNING') as captured:
            self.client.post(self.login, {'username':self.author.username,'password':marker})
        records = [json.loads(EventFormatter().format(r)) for r in captured.records]
        self.assertIn('account.login_failed', [r['event'] for r in records])
        self.assertNotIn(marker, json.dumps(records))

    def test_login_and_logout_are_audited(self):
        with self.assertLogs('blog.events', level='INFO') as captured:
            self.client.post(self.login, {'username':self.author.username,'password':PASSWORD})
            self.client.post(reverse('accounts:logout'))
        names = [r.getMessage() for r in captured.records]
        self.assertIn('account.logged_in', names)
        self.assertIn('account.logged_out', names)

    @override_settings(DEBUG=False)
    def test_unexpected_error_keeps_stack_and_redacts_submitted_values(self):
        self.client.force_login(self.author)
        self.client.raise_request_exception = False
        body = 'sensitive-body-sentinel-3198'
        password = 'sensitive-password-sentinel-729'
        error = RuntimeError(f'constructed storage failure: {body}; {password}')
        with patch('blogs.forms.BlogPostForm.save', side_effect=error):
            with self.assertLogs('django.request', level='ERROR') as captured:
                response = self.client.post(self.new, {'title':'日志检查','text':body,'password':password})
        self.assertEqual(response.status_code, 500)
        self.assertNotContains(response, body, status_code=500)
        self.assertEqual(BlogPost.objects.count(), 1)
        record = next(r for r in captured.records if r.exc_info)
        row = json.loads(EventFormatter().format(record))
        self.assertIn('RuntimeError', row['traceback'])
        self.assertIn('blogs', row['traceback'])
        self.assertNotIn(body, row['traceback'])
        self.assertNotIn(password, row['traceback'])

    def test_csrf_rejection_is_logged(self):
        client, token = self.csrf_client(self.author)
        with self.assertLogs('blog.events', level='WARNING') as captured:
            client.post(self.edit, {'title':'改写','text':'无令牌'})
        row = json.loads(EventFormatter().format(captured.records[0]))
        self.assertEqual(row['event'], 'request.csrf_denied')
        self.assertEqual(row.get('route'), 'blogs:edit')
        self.assertEqual(row.get('method'), 'POST')
        self.assertEqual(row['status_code'], 403)
