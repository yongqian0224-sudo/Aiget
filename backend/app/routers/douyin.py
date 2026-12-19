"""抖音授权：用户在页面上输入抖音手机号和验证码，worker 在云端浏览器里完成登录。"""
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import current_user, r
from ..db import get_db
from ..enqueue import enqueue
from ..models import PlatformAccount, User

router = APIRouter(prefix="/api/douyin", tags=["抖音授权"])


class PhoneIn(BaseModel):
    phone: str


class CodeIn(BaseModel):
    code: str


def _acc(db: Session, uid: int) -> PlatformAccount:
    acc = db.query(PlatformAccount).filter_by(user_id=uid, platform="douyin").first()
    if not acc:
        acc = PlatformAccount(user_id=uid, platform="douyin")
        db.add(acc)
        db.commit()
    return acc


@router.post("/login")
def start_login(body: PhoneIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not re.fullmatch(r"1[3-9]\d{9}", body.phone.strip()):
        raise HTTPException(400, "请输入正确的手机号")
    acc = _acc(db, user.id)
    acc.phone, acc.status, acc.qr_image, acc.note = body.phone.strip(), "starting", None, "正在打开抖音登录页"
    db.commit()
    r.delete(f"dy:code:{user.id}")
    enqueue("douyin_login", user.id)
    return {"ok": True}


@router.post("/code")
def submit_code(body: CodeIn, user: User = Depends(current_user)):
    code = body.code.strip()
    if not re.fullmatch(r"\d{4,8}", code):
        raise HTTPException(400, "验证码格式不对")
    r.setex(f"dy:code:{user.id}", 300, code)   # worker 会来取
    return {"ok": True}


@router.get("/status")
def status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    acc = _acc(db, user.id)
    return {"status": acc.status, "nickname": acc.nickname, "note": acc.note, "qr_image": acc.qr_image}
