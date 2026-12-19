import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import current_user, send_code, verify_and_login
from ..db import get_db
from ..models import User

router = APIRouter(prefix="/api/auth", tags=["登录"])


class PhoneIn(BaseModel):
    phone: str


class LoginIn(BaseModel):
    phone: str
    code: str


def _check(phone: str) -> str:
    phone = phone.strip()
    if not re.fullmatch(r"1[3-9]\d{9}", phone):
        raise HTTPException(400, "请输入正确的手机号")
    return phone


@router.post("/send_code")
def api_send_code(body: PhoneIn):
    send_code(_check(body.phone))
    return {"ok": True}


@router.post("/login")
def api_login(body: LoginIn, db: Session = Depends(get_db)):
    return {"token": verify_and_login(db, _check(body.phone), body.code.strip())}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "phone": user.phone[:3] + "****" + user.phone[-4:], "credits": user.credits}
