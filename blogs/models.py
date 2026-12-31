from uuid import uuid4

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.db.models import F

class BlogPost(models.Model):
    title = models.CharField('标题', max_length=160)
    text = models.TextField('正文', max_length=20000)
    date_added = models.DateTimeField('发布时间', default=timezone.now, editable=False, db_index=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name='blog_posts', verbose_name='作者')

    is_demo = models.BooleanField('实验示例', default=False,
                                  help_text='用于实验演示的文章；普通博文无需勾选。')

    date_modified = models.DateTimeField('最后修改时间', null=True, blank=True, editable=False)
    revision = models.PositiveBigIntegerField('修订版本', default=1, editable=False)

    class Meta:
        # 从早到晚展示；创建时间相同时按主键保持稳定顺序。
        ordering = ['date_added', 'pk']
        verbose_name = '文章'
        verbose_name_plural = '文章'

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('blogs:detail', args=[self.pk])

    def save(self, *args, **kwargs):
        # 后台和普通模型保存也推进版本，让已打开的前台旧表单失效。
        changed = not self._state.adding
        if changed:
            self.date_modified = timezone.now()
            self.revision = F('revision') + 1
            if kwargs.get('update_fields') is not None:
                fields = set(kwargs['update_fields'])
                if not fields:
                    return
                kwargs['update_fields'] = fields | {'date_modified', 'revision'}
        super().save(*args, **kwargs)
        if changed:
            self.refresh_from_db(fields=['revision', 'date_modified'])


class PublishRequest(models.Model):
    """同一作者的同一次发布只生成一篇文章。"""

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    key = models.UUIDField()
    post = models.ForeignKey(BlogPost, on_delete=models.SET_NULL, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['owner', 'key'], name='unique_blog_publish_request'),
        ]


class AccountDraft(models.Model):
    """An unpublished article owned by an account."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name='article_drafts')
    title = models.CharField('标题', max_length=160, blank=True)
    text = models.TextField('正文', max_length=20000, blank=True)
    revision = models.PositiveBigIntegerField(default=1, editable=False)
    updated_at = models.DateTimeField(auto_now=True)


class SavedArticle(models.Model):
    """A reader's private entry in the account reading list."""

    reader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                               related_name='saved_articles')
    article = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name='saved_by')
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-saved_at', '-pk']
        constraints = [
            models.UniqueConstraint(fields=['reader', 'article'], name='unique_saved_article_per_reader'),
        ]


class ArchiveSupplement(models.Model):
    """A supplement discovered in one signed archive traversal."""

    trail = models.UUIDField()
    article = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name='+')
    opened = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['trail', 'article'], name='unique_archive_supplement_in_trail'),
        ]
