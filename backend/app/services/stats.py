"""进度和看板数字，对话里问"现在怎么样"也用这里。"""
from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import DMLog, Job, Lead, PlatformAccount, UserSettings


def summary(db: Session, user_id: int, days: int = 7) -> dict:
    since = datetime.utcnow() - timedelta(days=days)
    q = db.query(Lead).filter(Lead.user_id == user_id, Lead.created_at >= since)
    by_status = dict(q.with_entities(Lead.status, func.count()).group_by(Lead.status).all())
    total = sum(by_status.values())
    raw = by_status.get("raw", 0)
    qualified_like = sum(by_status.get(s, 0) for s in ("qualified", "sent", "replied", "contact"))
    dm_ok = db.query(func.count()).select_from(DMLog).filter(
        DMLog.user_id == user_id, DMLog.direction == "out", DMLog.ok.is_(True), DMLog.created_at >= since).scalar()
    dm_fail = db.query(func.count()).select_from(DMLog).filter(
        DMLog.user_id == user_id, DMLog.direction == "out", DMLog.ok.is_(False), DMLog.created_at >= since).scalar()
    replied = sum(by_status.get(s, 0) for s in ("replied", "contact"))
    contact = by_status.get("contact", 0)
    return {
        "leads_total": total,
        "unscreened": raw,
        "rejected": by_status.get("rejected", 0),
        "qualified": qualified_like,
        "dm_ok": dm_ok,
        "dm_fail": dm_fail,
        "replied": replied,
        "contact": contact,
        "dm_success_rate": round(dm_ok / (dm_ok + dm_fail) * 100) if (dm_ok + dm_fail) else None,
        "health": health(db, user_id),
    }


def health(db: Session, user_id: int) -> dict:
    acc = db.query(PlatformAccount).filter_by(user_id=user_id, platform="douyin").first()
    last_collect = db.query(Job).filter_by(user_id=user_id, kind="collect").order_by(Job.id.desc()).first()
    st = db.get(UserSettings, user_id)
    running = bool(last_collect and last_collect.ok and last_collect.created_at > datetime.utcnow() - timedelta(hours=1))
    return {
        "douyin_status": acc.status if acc else "none",
        "collect_running": running,
        "last_collect_at": last_collect.created_at.isoformat() + "Z" if last_collect else None,
        "last_collect_ok": last_collect.ok if last_collect else None,
        "last_collect_detail": last_collect.detail if last_collect else "",
        "paused_reason": st.paused_reason if st else None,
    }


def progress_text(s: dict) -> str:
    h = s["health"]
    lines = [
        f"近 7 天：采到 {s['leads_total']} 条线索，{s['unscreened']} 条待核验，高意向 {s['qualified']} 位。",
        f"私信成功 {s['dm_ok']} 条、失败 {s['dm_fail']} 条；回复 {s['replied']} 位，已留资 {s['contact']} 位。",
    ]
    if h["douyin_status"] != "active":
        lines.append("抖音号目前没有授权或已失效，需要重新授权后才能继续找人。")
    elif not h["collect_running"]:
        lines.append("注意：最近 1 小时没有成功的采集任务，系统正在重试。")
    if h["paused_reason"]:
        lines.append(f"自动私信已暂停：{h['paused_reason']}")
    return "\n".join(lines)
