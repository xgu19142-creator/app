from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from jose import jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.dependencies import ALGORITHM, SECRET_KEY, get_current_user
from app.models.db_models import UserORM
from app.rate_limit import limiter

ACCESS_TOKEN_EXPIRE_DAYS = 30
_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

router = APIRouter()


def _create_token(user_id: int) -> str:
    expire = datetime.now(UTC) + timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    return jwt.encode({"sub": str(user_id), "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)


class RegisterRequest(BaseModel):
    username: str
    password: str


@router.post("/register")
@limiter.limit("5/hour")
def register(request: Request, req: RegisterRequest, session: Session = Depends(get_session)):
    if len(req.username) < 2 or len(req.username) > 32:
        raise HTTPException(status_code=400, detail="用户名长度 2-32 个字符")
    if len(req.password) < 6:
        raise HTTPException(status_code=400, detail="密码至少 6 位")
    existing = session.execute(
        select(UserORM).where(UserORM.username == req.username)
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=400, detail="用户名已存在")
    user = UserORM(username=req.username, hashed_password=_pwd.hash(req.password))
    session.add(user)
    session.commit()
    session.refresh(user)
    return {"access_token": _create_token(user.id), "token_type": "bearer", "username": user.username}


@router.post("/login")
@limiter.limit("10/minute")
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), session: Session = Depends(get_session)):
    user = session.execute(
        select(UserORM).where(UserORM.username == form.username)
    ).scalar_one_or_none()
    if not user or not _pwd.verify(form.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    return {"access_token": _create_token(user.id), "token_type": "bearer", "username": user.username}


@router.get("/me")
def me(current_user: UserORM = Depends(get_current_user)):
    return {"username": current_user.username, "id": current_user.id}
