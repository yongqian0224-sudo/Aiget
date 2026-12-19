"""抖音网页版登录：手机号 + 验证码，必要时显示人脸验证二维码给用户扫码。

注意：抖音页面经常改版。下面 SEL 里的文字和选择器是按当前网页版写的，
如果登录卡住，看 /data/debug 里的截图，对照页面改 SEL 即可。
遇到滑块等人机验证时，本程序不会去破解，会把状态设为 failed 并提示用户稍后重试。
"""
import base64
import logging
import time
from typing import Callable

from playwright.sync_api import Page

from .browser import logged_in, pause, r, shot

log = logging.getLogger(__name__)

SEL = {
    "login_btn_text": "登录",
    "code_tab_text": "验证码登录",
    "phone_input": 'input[placeholder*="手机号"]',
    "send_code_text": "获取验证码",
    "code_input": 'input[placeholder*="验证码"]',
    "submit_btn": 'button:has-text("登录")',
    "qr_hints": ["扫码", "人脸", "身份验证", "安全验证"],
    "captcha_hints": ["拖动", "滑块", "请完成下列验证"],
    "nickname": '[data-e2e="user-info"] span',
}

CODE_WAIT_S = 300
QR_WAIT_S = 300


def login(page: Page, user_id: int, phone: str, set_status: Callable[[str, str, str | None], None]) -> str:
    """返回抖音昵称；失败抛出 RuntimeError。set_status(status, note, qr_png_base64)"""
    page.goto("https://www.douyin.com/", wait_until="domcontentloaded")
    pause(3, 5)
    if logged_in(page):
        return _nickname(page)

    page.get_by_text(SEL["login_btn_text"], exact=True).first.click()
    pause(2, 3)
    tab = page.get_by_text(SEL["code_tab_text"])
    if tab.count():
        tab.first.click()
        pause(1, 2)
    page.locator(SEL["phone_input"]).first.fill(phone)
    pause(0.5, 1.2)
    page.get_by_text(SEL["send_code_text"]).first.click()
    pause(2, 3)
    if _has_any(page, SEL["captcha_hints"]):
        shot(page, f"captcha-{user_id}")
        raise RuntimeError("抖音要求人机验证，请过几分钟再试")

    set_status("need_code", "验证码已发到你的抖音绑定手机，请在页面上填写", None)
    code = _wait_code(user_id)
    if not code:
        raise RuntimeError("5 分钟内没有收到验证码，请重新开始授权")
    page.locator(SEL["code_input"]).first.fill(code)
    pause(0.5, 1.0)
    page.locator(SEL["submit_btn"]).last.click()

    deadline = time.time() + QR_WAIT_S
    qr_sent = False
    while time.time() < deadline:
        pause(2, 3)
        if logged_in(page):
            return _nickname(page)
        if not qr_sent and _has_any(page, SEL["qr_hints"]):
            png = page.screenshot(full_page=False)
            set_status("need_qr", "抖音要求验证本人：请用抖音 App 扫描下方二维码完成人脸验证",
                       base64.b64encode(png).decode())
            qr_sent = True
        if _has_any(page, SEL["captcha_hints"]):
            shot(page, f"captcha-{user_id}")
            raise RuntimeError("抖音要求人机验证，请过几分钟再试")
    shot(page, f"login-timeout-{user_id}")
    raise RuntimeError("登录超时，请重新开始授权")


def _wait_code(user_id: int) -> str | None:
    end = time.time() + CODE_WAIT_S
    while time.time() < end:
        code = r.get(f"dy:code:{user_id}")
        if code:
            r.delete(f"dy:code:{user_id}")
            return code
        time.sleep(2)
    return None


def _has_any(page: Page, words: list[str]) -> bool:
    try:
        body = page.inner_text("body", timeout=3000)
    except Exception:  # noqa: BLE001
        return False
    return any(w in body for w in words)


def _nickname(page: Page) -> str:
    try:
        page.goto("https://www.douyin.com/user/self", wait_until="domcontentloaded")
        pause(2, 3)
        return page.locator(SEL["nickname"]).first.inner_text(timeout=5000).strip()[:100]
    except Exception:  # noqa: BLE001
        return ""
