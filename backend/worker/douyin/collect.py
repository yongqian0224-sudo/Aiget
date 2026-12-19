"""搜索视频、读评论区。

做法：打开抖音网页，同时监听页面自己请求的数据接口（搜索、评论列表），直接拿接口返回的 JSON，
比解析页面元素稳定。接口地址如果变了，改 SEARCH_APIS / COMMENT_API 即可。
"""
import logging
import time
from datetime import datetime
from urllib.parse import quote

from playwright.sync_api import Page

from .browser import pause, shot

log = logging.getLogger(__name__)

SEARCH_APIS = ["/aweme/v1/web/search/item/", "/aweme/v1/web/general/search/"]
COMMENT_API = "/aweme/v1/web/comment/list/"
MAX_VIDEO_AGE_DAYS = 60


def search_videos(page: Page, keyword: str, limit: int) -> list[dict]:
    found: dict[str, dict] = {}

    def on_resp(resp):
        if not any(a in resp.url for a in SEARCH_APIS):
            return
        try:
            data = resp.json()
        except Exception:  # noqa: BLE001
            return
        for item in (data.get("data") or data.get("aweme_list") or []):
            aw = item.get("aweme_info") or item
            vid = str(aw.get("aweme_id") or "")
            if not vid:
                continue
            found[vid] = {
                "id": vid,
                "title": (aw.get("desc") or "")[:300],
                "comments": int((aw.get("statistics") or {}).get("comment_count") or 0),
                "create_time": int(aw.get("create_time") or 0),
                "author": (aw.get("author") or {}).get("nickname", ""),
            }

    page.on("response", on_resp)
    try:
        page.goto(f"https://www.douyin.com/search/{quote(keyword)}?type=video", wait_until="domcontentloaded")
        pause(4, 6)
        for _ in range(3):
            page.mouse.wheel(0, 2500)
            pause(2, 3)
    finally:
        page.remove_listener("response", on_resp)
    if not found:
        shot(page, "search-empty")
    now = time.time()
    vids = [v for v in found.values()
            if v["comments"] >= 3 and (not v["create_time"] or now - v["create_time"] < MAX_VIDEO_AGE_DAYS * 86400)]
    vids.sort(key=lambda v: v["comments"], reverse=True)
    return vids[:limit]


def video_comments(page: Page, video_id: str, max_pages: int) -> list[dict]:
    out: dict[str, dict] = {}

    def on_resp(resp):
        if COMMENT_API not in resp.url:
            return
        try:
            data = resp.json()
        except Exception:  # noqa: BLE001
            return
        for c in data.get("comments") or []:
            user = c.get("user") or {}
            cid = str(c.get("cid") or "")
            if not cid or not user.get("sec_uid"):
                continue
            out[cid] = {
                "cid": cid,
                "text": (c.get("text") or "").strip(),
                "time": datetime.utcfromtimestamp(int(c.get("create_time") or 0)) if c.get("create_time") else None,
                "ip": c.get("ip_label") or "",
                "nickname": user.get("nickname", ""),
                "sec_uid": user["sec_uid"],
            }

    page.on("response", on_resp)
    try:
        page.goto(f"https://www.douyin.com/video/{video_id}", wait_until="domcontentloaded")
        pause(4, 6)
        # 评论区在右侧，鼠标移过去滚动加载更多
        page.mouse.move(1150, 500)
        for _ in range(max_pages):
            page.mouse.wheel(0, 3000)
            pause(1.5, 3)
    finally:
        page.remove_listener("response", on_resp)
    return list(out.values())
