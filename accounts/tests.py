from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

class AccountFlowTests(TestCase):
    def test_signup_logs_in_new_user(self):
        response = self.client.post(reverse('accounts:signup'), {
            'username': 'reader', 'password1': 'Local-test-9!Frost', 'password2': 'Local-test-9!Frost'})
        self.assertRedirects(response, reverse('blogs:index'))
        self.assertTrue(get_user_model().objects.filter(username='reader').exists())
        self.assertIn('_auth_user_id', self.client.session)

    def test_login_and_post_logout(self):
        get_user_model().objects.create_user(username='reader', password='Local-test-9!Frost')
        response = self.client.post(reverse('accounts:login'), {'username': 'reader', 'password': 'Local-test-9!Frost'})
        self.assertRedirects(response, reverse('blogs:index'))
        self.assertRedirects(self.client.post(reverse('accounts:logout')), reverse('blogs:index'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_wrong_password_does_not_login(self):
        get_user_model().objects.create_user(username='reader', password='Local-test-9!Frost')
        response = self.client.post(reverse('accounts:login'), {'username': 'reader', 'password': 'wrong'})
        form = response.context['form']
        self.assertEqual(form.errors.as_data()['__all__'][0].code, 'invalid_login')
        self.assertContains(response, str(form.non_field_errors()[0]))
        self.assertContains(response, 'role="alert"')
        self.assertNotIn('_auth_user_id', self.client.session)
