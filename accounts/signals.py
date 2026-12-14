"""复用 Django 认证事件，只记录结果，不记录认证凭据。"""
import logging
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver
from Blog.logging import event_context

LOG = logging.getLogger('blog.events')

@receiver(user_logged_in)
def logged_in(sender, request, user, **kwargs):
    LOG.info('account.logged_in', extra=event_context(request, user_id=user.pk))

@receiver(user_logged_out)
def logged_out(sender, request, user, **kwargs):
    LOG.info('account.logged_out', extra=event_context(request, user_id=user.pk if user else None))

@receiver(user_login_failed)
def login_failed(sender, credentials, request, **kwargs):
    LOG.warning('account.login_failed', extra=event_context(request))
