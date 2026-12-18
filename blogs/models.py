from django.conf import settings
from django.db import models
from django.urls import reverse

class BlogPost(models.Model):
    title = models.CharField('标题', max_length=160)
    text = models.TextField('正文', max_length=20000)
    date_added = models.DateTimeField('创建时间', auto_now_add=True, db_index=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name='blog_posts', verbose_name='作者')

    is_demo = models.BooleanField('实验示例', default=False,
                                  help_text='用于实验演示的文章；普通博文无需勾选。')

    class Meta:
        # 从早到晚展示；创建时间相同时按主键保持稳定顺序。
        ordering = ['date_added', 'pk']
        verbose_name = '文章'
        verbose_name_plural = '文章'

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('blogs:detail', args=[self.pk])
