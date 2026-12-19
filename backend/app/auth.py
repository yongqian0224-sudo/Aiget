"""手机号 + 短信验证码登录。首次登录自动注册。"""
import logging
import random
from datetime import datetime, timedelta

import redis
from fastapi import Depends, HTTPException, Header
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import User, UserSettings

log = logging.getLogger(__name__)
r = redis.Redis.from_url(settings.redis_url, decode_responses=True)


def send_code(phone: str):
    if r.get(f"sms:lock:{phone}"):
        raise HTTPException(429, "发送太频繁，请 60 秒后再试")
    code = f"{random.randint(0, 999999):06d}"
    r.setex(f"sms:code:{phone}", 300, code)
    r.setex(f"sms:lock:{phone}", 60, "1")
    if settings.sms_mode == "aliyun":
        _send_aliyun(phone, code)
    else:
        # 测试模式：验证码打印在日志里，用 docker compose logs backend 查看
        log.warning("【测试模式】手机号 %s 的验证码是 %s", phone, code)


def _send_aliyun(phone: str, code: str):
    # TODO 接入阿里云短信：pip install alibabacloud_dysmsapi20170525，
    # 用 settings.aliyun_* 调用 SendSms，模板变量 {"code": code}
    raise HTTPException(500, "阿里云短信尚未配置，请先把 SMS_MODE 设为 console 测试")


def verify_and_login(db: Session, phone: str, code: str) -> str:
    saved = r.get(f"sms:code:{phone}")
    if not saved or saved != code:
        raise HTTPException(400, "验证码错误或已过期")
    r.delete(f"sms:code:{phone}")
    user = db.query(User).filter_by(phone=phone).first()
    if not user:
        user = User(phone=phone, credits=settings.signup_credits)
        db.add(user)
        db.flush()
        db.add(UserSettings(user_id=user.id))
        db.commit()
    exp = datetime.utcnow() + timedelta(days=settings.jwt_days)
    return jwt.encode({"sub": str(user.id), "exp": exp}, settings.jwt_secret, algorithm="HS256")


def current_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> User:
    token = authorization.removeprefix("Bearer ").strip()
    try:
        uid = int(jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])["sub"])
    except (JWTError, KeyError, ValueError):
        raise HTTPException(401, "请先登录")
    user = db.get(User, uid)
    if not user:
        raise HTTPException(401, "请先登录")
    return user
