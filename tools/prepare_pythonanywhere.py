"""生成免费托管所需的私有配置及 WSGI 文件，不创建或修改账户、文章。"""
import argparse
import getpass
import json
import os
from pathlib import Path
import re
import secrets

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--domain', default=getpass.getuser()+'.pythonanywhere.com')
    args = parser.parse_args()
    domain = args.domain.strip().lower()
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.(?:eu\.)?pythonanywhere\.com', domain):
        parser.error('domain must be your account hostname, without https:// or a path')
    folder = ROOT / '.local'
    folder.mkdir(exist_ok=True)
    config_path = folder / 'production.json'
    config = {'domain': domain, 'secret_key': secrets.token_urlsafe(64)}
    try:
        fd = os.open(config_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        existing = json.loads(config_path.read_text(encoding='utf-8'))
        if existing.get('domain') != domain or not isinstance(existing.get('secret_key'), str) or len(existing['secret_key']) < 50:
            raise SystemExit('Existing configuration differs or is invalid; it has been preserved')
    else:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(config, stream, ensure_ascii=False, indent=2)
    wsgi = folder / 'pythonanywhere_wsgi.py'
    wsgi.write_text(
        'import os\nimport sys\n'
        + f'project = {str(ROOT)!r}\n'
        + 'if project not in sys.path:\n    sys.path.insert(0, project)\n'
        + "os.environ['DJANGO_SETTINGS_MODULE'] = 'Blog.production'\n"
        + 'from django.core.wsgi import get_wsgi_application\n'
        + 'application = get_wsgi_application()\n', encoding='utf-8')
    print('Private configuration prepared for:', domain)
    print('WSGI file to copy into the Web configuration:', wsgi)
    print('Account and database content were not changed.')

if __name__ == '__main__':
    main()
