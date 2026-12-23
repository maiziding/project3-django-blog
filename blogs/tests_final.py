from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.db.models import F
from django.test import Client, TestCase
from django.urls import reverse
from .forms import BlogPostForm
from .models import BlogPost

class RevisionAndDeleteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author=get_user_model().objects.create_user('final_author',password='Test-local-954!')
        cls.other=get_user_model().objects.create_user('final_other',password='Test-local-954!')
        cls.post=BlogPost.objects.create(title='原文标题',text='原始正文。',owner=cls.author)

    def setUp(self):
        self.client.force_login(self.author)
        self.edit=reverse('blogs:edit',args=[self.post.pk])
        self.delete=reverse('blogs:delete',args=[self.post.pk])

    def version(self,url=None,client=None):
        return (client or self.client).get(url or self.edit).context['form']['version'].value()

    def edit_data(self,version,**kwargs):
        return {'title':'新的标题','text':'新的正文。','version':version,**kwargs}

    def test_new_post_has_no_invented_modification_time(self):
        self.assertIsNone(self.post.date_modified)
        self.assertEqual(self.post.revision,1)
        self.assertNotContains(self.client.get(self.post.get_absolute_url()),'最后修改 ')

    def test_edit_sets_modified_time_and_preserves_creation_and_owner(self):
        original=self.post.date_added
        response=self.client.post(self.edit,self.edit_data(self.version(),date_added='2000-01-01',owner=self.other.pk,revision=500))
        self.assertRedirects(response,self.post.get_absolute_url())
        self.post.refresh_from_db()
        self.assertEqual(self.post.date_added,original)
        self.assertEqual(self.post.owner_id,self.author.pk)
        self.assertEqual(self.post.revision,2)
        self.assertIsNotNone(self.post.date_modified)
        self.assertContains(self.client.get(self.post.get_absolute_url()),'最后修改 ')

    def test_no_change_save_does_not_rewrite_modification_time(self):
        response=self.client.post(self.edit,{'title':self.post.title,'text':self.post.text,'version':self.version()})
        self.assertRedirects(response,self.post.get_absolute_url())
        self.post.refresh_from_db()
        self.assertEqual(self.post.revision,1)
        self.assertIsNone(self.post.date_modified)

    def test_stale_edit_returns_409_retains_input_and_current_server_text(self):
        old=self.version()
        self.client.post(self.edit,self.edit_data(old))
        response=self.client.post(self.edit,self.edit_data(old,title='旧页面提交',text='尚未保存的输入'))
        self.assertEqual(response.status_code,409)
        self.assertEqual(response.context['form']['text'].value(),'尚未保存的输入')
        self.assertContains(response,'新的正文。',status_code=409)
        self.post.refresh_from_db()
        self.assertEqual(self.post.text,'新的正文。')

    def test_atomic_update_rejects_change_after_form_validation(self):
        old=self.version()
        valid=BlogPostForm.is_valid
        def changed_after_validation(form):
            result=valid(form)
            BlogPost.objects.filter(pk=self.post.pk).update(text='竞争提交已保存',revision=F('revision')+1)
            return result
        with patch.object(BlogPostForm,'is_valid',changed_after_validation):
            response=self.client.post(self.edit,self.edit_data(old))
        self.assertEqual(response.status_code,409)
        self.post.refresh_from_db()
        self.assertEqual(self.post.text,'竞争提交已保存')

    def test_missing_or_tampered_version_cannot_save(self):
        for token in ['',self.version()+'tampered']:
            response=self.client.post(self.edit,self.edit_data(token))
            self.assertTrue(response.context['form'].errors)
        self.post.refresh_from_db()
        self.assertEqual(self.post.text,'原始正文。')

    def test_version_from_another_article_cannot_be_reused(self):
        other=BlogPost.objects.create(title='另一篇',text='另一正文',owner=self.author)
        response=self.client.post(self.edit,self.edit_data(self.version(reverse('blogs:edit',args=[other.pk]))))
        self.assertTrue(response.context['form'].errors)
        self.post.refresh_from_db()
        self.assertEqual(self.post.revision,1)

    def test_invalid_edit_preserves_input_version_and_database(self):
        token=self.version()
        response=self.client.post(self.edit,self.edit_data(token,title=''))
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.context['form'].errors)
        self.assertEqual(response.context['form']['version'].value(),token)
        self.post.refresh_from_db()
        self.assertEqual(self.post.revision,1)

    def test_admin_save_invalidates_frontend_form(self):
        token=self.version()
        admin=get_user_model().objects.create_superuser('final_admin',password='Test-local-954!')
        self.client.force_login(admin)
        response=self.client.post(reverse('admin:blogs_blogpost_change',args=[self.post.pk]),{
            'title':'后台修改','text':'后台已经保存','owner':self.author.pk,'_save':'保存'})
        self.assertEqual(response.status_code,302)
        self.post.refresh_from_db()
        self.assertEqual(self.post.revision,2)
        self.client.force_login(self.author)
        self.assertEqual(self.client.post(self.edit,self.edit_data(token)).status_code,409)

    def test_delete_get_and_cancel_leave_article_intact(self):
        response=self.client.get(self.delete)
        self.assertContains(response,'取消，保留文章')
        self.assertContains(response,'原文标题')
        self.client.get(self.post.get_absolute_url())
        self.assertTrue(BlogPost.objects.filter(pk=self.post.pk).exists())

    def test_delete_requires_explicit_confirmation_and_valid_version(self):
        token=self.version(self.delete)
        for data in [{'version':token},{'confirm':'on'},{'version':token+'bad','confirm':'on'}]:
            response=self.client.post(self.delete,data)
            self.assertTrue(response.context['form'].errors)
            self.assertTrue(BlogPost.objects.filter(pk=self.post.pk).exists())

    def test_other_author_and_superuser_cannot_delete_through_frontend(self):
        admin=get_user_model().objects.create_superuser('other_admin',password='Test-local-954!')
        for user in [self.other,admin]:
            self.client.force_login(user)
            for method in ['get','post']:
                self.assertEqual(getattr(self.client,method)(self.delete,{'confirm':'on'}).status_code,403)
        self.assertTrue(BlogPost.objects.filter(pk=self.post.pk).exists())

    def test_anonymous_delete_redirects_without_changing_data(self):
        self.client.logout()
        for method in ['get','post']:
            self.assertEqual(getattr(self.client,method)(self.delete).status_code,302)
        self.assertTrue(BlogPost.objects.filter(pk=self.post.pk).exists())

    def test_delete_requires_csrf_even_with_valid_version(self):
        client=Client(enforce_csrf_checks=True)
        client.force_login(self.author)
        token=self.version(self.delete,client)
        self.assertEqual(client.post(self.delete,{'version':token,'confirm':'on'}).status_code,403)
        self.assertTrue(BlogPost.objects.filter(pk=self.post.pk).exists())

    def test_stale_delete_does_not_delete_updated_article(self):
        token=self.version(self.delete)
        self.client.post(self.edit,self.edit_data(self.version()))
        self.assertEqual(self.client.post(self.delete,{'version':token,'confirm':'on'}).status_code,409)
        self.assertTrue(BlogPost.objects.filter(pk=self.post.pk).exists())

    def test_confirmed_delete_only_removes_target_and_updates_neighbours(self):
        second=BlogPost.objects.create(title='保留文章',text='保留正文',owner=self.author)
        self.assertRedirects(self.client.post(self.delete,{'version':self.version(self.delete),'confirm':'on'}),reverse('blogs:index'))
        self.assertFalse(BlogPost.objects.filter(pk=self.post.pk).exists())
        self.assertTrue(BlogPost.objects.filter(pk=second.pk).exists())
        self.assertIsNone(self.client.get(second.get_absolute_url()).context['previous_post'])
        self.assertEqual(self.client.get(self.post.get_absolute_url()).status_code,404)
        self.assertEqual(self.client.post(self.delete,{'confirm':'on'}).status_code,404)

    def test_conflict_server_text_is_escaped(self):
        token=self.version()
        BlogPost.objects.filter(pk=self.post.pk).update(text='<script>alert(1)</script>',revision=2)
        response=self.client.post(self.edit,self.edit_data(token))
        self.assertContains(response,'&lt;script&gt;alert(1)&lt;/script&gt;',status_code=409)
        self.assertNotContains(response,'<script>alert(1)</script>',status_code=409)
