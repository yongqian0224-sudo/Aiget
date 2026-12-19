"""云端浏览器：每个用户一个独立的 Chromium 登录目录，抖音登录状态保存在里面。"""
import logging
import os
import random
import time
from contextlib import contextmanager
from datetime import datetime

import redis
from playwright.sync_api import Page, sync_playwright

from app.config import settings

log = logging.getLogger(__name__)
r = redis.Redis.from_url(settings.redis_url, decode_responses=True)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


class BrowserBusy(Exception):
    """同一个用户的浏览器正在被别的任务使用。"""


@contextmanager
def open_browser(user_id: int):
    lock = r.lock(f"browser:{user_id}", timeout=1800, blocking_timeout=10)
    if not lock.acquire():
        raise BrowserBusy()
    pw = sync_playwright().start()
    profile = os.path.join(settings.browser_profile_dir, str(user_id))
    os.makedirs(profile, exist_ok=True)
    ctx = pw.chromium.launch_persistent_context(
        user_data_dir=profile,
        headless=settings.headless,
        viewport={"width": 1366, "height": 860},
        locale="zh-CN",
        timezone_id="Asia/Shanghai",
        user_agent=UA,
        args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.set_default_timeout(20000)
    try:
        yield page
    finally:
        try:
            ctx.close()
        finally:
            pw.stop()
            try:
                lock.release()
            except Exception:  # noqa: BLE001
                pass


def logged_in(page: Page) -> bool:
    cookies = page.context.cookies("https://www.douyin.com")
    return any(c["name"] in ("sessionid", "sessionid_ss") and c["value"] for c in cookies)


def pause(a: float = 1.0, b: float = 3.0):
    """随机停顿，模拟真人操作节奏。"""
    time.sleep(random.uniform(a, b))


def shot(page: Page, name: str) -> str:
    """出错时截图，方便排查。文件在 /data/debug 下。"""
    os.makedirs(settings.debug_dir, exist_ok=True)
    path = os.path.join(settings.debug_dir, f"{datetime.now():%m%d-%H%M%S}-{name}.png")
    try:
        page.screenshot(path=path, full_page=False)
    except Exception as e:  # noqa: BLE001
        log.warning("截图失败: %s", e)
    return path
