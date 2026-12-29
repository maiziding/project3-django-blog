import argparse, json, os, re, secrets, socket, sqlite3, subprocess, sys, tempfile, time
from contextlib import closing
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description='在临时空库运行博客的浏览器对照用例')
parser.add_argument('project', type=Path)
parser.add_argument('mode', choices=('before', 'after'))
parser.add_argument('--out', type=Path, required=True)
parser.add_argument('--edge-path', type=Path)
args = parser.parse_args()
project = args.project.resolve()
if not (project / 'manage.py').is_file():
    parser.error('project 必须是包含 manage.py 的项目目录')
ev = args.out.resolve()
ev.mkdir(parents=True, exist_ok=False)
label = args.mode
new = label == 'after'
temp = tempfile.TemporaryDirectory(prefix='blog-proof-')
isolated = Path(temp.name)
database = isolated / 'demo.sqlite3'
(isolated / 'blog_proof_settings.py').write_text(
    'from Blog.settings import *\nDATABASES["default"]["NAME"] = ' + repr(str(database))
    + '\nLOGGING["handlers"]["file"]["filename"] = ' + repr(str(isolated / 'events.jsonl')) + '\n',
    encoding='utf-8',
)
pw = secrets.token_urlsafe(20)
env = os.environ | {'DJANGO_SUPERUSER_USERNAME': 'demo_admin', 'DJANGO_SUPERUSER_PASSWORD': pw,
                    'PYTHONIOENCODING': 'utf-8', 'DJANGO_DEBUG': '1',
                    'DJANGO_SECRET_KEY': secrets.token_urlsafe(40),
                    'DJANGO_SETTINGS_MODULE': 'blog_proof_settings',
                    'DJANGO_ALLOWED_HOSTS': '127.0.0.1,localhost',
                    'PYTHONPATH': str(isolated)}

def manage(*args):
    cmd = [sys.executable, 'manage.py', *args]
    result = subprocess.run(cmd, cwd=project, env=env, check=False, capture_output=True, text=True, encoding='utf-8')
    with (ev / (label + '-setup.txt')).open('a', encoding='utf-8') as log:
        log.write('manage.py ' + args[0] + '\n' + result.stdout + result.stderr)
    result.check_returncode()
def rows():
    with closing(sqlite3.connect(database)) as db:
        return db.execute('select id,title,text,date_added,owner_id,revision from blogs_blogpost order by date_added,id').fetchall()
def snap(locator, name):
    if new:
        locator.screenshot(path=ev / (name + '.png'), animations='disabled')
def login(page, url, username, admin=False):
    page.goto(url + ('/admin/login/?next=/admin/' if admin else '/accounts/login/'))
    page.locator('#id_username').fill(username)
    page.locator('#id_password').fill(pw)
    page.get_by_role('button', name='登录', exact=True).click()
    page.wait_for_url(url + ('/admin/' if admin else '/'))
def signup(page, url, username):
    page.goto(url + '/accounts/signup/')
    page.locator('#id_username').fill(username)
    page.locator('#id_password1').fill(pw)
    page.locator('#id_password2').fill(pw)
    page.locator('button[type=submit]').click()
    page.wait_for_url(url + '/')
def run_check(browser, url):
    report = {'checks': {}, 'comparisons': {}}
    checks = report['checks']
    comparison = report['comparisons']
    ctx = browser.new_context(viewport={'width': 1360, 'height': 900})
    page = ctx.new_page()
    errors = []
    ctx.on('page', lambda tab: tab.on('pageerror', lambda e: errors.append(str(e))))
    page.on('pageerror', lambda e: errors.append(str(e)))
    login(page, url, 'demo_admin', admin=True)
    entries = [
        ('修好一把卷尺', '卷尺拉出来就卡住。拆开清掉卡槽里的木屑，再把弹簧绕回去，伸缩就顺了。'),
        ('午后借书', '去图书馆还书，顺手借了本《乡土中国》。上次借时跳过的那几章，这次准备从头看。'),
        ('给绿萝换水', '剪掉两截发黑的根，把玻璃瓶刷干净。下次换水时再看有没有长新根。'),
    ]
    for title, body in entries:
        page.goto(url + '/admin/blogs/blogpost/add/')
        page.locator('#id_title').fill(title)
        page.locator('#id_text').fill(body)
        page.locator('#id_owner').select_option(label='demo_admin')
        page.locator('#id_is_demo').check()
        page.locator('input[name=_save]').click()
        page.wait_for_url(url + '/admin/blogs/blogpost/')
    assert len(rows()) == 3
    checks['admin_posts'] = len(rows())
    snap(page.locator('#result_list'), 'admin')
    guest = browser.new_context(viewport={'width': 1360,'height': 900})
    reader = guest.new_page()
    assert reader.goto(url+'/').status == 200
    assert reader.locator('.post-entry h3').all_text_contents() == [entry[0] for entry in entries]
    if new:
        source = reader.get_by_role('link', name='项目源码 · GitHub')
        assert source.is_visible()
        assert source.get_attribute('href') == 'https://github.com/maiziding/project3-django-blog'
        checks['homepage_github_link'] = True
    before_top = round(reader.locator('.post-entry h3').first.bounding_box()['y'])
    comparison['home_first_title_y'] = before_top
    reader.screenshot(path=ev / (label+'-home.png'), animations='disabled')
    assert reader.goto(url+'/posts/new/').status == 200 and '/accounts/login/' in reader.url
    checks['public_read_and_anonymous_write_redirect'] = True
    guest.close()
    author = browser.new_context(viewport={'width': 1360,'height': 900})
    writer = author.new_page()
    writer.on('dialog', lambda d: d.accept())
    writer.on('pageerror', lambda e: errors.append(str(e)))
    signup(writer, url, 'demo_writer')
    new_url = url + '/posts/new/'
    writer.goto(new_url)
    writer.locator('#id_text').fill('第一段记录保留下来。\n\n第二段等校对后再改。')
    writer.locator('#article-editor').evaluate('(form) => form.noValidate = true')
    with writer.expect_response(lambda r:r.url==new_url and r.request.method=='POST') as res:
        writer.get_by_role('button',name='发布文章',exact=True).click()
    assert res.value.status == 200 and len(rows()) == 3
    assert writer.locator('#id_text').input_value().endswith('第二段等校对后再改。')
    checks['empty_title_no_write_body_retained'] = True
    snap(writer.locator('.error-summary'), 'invalid')
    writer.locator('#id_title').fill('整理桌面这件小事')
    writer.get_by_role('button',name='发布文章',exact=True).click()
    writer.wait_for_url(re.compile(r'/posts/\d+/$'))
    assert writer.locator('.messages').inner_text() == '文章已发布。'
    article_url = writer.url
    first = rows()[-1]
    assert len(rows()) == 4 and first[1] == '整理桌面这件小事'
    assert first[4] != rows()[0][4]
    checks['valid_publish_and_author'] = True
    edit_url = article_url + 'edit/'
    writer.goto(edit_url)
    tab = author.new_page()
    tab.on('dialog', lambda d: d.accept())
    tab.on('pageerror', lambda e: errors.append(str(e)))
    tab.goto(edit_url)
    writer.locator('#id_text').fill('第一段记录保留下来。\n\n桌面腾出一块地方，用来放正在看的书。')
    writer.get_by_role('button',name='保存修改',exact=True).click()
    writer.wait_for_url(article_url)
    saved = rows()[-1]
    assert saved[0] == first[0] and saved[3:5] == first[3:5] and saved[5] == first[5]+1
    checks['edit_keeps_id_date_owner_and_advances_revision'] = True
    submitted = '第一段记录保留下来。\n\n把废纸堆移到门边，下楼时一起带出去。'
    tab.locator('#id_text').fill(submitted)
    with tab.expect_response(lambda r:r.url==edit_url and r.request.method=='POST') as res:
        tab.get_by_role('button',name='保存修改',exact=True).click()
    assert res.value.status == 409 and tab.locator('#id_text').input_value() == submitted and rows()[-1] == saved
    comparison['stale_save_http'] = res.value.status
    comparison['stale_input_retained'] = True
    comparison['server_content_preserved'] = True
    checks['stale_edit_returns_409'] = True
    comparison['article_id'] = first[0]
    comparison['revision_after_first_edit'] = saved[5]
    if not new:
        tab.locator('.edit-conflict summary').click()
    tab.locator('.edit-conflict').screenshot(path=ev / 'conflict.png', animations='disabled')
    if new:
        assert tab.get_by_role('heading',name='服务器最新版本').is_visible()
        assert tab.get_by_role('heading',name='我刚提交的版本').is_visible()
        tab.set_viewport_size({'width':390,'height':844})
        snap(tab.locator('.edit-conflict'), 'conflict-mobile')
        assert tab.evaluate('document.documentElement.scrollWidth === innerWidth')
        tab.set_viewport_size({'width':1360,'height':900})
        tab.get_by_role('button',name='保存核对后的内容').click()
        assert tab.url == edit_url and rows()[-1] == saved and not tab.locator('[name=reviewed_version]').evaluate('(el)=>el.validity.valid')
        merged = saved[2] + '\n\n把废纸堆移到门边，下楼时一起带出去。'
        tab.locator('#id_text').fill(merged)
        tab.locator('[name=reviewed_version]').check()
        tab.get_by_role('button',name='保存核对后的内容').click()
        tab.wait_for_url(article_url)
        assert rows()[-1][2].replace('\r\n','\n') == merged.replace('\r\n','\n') and rows()[-1][5] == saved[5]+1
        snap(tab.locator('.article-text'), 'saved')
        comparison['can_review_and_save_without_reopening'] = True
        comparison['revision_after_review'] = rows()[-1][5]
    else:
        assert tab.get_by_role('link',name='重新打开编辑页').is_visible()
        comparison['can_review_and_save_without_reopening'] = False
    writer.goto(new_url)
    writer.locator('#id_title').fill('续写测试')
    writer.locator('#id_text').fill('刷新后找回这一段。')
    writer.wait_for_function("document.querySelector('[data-draft-status]').textContent.includes('本机草稿已保存')")
    writer.reload()
    writer.locator('[data-restore-draft]').click()
    assert writer.locator('#id_text').input_value() == '刷新后找回这一段。'
    checks['draft_recovered_after_reload'] = True
    replay = writer.locator('#article-editor [name=csrfmiddlewaretoken]').input_value()
    payload = {'csrfmiddlewaretoken': replay, 'title':'同一次提交', 'text':'这段文字只需发布一次。'}
    if new:
        payload['publish_key'] = writer.locator('#id_publish_key').input_value()
    count = len(rows())
    targets = [author.request.post(new_url, form=payload, max_redirects=0) for _ in range(2)]
    assert [x.status for x in targets] == [302,302]
    comparison['repeat_request_added_rows'] = len(rows())-count
    comparison['repeat_request_same_location'] = targets[0].headers['location'] == targets[1].headers['location']
    assert comparison['repeat_request_added_rows'] == (1 if new else 2)
    assert comparison['repeat_request_same_location'] is new
    writer.goto(url + '/?q=同一次提交')
    assert writer.locator('.post-entry').count() == comparison['repeat_request_added_rows']
    writer.locator('.post-list').screenshot(path=ev / 'repeated-posts.png', animations='disabled')
    other = browser.new_context(viewport={'width':390,'height':844})
    visitor = other.new_page()
    signup(visitor,url,'demo_reader')
    assert visitor.goto(edit_url).status == 403
    visitor.goto(new_url)
    csrf = visitor.locator('#article-editor [name=csrfmiddlewaretoken]').input_value()
    before = rows()
    denied = other.request.post(edit_url,form={'csrfmiddlewaretoken':csrf,'title':'未授权写入','text':'测试记录'},max_redirects=0)
    assert denied.status == 403 and rows() == before
    checks['other_author_get_post_denied_without_write'] = True
    visitor.goto(url+'/?q=绿萝&kind=demo')
    assert visitor.locator('.post-entry h3').all_text_contents() == ['给绿萝换水']
    checks['search_works_with_category'] = True
    for width in [320,390,900,1440]:
        visitor.set_viewport_size({'width':width,'height':850})
        visitor.goto(url+'/')
        assert visitor.evaluate('document.documentElement.scrollWidth === innerWidth')
        if new:
            assert visitor.get_by_role('link', name='项目源码 · GitHub').is_visible()
    checks['homepage_no_horizontal_overflow'] = [320,390,900,1440]
    if new:
        plain = browser.new_context(java_script_enabled=False)
        nojs = plain.new_page()
        login(nojs,url,'demo_writer')
        nojs.goto(new_url)
        nojs.locator('#id_title').fill('关闭脚本后发布')
        nojs.locator('#id_text').fill('用浏览器原生表单提交。')
        nojs.get_by_role('button',name='发布文章',exact=True).click()
        nojs.wait_for_url(re.compile(r'/posts/\d+/$'))
        assert rows()[-1][1] == '关闭脚本后发布'
        checks['no_javascript_publish'] = True
        plain.close()
    assert not errors, errors
    checks['no_page_errors'] = True
    return report

manage('migrate','--noinput')
manage('check')
manage('createsuperuser','--noinput','--email','demo_admin@example.invalid')
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0))
    port=sock.getsockname()[1]
url=f'http://127.0.0.1:{port}'
with (ev/(label+'-server.txt')).open('w',encoding='utf-8') as log:
    server=subprocess.Popen([sys.executable,'manage.py','runserver',f'127.0.0.1:{port}','--noreload'],
                            cwd=project,env=env,stdout=log,stderr=log)
    try:
        for _ in range(120):
            try:
                with urlopen(url,timeout=1): break
            except OSError:
                time.sleep(0.15)
        else: raise RuntimeError('Server did not start')
        with sync_playwright() as playwright:
            edge = args.edge_path or Path(os.environ.get('ProgramFiles(x86)', 'C:/Program Files (x86)')) / 'Microsoft/Edge/Application/msedge.exe'
            if edge.is_file():
                browser = playwright.chromium.launch(executable_path=edge, headless=True)
            else:
                browser = playwright.chromium.launch(channel='msedge', headless=True)
            report = run_check(browser, url)
            report['edge'] = browser.version
            browser.close()
        report['django'] = version('Django')
        report['playwright'] = version('playwright')
        report['verified_utc'] = datetime.now(timezone.utc).isoformat()
        report['post_rows'] = len(rows())
        report['python'] = sys.version.split()[0]
        (ev/(label+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False))
    finally:
        server.terminate()
        server.wait(timeout=10)
