"""PythonAnywhere 免费网站配置；密钥只从本机忽略目录读取。"""
import json
import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

_config_path = Path(__file__).resolve().parent.parent / '.local' / 'production.json'
try:
    _config = json.loads(_config_path.read_text(encoding='utf-8'))
    _secret = _config['secret_key']
    _domain = _config['domain']
    if not isinstance(_secret, str) or len(_secret) < 50:
        raise ValueError('invalid production secret')
    if not isinstance(_domain, str) or not _domain.endswith('.pythonanywhere.com'):
        raise ValueError('invalid production domain')
except (OSError, ValueError, KeyError, TypeError) as exc:
    raise ImproperlyConfigured('Run tools/prepare_pythonanywhere.py before loading production settings') from exc

os.environ['DJANGO_DEBUG'] = '0'
os.environ['DJANGO_SECRET_KEY'] = _secret
os.environ['DJANGO_ALLOWED_HOSTS'] = _domain
from .settings import *

DEBUG = False
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
CSRF_TRUSTED_ORIGINS = ['https://' + _domain]
