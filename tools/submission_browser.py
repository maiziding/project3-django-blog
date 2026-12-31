"""Browser checks for the current submission, using temporary demo accounts."""
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

DEMO_PASSWORD = "Submission-check-64!"


def verify_browser_accounts(endpoint, target, output):
    def login(browser, username, *, mobile=False):
        context = browser.new_context(viewport={"width": 320 if mobile else 1280, "height": 844},
                                is_mobile=mobile, has_touch=mobile, java_script_enabled=False)
        page = context.new_page()
        page.goto(endpoint + "/posts/drafts/")
        page.locator("#id_username").fill(username)
        page.locator("#id_password").fill(DEMO_PASSWORD)
        page.locator("button[type=submit]").click()
        page.wait_for_url("**/posts/drafts/")
        return page

    with sync_playwright() as playwright:
        edge_path = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"
        chrome_path = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Google/Chrome/Application/chrome.exe"
        edge = playwright.chromium.launch(**({"executable_path": edge_path} if edge_path.is_file() else {"channel": "msedge"}))
        chrome = playwright.chromium.launch(**({"executable_path": chrome_path} if chrome_path.is_file() else {"channel": "chrome"}))
        try:
            writer = login(edge, "archive_demo", mobile=True)
            for title in ("验收草稿甲", "验收草稿乙"):
                writer.get_by_role("link", name="新写文章").click()
                writer.locator("#id_title").fill(title)
                writer.get_by_role("button", name="保存到账号").tap()
                writer.wait_for_url("**/posts/drafts/*/")
                writer.get_by_role("link", name="查看账号草稿列表").click()
                writer.wait_for_url("**/posts/drafts/")
            expect(writer.locator("time[datetime]")).to_have_count(2)
            writer.screenshot(path=output / "draft-list.png")

            desktop = login(chrome, "archive_demo")
            desktop.get_by_role("link", name="验收草稿甲").click()
            desktop.locator("#id_text").fill("验收发布正文。")
            desktop.get_by_role("button", name="发布文章").click()
            expect(desktop.get_by_role("heading", name="验收草稿甲")).to_be_visible()
            desktop.goto(endpoint + "/posts/drafts/")
            expect(desktop.get_by_role("link", name="验收草稿甲")).to_have_count(0)
            desktop.get_by_role("link", name="验收草稿乙").click()
            desktop.locator("#id_text").fill("验收续写正文。")
            desktop.get_by_role("button", name="保存到账号").click()
            expect(desktop.locator("#id_text")).to_have_value("验收续写正文。")

            other = login(chrome, "other_reader")
            expect(other.get_by_text("还没有保存到账号的草稿。")).to_be_visible()
            assert other.goto(desktop.url).status == 404

            detail = endpoint + target.get_absolute_url()
            duplicate = writer.context.new_page()
            writer.goto(detail)
            duplicate.goto(detail)
            for tab in (writer, duplicate):
                tab.get_by_role("button", name="加入稍后读").click()
                expect(tab.get_by_role("link", name="已加入稍后读")).to_be_visible()
            desktop.goto(endpoint + "/read-later/")
            expect(desktop.get_by_role("link", name=target.title, exact=True)).to_have_count(1)
            desktop.screenshot(path=output / "saved-chrome.png")
            other.goto(endpoint + "/read-later/")
            expect(other.get_by_role("link", name=target.title, exact=True)).to_have_count(0)
            return {"separate_browsers": ["Edge", "Chrome"], "drafts_before_publishing": 2,
                    "remaining_draft_edited": True, "other_draft_status": 404,
                    "cross_browser_saved_count": 1, "other_account_saved_count": 0}
        finally:
            chrome.close()
            edge.close()
