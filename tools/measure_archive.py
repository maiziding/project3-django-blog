"""Measure the archive with deterministic data in a temporary SQLite database."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from urllib.parse import parse_qs, urlparse

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("project", type=Path)
parser.add_argument("mode", choices=["before", "after"])
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--browser", action="store_true")
parser.add_argument("--layout-only", action="store_true", help="Use the new layout without the 12-post limit")
args = parser.parse_args()
project = args.project.resolve()
if args.layout_only and (args.mode != "after" or args.browser):
    parser.error("--layout-only requires after and runs without browser screenshots")
if not (project / "manage.py").is_file():
    parser.error("project must contain manage.py")
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=False)
sys.path.insert(0, str(project))
os.chdir(project)

with tempfile.TemporaryDirectory(prefix="archive-proof-", ignore_cleanup_errors=True) as directory:
    temp = Path(directory)
    sys.path.insert(0, str(temp))
    (temp / "archive_study_settings.py").write_text(
        "from Blog.settings import *\n"
        f"DATABASES['default']['NAME'] = {str(temp / 'study.sqlite3')!r}\n"
        "LOGGING['handlers']['file'] = {'class': 'logging.NullHandler'}\n",
        encoding="utf-8",
    )
    os.environ.update(DJANGO_SETTINGS_MODULE="archive_study_settings",
                      DJANGO_ALLOWED_HOSTS="testserver,localhost,127.0.0.1",
                      DJANGO_SECRET_KEY=secrets.token_urlsafe(40), DJANGO_DEBUG="1")
    import django
    django.setup()
    from django.contrib.auth import get_user_model
    from django.core.management import call_command
    from django.db import connection
    from django.test import Client
    from django.test.utils import CaptureQueriesContext
    from blogs.models import BlogPost
    if args.layout_only:
        from blogs import views
        views.ARCHIVE_PAGE_SIZE = 10_000

    call_command("migrate", verbosity=0, interactive=False)
    author = get_user_model().objects.create_user("archive_demo")
    stamp = datetime(2026, 12, 8, 2, 0, tzinfo=timezone.utc)
    names = ["绕过旧桥", "沿着石阶下去", "水面上的倒影", "树影移过路牌",
             "雨停在午后", "长椅旁的旧地图", "带回一片银杏", "骑车经过集市"]
    paragraphs = ["走到桥边时，河水刚退过石阶。看了几分钟水面，再绕到另一侧回去。",
                  "石阶还有点湿。沿着护栏走下去，能看到被水洗过的灰色鹅卵石。",
                  "对岸树梢映在水里。风一吹，倒影就从一条线碎成许多小块。",
                  "一棵树正好挡住午后的太阳。等影子移开，旧路牌上的字才显出来。"]

    def seed(size):
        BlogPost.objects.all().delete()
        items = BlogPost.objects.bulk_create([
            BlogPost(owner=author, title=f"{names[(i-1)%8]}{' · 河岸' if i%2 else ''} {i:03d}",
                     text=paragraphs[(i-1)%4], is_demo=(i%5 == 0))
            for i in range(1, size+1)
        ])
        for i, item in enumerate(items):
            item.date_added = stamp + timedelta(days=i//8)
        BlogPost.objects.bulk_update(items, ["date_added"])
        return items

    size_results = []
    for size in [0, 12, 13, 48, 192]:
        seed(size)
        with CaptureQueriesContext(connection) as queries:
            response = Client().get("/", {"paging": "offset"} if args.mode == "after" else {})
        assert response.status_code == 200
        nodes = response.content.count(b'class="post-entry"')
        assert nodes == (size if args.mode == "before" or args.layout_only else min(size, 12))
        size_results.append({"posts": size, "article_nodes": nodes, "html_bytes": len(response.content),
                             "sql_queries": len(queries), "row_limit": any("LIMIT 12" in q["sql"] for q in queries)})

    articles = seed(48)
    controls = {"title_rows": 48}
    if args.mode == "after" and not args.layout_only:
        ids = re.compile(rb'<article id="post-(\d+)"')
        seen = []
        client = Client()
        for i in range(1, 5):
            page_ids = [int(pk) for pk in ids.findall(client.get("/", {"page": i}).content)]
            assert len(page_ids) == 12
            seen.extend(page_ids)
        assert seen == [x.pk for x in articles]
        filtered = {"q": "河岸", "kind": "normal"}
        rendered = client.get("/", filtered | {"page": 2})
        filtered_ids = [int(pk) for pk in ids.findall(rendered.content)]
        expected = [x.pk for x in articles if "河岸" in x.title and not x.is_demo]
        assert len(expected) == 19 and filtered_ids == expected[12:]
        assert ids.findall(client.get("/", {"page": "bad"}).content) == ids.findall(client.get("/", {"paging": "offset"}).content)
        assert [int(pk) for pk in ids.findall(client.get("/", {"page": 999}).content)] == seen[-12:]
        controls.update({"pages": 4, "unique_reachable_posts": len(set(seen)),
                         "filtered_total": len(expected), "page_2_filter_results": len(filtered_ids),
                         "invalid_page_falls_back": True})

    if args.browser:
        from playwright.sync_api import sync_playwright
        with closing(socket.socket()) as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = os.environ | {"PYTHONPATH": str(temp)}
        endpoint = f"http://127.0.0.1:{port}"
        with (temp / "server.log").open("w", encoding="utf-8") as log:
            server = subprocess.Popen([sys.executable, "manage.py", "runserver",
                                       f"127.0.0.1:{port}", "--noreload"],
                                      cwd=project, env=env, stdout=log, stderr=log)
            try:
                for _ in range(120):
                    try:
                        with urlopen(endpoint, timeout=1):
                            break
                    except OSError:
                        time.sleep(.15)
                else:
                    raise RuntimeError("Archive test server did not start")
                with sync_playwright() as playwright:
                    edge = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"
                    args_browser = {"executable_path": edge} if edge.is_file() else {"channel": "msedge"}
                    browser = playwright.chromium.launch(headless=True, **args_browser)
                    page = browser.new_page(viewport={"width": 1360, "height": 900}, java_script_enabled=False)
                    page.goto(endpoint + ("/?paging=offset" if args.mode == "after" else "/"), wait_until="load")
                    assert page.get_by_role("link", name="项目源码 · GitHub").get_attribute("href") == \
                        "https://github.com/maiziding/project3-django-blog"
                    page.screenshot(path=out / "desktop.png")
                    page.set_viewport_size({"width": 390, "height": 844})
                    page.screenshot(path=out / "mobile.png")
                    assert page.locator("html").evaluate("(el) => el.scrollWidth === innerWidth")
                    if args.mode == "after":
                        page.goto(endpoint + "/?q=河岸&kind=normal&paging=offset", wait_until="load")
                        previous = page.get_by_role("link", name="上一页")
                        assert previous.count() == 0
                        page.get_by_role("link", name="下一页").click()
                        assert parse_qs(urlparse(page.url).query) == {"q": ["河岸"], "kind": ["normal"], "paging": ["offset"], "page": ["2"]}
                        assert page.locator(".post-entry").count() == 7
                        assert page.get_by_role("link", name="下一页").count() == 0
                        page.locator(".archive-pagination").screenshot(path=out / "filtered-pagination.png")
                        controls["no_javascript_filtered_navigation"] = True
                    browser.close()
            finally:
                server.terminate()
                server.wait(timeout=10)

    connection.close()
    evidence = {"mode": "layout-only" if args.layout_only else args.mode, "rows": size_results, "controls": controls,
                "desktop_viewport": [1360, 900], "mobile_viewport": [390, 844],
                "django": django.get_version(), "python": sys.version.split()[0]}
    (out / "measurements.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8", newline="\n")
    print(json.dumps(evidence, ensure_ascii=False))
