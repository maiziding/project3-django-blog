"""在临时测试数据库中记录关键请求，不操作本机文章和账户。"""
import argparse
import hashlib
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Blog.settings')
import django
django.setup()
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client
from django.test.utils import setup_databases, teardown_databases, setup_test_environment, teardown_test_environment
from django.urls import reverse
from Blog.logging import EventFormatter
from blogs.models import BlogPost


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    setup_test_environment()
    databases = setup_databases(verbosity=0, interactive=False)
    handler = logging.FileHandler(args.out/'events.jsonl', encoding='utf-8')
    handler.setFormatter(EventFormatter())
    loggers = [logging.getLogger(name) for name in ('blog.events', 'django.request')]
    for logger in loggers:
        logger.addHandler(handler)
    rows = []
    try:
        author = get_user_model().objects.create_user(username='probe_author', password='Temporary-probe-9!Birch')
        other = get_user_model().objects.create_user(username='probe_other', password='Temporary-probe-9!Birch')
        post = BlogPost.objects.create(title='探针文章', text='临时测试正文', owner=author)
        url = reverse('blogs:edit', args=[post.pk])
        new = reverse('blogs:new')

        def snapshot():
            record = BlogPost.objects.get(pk=post.pk)
            return hashlib.sha256(json.dumps([record.title, record.text, record.owner_id], ensure_ascii=False).encode()).hexdigest()

        def record(case, response, expected, before, *, unchanged=True, **facts):
            after = snapshot()
            passed = response.status_code == expected and (after == before if unchanged else after != before)
            row = {'timestamp_utc':datetime.now(timezone.utc).isoformat(), 'case':case,
                   'category':'constructed_request_probe', 'expected_status':expected,
                   'observed_status':response.status_code, 'database_unchanged':after==before,
                   'before_sha256':before, 'after_sha256':after, 'passed':passed, **facts}
            rows.append(row)
            with (args.out/'requests.jsonl').open('a', encoding='utf-8') as stream:
                stream.write(json.dumps(row, ensure_ascii=False)+'\n')

        intruder = Client(enforce_csrf_checks=True)
        intruder.force_login(other)
        intruder.get(new)
        token = intruder.cookies[settings.CSRF_COOKIE_NAME].value
        before = snapshot()
        response = intruder.post(url, {'title':'越权提交','text':'不得写入','csrfmiddlewaretoken':token})
        record('other_user_post_with_valid_csrf', response, 403, before)

        owner = Client(enforce_csrf_checks=True, raise_request_exception=False)
        owner.force_login(author)
        owner.get(new)
        token = owner.cookies[settings.CSRF_COOKIE_NAME].value
        before = snapshot()
        record('owner_post_without_csrf', owner.post(url, {'title':'无令牌','text':'正文'}), 403, before)
        before = snapshot()
        response = owner.post(url, {'title':'有效修改','text':'已通过校验','csrfmiddlewaretoken':token})
        record('owner_post_with_valid_csrf', response, 302, before, unchanged=False)

        guest = Client()
        before = snapshot()
        count = get_user_model().objects.count()
        response = guest.post(reverse('accounts:signup'), {
            'username':author.username,'password1':'Temporary-probe-9!Birch','password2':'Temporary-probe-9!Birch'})
        record('duplicate_username', response, 200, before,
               invalid_fields=sorted(response.context['form'].errors),
               user_count_unchanged=get_user_model().objects.count()==count)
        before = snapshot()
        response = guest.post(reverse('accounts:login'), {'username':author.username,'password':'wrong-probe-sentinel'})
        record('wrong_password', response, 200, before, authenticated='_auth_user_id' in guest.session)
        before = snapshot()
        with patch('blogs.forms.BlogPostForm.save', side_effect=RuntimeError(
                'constructed storage failure: body-probe-sentinel-456; password-probe-sentinel-789')):
            response = owner.post(new, {'title':'异常探针','text':'body-probe-sentinel-456',
                'password':'password-probe-sentinel-789','csrfmiddlewaretoken':token})
        record('constructed_storage_exception', response, 500, before, post_count=BlogPost.objects.count())
        handler.flush()
        events = (args.out/'events.jsonl').read_text(encoding='utf-8')
        protected = all(value not in events for value in (
            'body-probe-sentinel-456','password-probe-sentinel-789','wrong-probe-sentinel',token))
        summary = {'request_probes':len(rows),'passed':sum(r['passed'] for r in rows),
                   'known_sensitive_values_absent':protected, 'temporary_test_database':True}
        (args.out/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
        if not protected or not all(r['passed'] for r in rows):
            raise AssertionError('request or log probe failed')
        print(json.dumps(summary, ensure_ascii=False))
    finally:
        for logger in loggers:
            logger.removeHandler(handler)
        handler.close()
        teardown_databases(databases, verbosity=0)
        teardown_test_environment()

if __name__ == '__main__':
    main()
