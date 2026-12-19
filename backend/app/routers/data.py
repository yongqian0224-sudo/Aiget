"""线索库、看板、设置、报价库。"""
import csv
import io

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from ..auth import current_user
from ..db import get_db
from ..enqueue import enqueue
from ..messages import post
from ..models import Lead, Message, PriceItem, User, UserSettings
from ..services import stats

router = APIRouter(prefix="/api", tags=["数据"])

STATUS_CN = {"raw": "待核验", "rejected": "未通过", "qualified": "高意向", "not_fit": "不合适",
             "sent": "已私信", "replied": "已回复", "contact": "已留资"}
FILTERS = {
    "all": ["qualified", "sent", "replied", "contact"],
    "hi": ["qualified"],
    "sent": ["sent", "replied"],
    "contact": ["contact"],
    "raw": ["raw"],
}


def lead_dict(l: Lead) -> dict:
    return {"id": l.id, "name": l.author_name, "quote": l.quote, "city": l.city, "ip": l.ip_location,
            "module": l.module, "score": l.score, "status": l.status, "status_cn": STATUS_CN.get(l.status, l.status),
            "reason": l.reason, "contact": l.contact, "source_title": l.source_title, "source_url": l.source_url,
            "author_url": f"https://www.douyin.com/user/{l.author_uid}",
            "comment_time": l.comment_time.isoformat() + "Z" if l.comment_time else None}


@router.get("/leads")
def leads(filter: str = "all", user: User = Depends(current_user), db: Session = Depends(get_db)):
    sts = FILTERS.get(filter, FILTERS["all"])
    rows = db.query(Lead).filter(Lead.user_id == user.id, Lead.status.in_(sts)) \
        .order_by(Lead.score.desc(), Lead.id.desc()).limit(500).all()
    return [lead_dict(l) for l in rows]


class FeedbackIn(BaseModel):
    good: bool


@router.post("/leads/{lid}/feedback")
def feedback(lid: int, body: FeedbackIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    l = db.get(Lead, lid)
    if not l or l.user_id != user.id:
        raise HTTPException(404, "线索不存在")
    if not body.good and l.status == "qualified":
        l.status = "not_fit"   # 不会再自动私信
    db.commit()
    return lead_dict(l)


@router.get("/leads/export")
def export(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(Lead).filter(Lead.user_id == user.id, Lead.status.in_(FILTERS["all"])).all()
    buf = io.StringIO()
    buf.write("\ufeff")  # 让 Excel 正确识别中文
    w = csv.writer(buf)
    w.writerow(["昵称", "原话", "城市", "业务模块", "意向分", "状态", "联系方式", "主页", "来源视频"])
    for l in rows:
        d = lead_dict(l)
        w.writerow([d["name"], d["quote"], d["city"], d["module"], d["score"], d["status_cn"], d["contact"],
                    d["author_url"], d["source_url"]])
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=leads.csv"})


@router.get("/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return stats.summary(db, user.id)


class SettingsIn(BaseModel):
    auto_reach: bool | None = None
    daily_dm_limit: int | None = None
    reach_delay_min: int | None = None


@router.get("/settings")
def get_settings(user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(UserSettings, user.id)
    return {"auto_reach": s.auto_reach, "daily_dm_limit": s.daily_dm_limit, "reach_delay_min": s.reach_delay_min,
            "min_interval_s": s.min_interval_s, "max_interval_s": s.max_interval_s, "paused_reason": s.paused_reason}


@router.put("/settings")
def put_settings(body: SettingsIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(UserSettings, user.id)
    if body.auto_reach is not None:
        s.auto_reach = body.auto_reach
        if body.auto_reach:
            s.paused_reason = None
    if body.daily_dm_limit is not None:
        s.daily_dm_limit = max(1, min(100, body.daily_dm_limit))
    if body.reach_delay_min is not None:
        s.reach_delay_min = max(0, min(120, body.reach_delay_min))
    db.commit()
    return get_settings(user, db)


class PriceIn(BaseModel):
    question: str
    answer: str


@router.get("/prices")
def prices(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [{"id": p.id, "question": p.question, "answer": p.answer}
            for p in db.query(PriceItem).filter_by(user_id=user.id).order_by(PriceItem.id).all()]


@router.post("/prices")
def add_price(body: PriceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = PriceItem(user_id=user.id, question=body.question.strip()[:300], answer=body.answer.strip())
    db.add(p)
    db.commit()
    return {"id": p.id}


@router.delete("/prices/{pid}")
def del_price(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(PriceItem, pid)
    if p and p.user_id == user.id:
        db.delete(p)
        db.commit()
    return {"ok": True}


class AnswerIn(BaseModel):
    answer: str


@router.post("/price_ask/{mid}/answer")
def answer_price_ask(mid: int, body: AnswerIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """老板回答 AI 转来的问题：记入报价库，并让 worker 回复客户。"""
    m = db.get(Message, mid)
    if not m or m.user_id != user.id or m.kind != "price_ask":
        raise HTTPException(404, "消息不存在")
    if m.payload.get("answered"):
        raise HTTPException(400, "已经回答过了")
    ans = body.answer.strip()
    db.add(PriceItem(user_id=user.id, question=m.payload.get("question", "")[:300], answer=ans))
    m.payload = {**m.payload, "answered": True, "answer": ans}
    flag_modified(m, "payload")
    db.commit()
    enqueue("continue_conversation", user.id, m.payload.get("lead_id"))
    post(db, user.id, "收到，已记入报价库，我这就回复客户。")
    return {"ok": True}
