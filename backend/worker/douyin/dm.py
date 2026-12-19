"""抖音私信：发送，以及读取对方的回复。

这部分最依赖页面结构，SEL 里的选择器上线前需要在服务器上对照截图校准一次（见 README）。
"""
import logging

from playwright.sync_api import Page

from .browser import pause, shot

log = logging.getLogger(__name__)

SEL = {
    "dm_button": 'button:has-text("私信")',
    "editor": '[contenteditable="true"]',
    # 聊天窗口里每一条消息气泡；mine 用来区分是不是自己发的
    "bubble": '[class*="messageItem"], [class*="message-item"]',
    "bubble_mine_marker": ["isMe", "is-me", "self", "right"],
    "fail_hints": ["发送失败", "无法发送", "对方设置", "暂时无法", "操作频繁"],
}


def _open_chat(page: Page, sec_uid: str):
    page.goto(f"https://www.douyin.com/user/{sec_uid}", wait_until="domcontentloaded")
    pause(3, 5)
    btn = page.locator(SEL["dm_button"]).first
    btn.click()
    pause(2, 3)


def send_dm(page: Page, sec_uid: str, text: str) -> tuple[bool, str]:
    try:
        _open_chat(page, sec_uid)
        box = page.locator(SEL["editor"]).last
        box.click()
        for ch in text:
            box.type(ch, delay=60)   # 逐字输入，接近真人
        pause(0.8, 1.5)
        page.keyboard.press("Enter")
        pause(2, 4)
        body = page.inner_text("body", timeout=5000)
        for w in SEL["fail_hints"]:
            if w in body:
                shot(page, "dm-fail")
                return False, w
        if text[:10] not in body:
            shot(page, "dm-unverified")
            return False, "发送后没在聊天窗口里看到这条消息"
        return True, ""
    except Exception as e:  # noqa: BLE001
        shot(page, "dm-error")
        return False, str(e)[:200]


def read_incoming(page: Page, sec_uid: str) -> list[str]:
    """打开和某人的聊天，返回对方发来的消息文字（按时间顺序）。"""
    try:
        _open_chat(page, sec_uid)
        bubbles = page.locator(SEL["bubble"])
        texts = []
        for i in range(bubbles.count()):
            b = bubbles.nth(i)
            cls = (b.get_attribute("class") or "") + " " + (b.evaluate("e => e.parentElement?.className || ''") or "")
            if any(m in cls for m in SEL["bubble_mine_marker"]):
                continue
            t = b.inner_text().strip()
            if t:
                texts.append(t)
        return texts
    except Exception as e:  # noqa: BLE001
        shot(page, "dm-read-error")
        log.warning("读取私信失败 %s: %s", sec_uid, e)
        return []
