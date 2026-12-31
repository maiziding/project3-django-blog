from datetime import timedelta

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from html import unescape
import re
from urllib.parse import urljoin, urlsplit

from django.db import connection
from django.test import Client, override_settings
from django.test.utils import CaptureQueriesContext

from blogs.models import BlogPost

MODES = ("offset", "cursor", "cursor_notice")
CASES = ("unchanged", "insert_before", "insert_after", "delete_before",
         "delete_anchor", "delete_after", "mixed", "equal_time", "filter_miss")
START_URL = "/?q=%E6%B2%B3%E5%B2%B8"


def seed(author, start, count=24):
    BlogPost.objects.all().delete()
    rows = BlogPost.objects.bulk_create([
        BlogPost(owner=author, title=f"河岸 · R{n:02d}", text="旧石桥边的归档实验记录。")
        for n in range(1, count + 1)
    ])
    for index, row in enumerate(rows):
        row.date_added = start + timedelta(minutes=(index + 1) // 2)
    BlogPost.objects.bulk_update(rows, ["date_added"])
    return rows


def mutate(case, rows, author, start):
    deleted = {"delete_before": 1, "delete_anchor": 11, "delete_after": 15, "mixed": 1}.get(case)
    removed = rows[deleted].pk if deleted is not None else None
    if removed is not None:
        BlogPost.objects.filter(pk=removed).delete()
    dates = {"insert_before": start - timedelta(minutes=1),
             "insert_after": start + timedelta(days=1),
             "mixed": start - timedelta(minutes=1),
             "equal_time": rows[11].date_added,
             "filter_miss": start - timedelta(minutes=1)}
    inserted = None
    if case in dates:
        title = "山路 · 补录 X" if case == "filter_miss" else "河岸 · 补录 X"
        inserted = BlogPost.objects.create(
            owner=author, title=title, text="补充记录。", date_added=dates[case],
        )
    return removed, inserted


def extract_link(html, pattern):
    match = re.search(pattern, html)
    return unescape(match[1]) if match else None


def read(client, url):
    with CaptureQueriesContext(connection) as queries:
        response = client.get(url)
    assert response.status_code == 200, (url, response.status_code)
    html = response.content.decode()
    ids = [int(value) for value in re.findall(r'<article id="post-(\d+)"', html)]
    return ids, extract_link(html, r'<a rel="next" href="([^"]+)"'), html, len(queries)


def follow_notice(client, url, html, inserted):
    link = extract_link(html, r'<a href="([^"]+)">查看补录</a>')
    if not link:
        return False, False
    assert inserted is not None
    ids, _, panel, _ = read(client, urljoin(url, link))
    assert ids == [int(value) for value in re.findall(r'<article id="post-(\d+)"', html)]
    detail_link = extract_link(panel, rf'<li id="post-{inserted.pk}"[^>]*>\s*<a href="([^"]+)"')
    assert detail_link
    _, _, detail, _ = read(client, detail_link)
    assert inserted.title in detail
    back = extract_link(detail, r'<a[^>]*href="([^"]+)"[^>]*>返回搜索结果</a>')
    assert back and urlsplit(back).fragment == f"post-{inserted.pk}"
    _, _, returned, _ = read(client, back)
    assert re.search(rf'<li id="post-{inserted.pk}"[^>]*>', returned)
    return True, True


def measure(author, start):
    results = []
    for case in CASES:
        for mode in MODES:
            rows = seed(author, start)
            labels = {row.pk: f"R{n:02d}" for n, row in enumerate(rows, 1)}
            client = Client()
            url = START_URL + ("&paging=offset" if mode == "offset" else "")
            with override_settings(BLOG_ARCHIVE_BACKFILL=mode == "cursor_notice"):
                first, next_link, _, initial_queries = read(client, url)
                assert first == [row.pk for row in rows[:12]]
                removed, inserted = mutate(case, rows, author, start)
                if inserted:
                    labels[inserted.pk] = "X"
                pages = [first]
                notices, opened = False, False
                later_queries = []
                while next_link:
                    url = urljoin(url, next_link)
                    ids, next_link, html, query_count = read(client, url)
                    pages.append(ids)
                    later_queries.append(query_count)
                    found, opened_now = follow_notice(client, url, html, inserted)
                    notices |= found
                    opened |= opened_now
                    assert len(pages) <= 4
                counts = Counter(pk for page in pages for pk in page)
                duplicates = [labels[pk] for pk, count in counts.items() if count > 1]
                missing = [labels[pk] for pk in labels if pk not in counts and pk != removed and labels[pk] != "X"]
                x_main = inserted is not None and inserted.pk in counts
                results.append({
                    "case": case, "mode": mode, "duplicate": duplicates,
                    "missing_survivor": missing, "new_x_in_main": x_main,
                    "new_x_notice_shown": notices, "new_x_detail_and_return": opened,
                    "pages": [[labels[pk] for pk in page] for page in pages],
                    "deleted": labels.get(removed), "query_counts": [initial_queries, *later_queries],
                })
                assert duplicates == (["R12"] if mode == "offset" and case == "insert_before" else [])
                assert missing == (["R13"] if mode == "offset" and case in {"delete_before", "delete_anchor"} else [])
                assert x_main == (case in {"insert_after", "equal_time"})
                assert opened == notices == (mode == "cursor_notice" and case in {"insert_before", "mixed"}), results[-1]
    return results



def insert_second_page_supplement(rows, author):
    return BlogPost.objects.create(
        owner=author, title="河岸 · 第二页补录 X", text="补在已读的 R18 与 R19 之间。",
        date_added=rows[17].date_added + timedelta(seconds=30),
    )


def measure_retention(author, start):
    results = []
    for mode, retain in (("previous", False), ("retained", True)):
        rows = seed(author, start, count=48)
        client = Client()
        with override_settings(BLOG_ARCHIVE_RETAIN_SUPPLEMENTS=retain):
            def onwards(response):
                return "/" + extract_link(response.content.decode(), r'<a rel="next" href="([^"]+)"')

            first = client.get(START_URL + "&month=2026-12")
            second = client.get(onwards(first))
            item = insert_second_page_supplement(rows, author)
            third = client.get(onwards(second))
            fourth_url = onwards(third)
            fourth = client.get(fourth_url)
            primary = [post.pk for page in (first, second, third, fourth) for post in page.context["posts"]]
            assert primary == [row.pk for row in rows]
            assert third.context["backfill_count"] == 1
            assert fourth.context["backfill_count"] == int(retain)
            opened = unread_after_open = None
            if retain:
                shown = client.get(urljoin(fourth_url, fourth.context["backfill_url"]))
                assert list(shown.context["backfill_page"]) == [item]
                detail = client.get(item.get_absolute_url(), {"archive": shown.context["backfill_query"]})
                returned = client.get(detail.context["archive_return_url"].split("#")[0])
                opened = returned.context["opened_supplement"] == item
                unread_after_open = returned.context["backfill_count"]
                assert opened and unread_after_open == 0
                assert client.get(fourth_url).context["backfill_count"] == 0
                assert client.get(START_URL + "&month=2026-12&kind=normal").context["backfill_count"] == 0
                # A copied cursor cannot access the current browser's pending list.
                assert Client().get(fourth_url).context["backfill_count"] == 0
            results.append({
                "mode": mode, "page_3_unopened": third.context["backfill_count"],
                "page_4_unopened": fourth.context["backfill_count"], "primary_articles": len(primary),
                "duplicates": 0, "missing": 0, "opened_on_page_4": opened,
                "unopened_after_open": unread_after_open,
            })
    return {"original_articles": 48, "inserted_between": ["R18", "R19"], "comparison": results}


def browser_notice(endpoint, output, author, start, *, late=False, retain_test=False):
    import os
    from pathlib import Path
    from playwright.sync_api import sync_playwright

    rows = seed(author, start, count=48 if retain_test else (36 if late else 24))
    viewport = {"width": 320 if late else 390, "height": 844}
    with sync_playwright() as playwright:
        edge = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"
        opts = {"executable_path": edge} if edge.is_file() else {"channel": "msedge"}
        browser = playwright.chromium.launch(headless=True, **opts)
        page = browser.new_page(viewport=viewport, is_mobile=True,
                                has_touch=True, device_scale_factor=1, java_script_enabled=False)
        page.goto(endpoint + START_URL + ("&month=2026-12" if late else ""))
        next_page = page.get_by_role("link", name="下一页")
        if late:
            next_page.tap()
            assert page.locator(".post-list article").first.get_attribute("id") == f"post-{rows[12].pk}"
        with ThreadPoolExecutor(max_workers=1) as executor:
            if late:
                inserted = executor.submit(insert_second_page_supplement, rows, author).result()
            else:
                _, inserted = executor.submit(mutate, "insert_before", rows, author, start).result()
        page.get_by_role("link", name="下一页").tap()
        page.get_by_role("heading", name="已读区有 1 篇新补录").wait_for()
        if retain_test:
            page.screenshot(path=output / "page-3-unopened.png")
            next_page.tap()
            page.get_by_role("heading", name="已读区有 1 篇新补录").wait_for()
        primary = page.locator(".post-list article").evaluate_all("(nodes) => nodes.map(n => n.id)")
        assert primary[0] == f"post-{rows[36 if retain_test else (24 if late else 12)].pk}"
        assert f"post-{inserted.pk}" not in primary
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        page.screenshot(path=output / "notice-mobile.png")
        page.get_by_role("link", name="查看补录").tap()
        page.get_by_role("link", name=inserted.title).wait_for()
        page.screenshot(path=output / "expanded-mobile.png")
        page.get_by_role("link", name=inserted.title).tap()
        page.get_by_role("heading", name=inserted.title).wait_for()
        page.screenshot(path=output / "detail-mobile.png")
        page.get_by_role("link", name="返回搜索结果").first.tap()
        page.wait_for_url(lambda url: urlsplit(url).fragment == f"post-{inserted.pk}")
        page.get_by_role("link", name=inserted.title).wait_for()
        if late:
            assert "month=2026-12" in page.url
        if retain_test:
            assert page.get_by_role("heading", name="本次补录已查看").is_visible()
        page.screenshot(path=output / "returned-mobile.png")
        page.get_by_role("link", name="收起补录，继续阅读").tap()
        page.wait_for_url(lambda url: urlsplit(url).fragment == "archive")
        assert page.locator(".post-list article").evaluate_all("(nodes) => nodes.map(n => n.id)") == primary
        version = browser.version
        browser.close()
        return {"viewport": list(viewport.values()), "touch_emulation": True, "javascript": False,
                "browser": version, "original_articles": len(rows),
                "inserted_between": ["R18", "R19"] if late else None,
                "opened_from_notice": True, "no_horizontal_overflow": True,
                "skipped_page_3_and_opened_page_4": retain_test,
                "returned_to_post": True, "same_primary_ids": True}
