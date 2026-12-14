from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from blogs.models import BlogPost

POSTS = [
    ('从一篇短记录开始', '今天把这个小小的博客搭起来了。\n\n先写几句话，记录一个新的开始。以后读到这些文字，也能想起当时为什么出发。'),
    ('散步时想到的事', '傍晚出门走了一圈，天色还没有完全暗下来。\n\n一些事情想得太久，反而不如先走出去。回来之后，把其中一个想法记在这里。'),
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
                BlogPost.objects.create(owner=owner, title=title, text=text)
                created += 1
        self.stdout.write(self.style.SUCCESS(f'新增 {created} 篇演示文章；已有内容保持不变。'))
