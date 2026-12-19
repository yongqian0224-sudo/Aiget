"""往对话页里写消息的小工具，后端和 worker 都用。"""
from sqlalchemy.orm import Session

from .models import Message


def post(db: Session, user_id: int, text: str = "", kind: str = "text", payload: dict | None = None,
         role: str = "assistant") -> Message:
    m = Message(user_id=user_id, role=role, kind=kind, text=text, payload=payload or {})
    db.add(m)
    db.commit()
    return m


def to_dict(m: Message) -> dict:
    return {"id": m.id, "role": m.role, "kind": m.kind, "text": m.text, "payload": m.payload,
            "created_at": m.created_at.isoformat() + "Z"}
