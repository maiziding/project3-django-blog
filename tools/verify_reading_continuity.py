"""Reproduce mobile reading tasks and controlled list mutations in isolated SQLite."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
from html import unescape
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import tempfile
from urllib.parse import parse_qs, urljoin, urlsplit
from urllib.request import urlopen
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("project", type=Path)
parser.add_argument("phase", choices=["mobile-before", "mobile-after", "mutations", "backfill", "backfill-mobile", "backfill-direct-mobile", "backfill-retention", "backfill-retention-mobile", "submission-mobile"])
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
root = args.project.resolve()
output = args.out.resolve()
output.mkdir(parents=True, exist_ok=False)
os.chdir(root)
sys.path.insert(0, str(root))

with tempfile.TemporaryDirectory(prefix="reading-proof-", ignore_cleanup_errors=True) as directory:
    temp = Path(directory)
    sys.path.insert(0, str(temp))
    (temp / "reading_proof_settings.py").write_text(
        "from Blog.settings import *\n"
        f"DATABASES['default']['NAME'] = {str(temp / 'reading.sqlite3')!r}\n"
        "LOGGING['handlers']['file'] = {'class': 'logging.NullHandler'}\n",
        encoding="utf-8",
    )
    os.environ.update(DJANGO_SETTINGS_MODULE="reading_proof_settings",
                      DJANGO_ALLOWED_HOSTS="testserver,localhost,127.0.0.1",
                      DJANGO_SECRET_KEY=secrets.token_urlsafe(40), DJANGO_DEBUG="1")
    import django
    django.setup()
    from django.contrib.auth import get_user_model
    from django.core.management import call_command
    from django.db import connection
    from django.test import Client
    from blogs.models import BlogPost

    call_command("migrate", verbosity=0, interactive=False)
    author = get_user_model().objects.create_user("archive_demo")
    if args.phase == "submission-mobile":
        from submission_browser import DEMO_PASSWORD
        author.set_password(DEMO_PASSWORD)
        author.save(update_fields=["password"])
        get_user_model().objects.create_user("other_reader", password=DEMO_PASSWORD)
    start = datetime(2026, 12, 1, 2, tzinfo=timezone.utc)

    def mobile_seed():
        names = ["旧桥下的水痕", "沿着石阶往下走", "雨天的临河小巷", "河湾的晚风",
                 "石桥边的旧路牌", "回程遇见冬鸟", "记下水边的树影", "拐到沿岸的小路"]
        rows = []
        for i in range(1, 33):
            title = f"河岸 · {names[(i-1)%8]} {i:02d}"
            if i == 20:
                title = "河岸 · 石桥边的旧路牌"
            rows.append(BlogPost(owner=author, title=title,
                                 text="经过旧石桥时，水退到了下面两级台阶。桥栏旁还留着一块褪色的路牌。"))
        rows = BlogPost.objects.bulk_create(rows)
        for i, row in enumerate(rows):
            row.date_added = start + timedelta(days=i//3 if i < 24 else 31 + i//3)
        BlogPost.objects.bulk_update(rows, ["date_added"])
        return rows[19]

    def browser_task(endpoint, target, updated):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as playwright:
            edge = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"
            opts = {"executable_path": edge} if edge.is_file() else {"channel": "msedge"}
            browser = playwright.chromium.launch(headless=True, **opts)
            page = browser.new_page(viewport={"width":390, "height":844}, is_mobile=True,
                                    has_touch=True, device_scale_factor=1, java_script_enabled=False)
            page.goto(endpoint)
            page.get_by_role("searchbox").fill("河岸")
            page.get_by_role("button", name="搜索").tap()
            page.get_by_role("link", name="下一页").tap()
            page.wait_for_url(lambda url: ("cursor" if updated else "page") in parse_qs(urlsplit(url).query))
            search_url = page.url
            locator = page.get_by_role("link", name=target.title, exact=True)
            locator.scroll_into_view_if_needed()
            page.screenshot(path=output/"search-page-2.png")
            locator.tap()
            page.wait_for_url(re.compile(r"/posts/\d+/"))
            page.get_by_role("heading", name=target.title, exact=True).wait_for()
            page.screenshot(path=output/"detail.png")
            label = "返回搜索结果" if updated else "返回全部文章"
            page.get_by_role("link", name=label, exact=True).first.tap()
            page.wait_for_url(lambda url: urlsplit(url).path == "/")
            return_url = page.url
            restored = parse_qs(urlsplit(return_url).query) == parse_qs(urlsplit(search_url).query)
            target_at_anchor = urlsplit(return_url).fragment == f"post-{target.pk}"
            return_box = page.get_by_role("link", name=target.title, exact=True).count()
            in_view = False
            if return_box:
                box = page.get_by_role("link", name=target.title, exact=True).bounding_box()
                in_view = bool(box and 0 <= box["y"] and box["y"]+box["height"] <= 844)
            assert restored is updated and target_at_anchor is updated and in_view is updated, (restored,target_at_anchor,in_view)
            page.screenshot(path=output/"after-return.png")
            result = {"viewport":[390,844], "mobile_emulation":True, "javascript":False,
                      "browser":browser.version, "query_restored":restored, "target_anchor":target_at_anchor,
                      "target_in_viewport":in_view, "search_parameters":sorted(parse_qs(urlsplit(search_url).query)),
                      "return_parameters":sorted(parse_qs(urlsplit(return_url).query)),
                      "target_title":target.title, "return_control":label}
            if updated:
                page.goto(endpoint)
                page.locator(".search-options summary").tap()
                page.locator("#id_month").fill("2026-12")
                page.get_by_role("button", name="搜索").tap()
                page.wait_for_url(lambda url: "month=2026-12" in url)
                page.screenshot(path=output/"month-results.png")
                page.get_by_role("link", name="下一页").tap()
                page.wait_for_url(lambda url: "cursor=" in url and "month=2026-12" in url)
                assert page.locator(".post-entry").count()==12
                assert page.get_by_role("link", name="下一页").count()==0
                assert page.get_by_role("link", name=target.title, exact=True).count()==1
                result["month_results"] = 24
                result["month_second_page"] = 12
            browser.close()
            return result

    def mutation_task():
        names = ["unchanged","insert_before","insert_after","delete_before","delete_anchor","delete_after"]
        case_results = []
        for name in names:
            for mode in ["offset","cursor"]:
                BlogPost.objects.all().delete()
                rows=BlogPost.objects.bulk_create([
                    BlogPost(owner=author,title=f"文章 R{n:02d}",text="动态分页的可重复样本。")
                    for n in range(1,25)
                ])
                # 两篇共用位置时间，第 12 和第 13 篇也处于同一时刻。
                for i,row in enumerate(rows):
                    row.date_added=start+timedelta(minutes=(i+1)//2)
                BlogPost.objects.bulk_update(rows,["date_added"])
                info={r.pk:f"R{i+1:02d}" for i,r in enumerate(rows)}
                def read(url):
                    response=Client().get(url)
                    assert response.status_code==200
                    html=response.content.decode()
                    ids=[int(x) for x in re.findall(r'<article id="post-(\d+)"',html)]
                    nxt=re.search(r'<a rel="next" href="([^"]+)"',html)
                    return ids, unescape(nxt[1]) if nxt else None
                page_one, next_url=read("/?paging="+mode)
                assert page_one==[r.pk for r in rows[:12]]
                removed=None
                inserted=None
                if name.startswith("insert"):
                    inserted=BlogPost.objects.create(owner=author,title="新插入 X",text="实验变化")
                    date=start-timedelta(minutes=1) if name=="insert_before" else start+timedelta(days=1)
                    BlogPost.objects.filter(pk=inserted.pk).update(date_added=date)
                    info[inserted.pk]="X"
                elif name.startswith("delete"):
                    removed=rows[{"delete_before":1,"delete_anchor":11,"delete_after":15}[name]].pk
                    BlogPost.objects.filter(pk=removed).delete()
                all_seen=page_one[:]
                after_pages=[]
                while next_url:
                    ids,next_url=read(urljoin("/",next_url))
                    after_pages.append([info[k] for k in ids])
                    all_seen+=ids
                    assert len(after_pages)<5
                expected={r.pk for r in rows if r.pk!=removed}
                repeated=sorted({k for k in all_seen if all_seen.count(k)>1})
                missing=sorted(expected-set(all_seen))
                case_results.append({"case":name,"mode":mode,
                                     "page_1":[info[i] for i in page_one],"later_pages":after_pages,
                                     "duplicate":[info[i] for i in repeated],
                                     "missing_survivor":[info[i] for i in missing],
                                     "deleted":info.get(removed), "new_x_seen":inserted.pk in all_seen if inserted else None})
        return case_results

    if args.phase == "mutations":
        result={"cases":mutation_task(),"fixture_size":24,"page_size":12}
    elif args.phase == "backfill":
        from backfill_cases import measure
        result = {"cases": measure(author, start), "fixture_size": 24, "page_size": 12}
    elif args.phase == "backfill-retention":
        from django.test.utils import setup_test_environment
        from backfill_cases import measure_retention
        setup_test_environment()
        result = measure_retention(author, start)
    else:
        notice_phases = ("backfill-mobile", "backfill-direct-mobile", "backfill-retention-mobile")
        target = None if args.phase in notice_phases else mobile_seed()
        with closing(socket.socket()) as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        endpoint=f"http://127.0.0.1:{port}"
        env=os.environ | {"PYTHONPATH":str(temp)}
        with (temp/"server.log").open("w", encoding="utf-8") as log:
            server=subprocess.Popen([sys.executable,"manage.py","runserver",f"127.0.0.1:{port}","--noreload"],
                                    cwd=root,env=env,stdout=log,stderr=log)
            try:
                for _ in range(120):
                    try:
                        with urlopen(endpoint,timeout=1):
                            break
                    except OSError:
                        time.sleep(.15)
                else:
                    raise RuntimeError("Test server did not start")
                if args.phase in notice_phases:
                    from backfill_cases import browser_notice
                    result = browser_notice(endpoint, output, author, start,
                                            late=args.phase != "backfill-mobile",
                                            retain_test=args.phase == "backfill-retention-mobile")
                elif args.phase == "submission-mobile":
                    from submission_browser import verify_browser_accounts
                    result = verify_browser_accounts(endpoint, target, output)
                else:
                    result = browser_task(endpoint, target, args.phase=="mobile-after")
            finally:
                server.terminate()
                server.wait(timeout=10)
    connection.close()
    (output/"observations.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",
                                            encoding="utf-8",newline="\n")
    if args.phase == "backfill":
        print("24 posts, 12 per page, 3 modes x 9 scenarios = 27 cases")
        for row in result["cases"]:
            if row["duplicate"] or row["missing_survivor"] or row["new_x_notice_shown"]:
                print(row["case"], row["mode"], "duplicate:", row["duplicate"],
                      "missing:", row["missing_survivor"], "X via notice:", row["new_x_detail_and_return"])
        print("All 27 cases passed; observations.json saved.")
    else:
        print(json.dumps(result, ensure_ascii=False))
