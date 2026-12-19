"""后台任务：抖音授权、采集、筛选、自动私信、读回复、健康监控。"""
import logging
import random
import time
from datetime import datetime, timedelta

from sqlalchemy import func

from app.config import settings
from app.db import SessionLocal
from app.messages import post
from app.models import DMLog, Job, Lead, Persona, PlatformAccount, PriceItem, User, UserSettings
from app.services import reply, screening

from .celery_app import celery
from .douyin import collect, dm
from .douyin import login as dy_login
from .douyin.browser import BrowserBusy, logged_in, open_browser, pause, r

log = logging.getLogger(__name__)
MAX_CARDS_PER_RUN = 5          # 每轮最多推几张潜客卡到对话里，其余进线索库
MAX_DM_ATTEMPTS = 3
PAUSE_AFTER_FAILS = 10         # 连续失败这么多次就暂停自动私信


def _job(db, uid, kind, ok, detail=""):
    db.add(Job(user_id=uid, kind=kind, ok=ok, detail=detail[:2000]))
    db.commit()


def _account(db, uid):
    return db.query(PlatformAccount).filter_by(user_id=uid, platform="douyin").first()


def _mark_expired(db, uid):
    acc = _account(db, uid)
    if acc and acc.status != "expired":
        acc.status, acc.note = "expired", "抖音登录已失效，需要重新授权"
        db.commit()
        post(db, uid, "抖音登录已失效（平台规则，首次授权后几天内常见一次）。请重新授权，授权后我接着找。",
             kind="auth_card")


# ---------------- 抖音授权 ----------------

@celery.task
def douyin_login(user_id: int):
    db = SessionLocal()
    try:
        acc = _account(db, user_id)

        def set_status(status, note, qr):
            acc.status, acc.note, acc.qr_image = status, note, qr
            db.commit()

        try:
            with open_browser(user_id) as page:
                nick = dy_login.login(page, user_id, acc.phone, set_status)
            acc.status, acc.nickname, acc.qr_image, acc.note = "active", nick, None, "授权成功"
            db.commit()
            _job(db, user_id, "login", True)
            post(db, user_id, f"抖音号「{nick or '已授权'}」授权成功，开始找人。找到合适的客户我第一时间发你。",
                 kind="notice")
            run_cycle.delay(user_id)
        except BrowserBusy:
            set_status("failed", "浏览器正忙，请 1 分钟后重试", None)
        except Exception as e:  # noqa: BLE001
            log.exception("抖音登录失败")
            set_status("failed", str(e)[:200], None)
            _job(db, user_id, "login", False, str(e))
    finally:
        db.close()


# ---------------- 采集 + 筛选 ----------------

@celery.task
def run_cycle_all():
    db = SessionLocal()
    try:
        uids = [u for (u,) in db.query(Persona.user_id).filter_by(confirmed=True, active=True).distinct()]
        for uid in uids:
            acc = _account(db, uid)
            if acc and acc.status == "active":
                run_cycle.delay(uid)
    finally:
        db.close()


@celery.task
def run_cycle(user_id: int):
    db = SessionLocal()
    try:
        persona = db.query(Persona).filter_by(user_id=user_id, confirmed=True, active=True) \
            .order_by(Persona.id.desc()).first()
        acc = _account(db, user_id)
        if not persona or not acc or acc.status != "active":
            return
        unscreened = db.query(func.count()).select_from(Lead).filter_by(user_id=user_id, status="raw").scalar()
        if unscreened < settings.max_unscreened_leads:
            _collect(db, user_id, persona)
        else:
            _job(db, user_id, "collect", True, f"待核验 {unscreened} 条，先核验，本轮不采集")
        screen_leads(db, user_id, persona)
    finally:
        db.close()


def _pick_keywords(user_id: int, keywords: list[str], n: int = 3) -> list[str]:
    """每轮轮换 n 个搜索词，避免一次搜太多被限流。"""
    if not keywords:
        return []
    i = int(r.incr(f"kwidx:{user_id}")) - 1
    return [keywords[(i * n + k) % len(keywords)] for k in range(min(n, len(keywords)))]


def _collect(db, user_id, persona):
    added, videos_seen = 0, 0
    try:
        with open_browser(user_id) as page:
            page.goto("https://www.douyin.com/", wait_until="domcontentloaded")
            pause(2, 4)
            if not logged_in(page):
                _mark_expired(db, user_id)
                _job(db, user_id, "collect", False, "抖音登录失效")
                return
            for kw in _pick_keywords(user_id, persona.keywords):
                for v in collect.search_videos(page, kw, settings.max_videos_per_keyword):
                    seen_key = f"seen:{user_id}:{v['id']}"
                    if r.get(seen_key):
                        continue
                    r.setex(seen_key, 12 * 3600, "1")   # 同一视频 12 小时内不重复读
                    videos_seen += 1
                    for c in collect.video_comments(page, v["id"], settings.max_comment_pages):
                        if not screening.rough_pass(c["text"]):
                            continue
                        exists = db.query(Lead.id).filter_by(user_id=user_id, platform="douyin",
                                                             comment_id=c["cid"]).first()
                        if exists:
                            continue
                        db.add(Lead(user_id=user_id, persona_id=persona.id, author_uid=c["sec_uid"],
                                    author_name=c["nickname"][:120], quote=c["text"], comment_id=c["cid"],
                                    comment_time=c["time"], ip_location=c["ip"][:50], source_title=v["title"],
                                    source_url=f"https://www.douyin.com/video/{v['id']}"))
                        added += 1
                    db.commit()
                    pause(3, 8)
        _job(db, user_id, "collect", True, f"读了 {videos_seen} 个视频，新增 {added} 条线索")
    except BrowserBusy:
        pass
    except Exception as e:  # noqa: BLE001
        log.exception("采集失败")
        _job(db, user_id, "collect", False, str(e))


def screen_leads(db, user_id, persona, limit: int = 80):
    cards = 0
    rows = db.query(Lead).filter_by(user_id=user_id, status="raw").order_by(Lead.id).limit(limit).all()
    for l in rows:
        d = screening.judge(persona, l.quote, l.ip_location, l.source_title)
        l.score, l.module, l.city, l.reason = d["score"], d["module"], d["city"], d["reason"]
        if d["score"] >= settings.min_score:
            l.status, l.qualified_at = "qualified", datetime.utcnow()
            db.commit()
            if cards < MAX_CARDS_PER_RUN:
                post(db, user_id, "找到一位潜在客户，你看是不是你要找的人：", kind="lead_card",
                     payload={"lead_id": l.id})
                cards += 1
        else:
            l.status = "rejected"
            db.commit()
    if rows:
        _job(db, user_id, "screen", True, f"核验 {len(rows)} 条")


# ---------------- 自动私信 ----------------

@celery.task
def auto_reach_all():
    db = SessionLocal()
    try:
        for s in db.query(UserSettings).filter_by(auto_reach=True).all():
            if s.paused_reason:
                continue
            acc = _account(db, s.user_id)
            if acc and acc.status == "active":
                auto_reach.delay(s.user_id)
    finally:
        db.close()


@celery.task
def auto_reach(user_id: int):
    db = SessionLocal()
    try:
        s = db.get(UserSettings, user_id)
        today = datetime.utcnow() - timedelta(hours=24)
        sent_24h = db.query(func.count()).select_from(DMLog).filter(
            DMLog.user_id == user_id, DMLog.direction == "out", DMLog.created_at >= today).scalar()
        if sent_24h >= s.daily_dm_limit:
            return
        last = r.get(f"lastdm:{user_id}")
        if last and time.time() - float(last) < random.randint(s.min_interval_s, s.max_interval_s):
            return
        cutoff = datetime.utcnow() - timedelta(minutes=s.reach_delay_min)
        lead = db.query(Lead).filter(Lead.user_id == user_id, Lead.status == "qualified",
                                     Lead.qualified_at <= cutoff, Lead.dm_attempts < MAX_DM_ATTEMPTS) \
            .order_by(Lead.score.desc()).first()
        if not lead:
            return
        persona = db.get(Persona, lead.persona_id)
        prices = db.query(PriceItem).filter_by(user_id=user_id).all()
        text = reply.first_dm(persona, lead, prices)
        _send(db, user_id, lead, text, first=True)
    except BrowserBusy:
        pass
    finally:
        db.close()


def _send(db, user_id, lead, text, first=False) -> bool:
    with open_browser(user_id) as page:
        page.goto("https://www.douyin.com/", wait_until="domcontentloaded")
        pause(2, 3)
        if not logged_in(page):
            _mark_expired(db, user_id)
            return False
        ok, err = dm.send_dm(page, lead.author_uid, text)
    r.set(f"lastdm:{user_id}", time.time())
    db.add(DMLog(user_id=user_id, lead_id=lead.id, direction="out", text=text, ok=ok, error=err))
    if first:
        lead.dm_attempts += 1
    if ok:
        r.delete(f"dmfails:{user_id}")
        if lead.status == "qualified":
            lead.status = "sent"
        db.commit()
        return True
    db.commit()
    fails = int(r.incr(f"dmfails:{user_id}"))
    if fails >= PAUSE_AFTER_FAILS:
        s = db.get(UserSettings, user_id)
        s.paused_reason = f"私信连续失败 {fails} 次（最近一次：{err}），可能被平台限流"
        db.commit()
        r.delete(f"dmfails:{user_id}")
        post(db, user_id, f"自动私信已暂停：连续 {fails} 条没发出去，可能是抖音限流。"
                          "建议休息几个小时，再到「设置」里重新打开自动触达。", kind="notice")
    return False


# ---------------- 读回复、接着聊 ----------------

@celery.task
def check_replies_all():
    db = SessionLocal()
    try:
        since = datetime.utcnow() - timedelta(days=7)
        uids = [u for (u,) in db.query(Lead.user_id).filter(Lead.status.in_(["sent", "replied"]),
                                                             Lead.created_at >= since).distinct()]
        for uid in uids:
            check_replies.delay(uid)
    finally:
        db.close()


@celery.task
def check_replies(user_id: int):
    db = SessionLocal()
    try:
        since = datetime.utcnow() - timedelta(days=7)
        leads = db.query(Lead).filter(Lead.user_id == user_id, Lead.status.in_(["sent", "replied"]),
                                      Lead.created_at >= since).order_by(Lead.id.desc()).limit(15).all()
        if not leads:
            return
        new_by_lead = {}
        with open_browser(user_id) as page:
            page.goto("https://www.douyin.com/", wait_until="domcontentloaded")
            pause(2, 3)
            if not logged_in(page):
                _mark_expired(db, user_id)
                return
            for l in leads:
                incoming = dm.read_incoming(page, l.author_uid)
                known = {t for (t,) in db.query(DMLog.text).filter_by(lead_id=l.id, direction="in")}
                fresh = [t for t in incoming if t not in known]
                if fresh:
                    new_by_lead[l.id] = fresh
                pause(2, 5)
        for lid, texts in new_by_lead.items():
            l = db.get(Lead, lid)
            for t in texts:
                db.add(DMLog(user_id=user_id, lead_id=lid, direction="in", text=t))
            if l.status == "sent":
                l.status = "replied"
            contact = next((c for c in (screening.extract_contact(t) for t in texts) if c), "")
            db.commit()
            if contact and not l.contact:
                l.contact, l.status = contact, "contact"
                user = db.get(User, user_id)
                user.credits = max(0, user.credits - 1)
                db.commit()
                post(db, user_id, f"「{l.author_name}」留了联系方式：{contact}。原话：「{texts[-1]}」", kind="notice",
                     payload={"lead_id": lid})
                continue
            continue_conversation(user_id, lid, db=db)
        _job(db, user_id, "replies", True, f"{len(new_by_lead)} 位有新回复")
    except BrowserBusy:
        pass
    finally:
        db.close()


@celery.task(name="worker.tasks.continue_conversation")
def continue_conversation_task(user_id: int, lead_id: int):
    continue_conversation(user_id, lead_id)


def continue_conversation(user_id: int, lead_id: int, db=None):
    own = db is None
    db = db or SessionLocal()
    try:
        l = db.get(Lead, lead_id)
        if not l or l.user_id != user_id:
            return
        persona = db.get(Persona, l.persona_id)
        prices = db.query(PriceItem).filter_by(user_id=user_id).all()
        history = [{"direction": d.direction, "text": d.text}
                   for d in db.query(DMLog).filter_by(lead_id=lead_id, ok=True).order_by(DMLog.id).all()]
        if not history or history[-1]["direction"] != "in":
            return
        res = reply.answer(persona, history, prices)
        if res["need_owner"]:
            post(db, user_id, "", kind="price_ask",
                 payload={"lead_id": lead_id, "name": l.author_name, "customer_said": history[-1]["text"],
                          "question": res["question"] or history[-1]["text"]})
            return
        if res["text"]:
            _send(db, user_id, l, res["text"])
    except BrowserBusy:
        pass
    finally:
        if own:
            db.close()


# ---------------- 健康监控 ----------------

@celery.task
def health_check():
    """主动发现问题并告诉用户，而不是等用户来问。"""
    db = SessionLocal()
    try:
        uids = [u for (u,) in db.query(Persona.user_id).filter_by(confirmed=True, active=True).distinct()]
        for uid in uids:
            acc = _account(db, uid)
            if not acc or acc.status != "active":
                continue
            ok_recent = db.query(Job.id).filter(Job.user_id == uid, Job.kind == "collect", Job.ok.is_(True),
                                                Job.created_at >= datetime.utcnow() - timedelta(hours=2)).first()
            if not ok_recent and not r.get(f"warned:collect:{uid}"):
                last = db.query(Job).filter_by(user_id=uid, kind="collect").order_by(Job.id.desc()).first()
                reason = last.detail if last and not last.ok else "任务没有按时运行"
                post(db, uid, f"提醒：最近 2 小时没有成功采集（{reason[:80]}），我已经重新启动找人任务。",
                     kind="notice")
                r.setex(f"warned:collect:{uid}", 6 * 3600, "1")
                run_cycle.delay(uid)
    finally:
        db.close()
