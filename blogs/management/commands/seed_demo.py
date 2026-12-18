from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from blogs.models import BlogPost

POSTS = [
    ('第一篇博文', '这是一篇演示博文。\n\n可以在后台修改标题和正文，保存后回到首页查看。'),
    ('修改一篇博文', '打开文章后，作者可以点击“编辑文章”修改内容。\n\n标题和正文都可以改，保存后回到详情页查看。'),
]

class Command(BaseCommand):
    help = '为已有账户添加两篇演示文章；重复执行不会覆盖文章或重置密码。'

    def add_arguments(self, parser):
        parser.add_argument('--username', required=True)

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            owner = get_user_model().objects.get(username=options['username'])
        except get_user_model().DoesNotExist as exc:
            raise CommandError('账户不存在；请先在网页注册或执行 createsuperuser。') from exc
        created = 0
        for title, text in POSTS:
            if not BlogPost.objects.filter(owner=owner, title=title).exists():
                BlogPost.objects.create(owner=owner, title=title, text=text, is_demo=True)
                created += 1
        self.stdout.write(self.style.SUCCESS(f'新增 {created} 篇演示文章；已有内容保持不变。'))
