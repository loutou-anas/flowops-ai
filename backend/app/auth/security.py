"""Bounded local password verification and short-lived signed access tokens."""
from collections import deque
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import os
import secrets
import threading
import time
from uuid import UUID
from typing import Annotated
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from .repository import AccountRepository, get_accounts
from .schemas import User

ISSUER="flowops-local"
AUDIENCE="flowops-api"
TTL_SECONDS=1800
hasher=PasswordHasher(time_cost=2,memory_cost=32768,parallelism=1)
bearer=HTTPBearer(auto_error=False)
attempts=deque()
attempts_lock=threading.Lock()
login_slots=threading.BoundedSemaphore(2)

def secret() -> str:
    value=os.environ.get("FLOWOPS_JWT_SECRET","")
    if len(value)<64 or not all(c in "0123456789abcdefABCDEF" for c in value):
        raise RuntimeError("Generate FLOWOPS_JWT_SECRET with setup_auth.ps1.")
    return value

def hash_password(password: str):
    return hasher.hash(password)

@lru_cache(maxsize=1)
def dummy_hash():
    return hash_password(secrets.token_urlsafe(32))

def check_password(password, stored_hash):
    try:
        return hasher.verify(stored_hash,password)
    except (Argon2Error,ValueError,TypeError):
        return False

def rate_limit():
    now=time.monotonic()
    with attempts_lock:
        while attempts and now-attempts[0]>=60:
            attempts.popleft()
        if len(attempts)>=30:
            raise HTTPException(429,"Too many login attempts. Try again after one minute.",headers={"Retry-After":"60"})
        attempts.append(now)

def issue_token(row: dict):
    now=datetime.now(timezone.utc)
    return jwt.encode({"sub":str(row["id"]),"iss":ISSUER,"aud":AUDIENCE,"iat":now,
                       "exp":now+timedelta(seconds=TTL_SECONDS),"ver":row["token_version"]},
                      secret(),algorithm="HS256")

def unauthenticated():
    return HTTPException(401,"Authentication required or invalid credentials.",headers={"WWW-Authenticate":"Bearer"})

AccountDep=Annotated[AccountRepository,Depends(get_accounts)]
def current_user(credentials: Annotated[HTTPAuthorizationCredentials|None,Depends(bearer)], accounts: AccountDep) -> User:
    if credentials is None or len(credentials.credentials)>4096:
        raise unauthenticated()
    try:
        key=secret()
    except RuntimeError:
        raise HTTPException(503,"Authentication configuration unavailable.") from None
    try:
        data=jwt.decode(credentials.credentials,key,algorithms=["HS256"],issuer=ISSUER,audience=AUDIENCE,
                        options={"require":["sub","iss","aud","iat","exp","ver"]})
        account_id=UUID(data["sub"])
        if type(data["ver"]) is not int:
            raise ValueError("Invalid token version")
    except (jwt.InvalidTokenError,ValueError,TypeError):
        raise unauthenticated() from None
    try:
        row=accounts.by_id(account_id)
    except Exception:
        raise HTTPException(503,"Authentication storage unavailable.") from None
    if not row or not row["active"] or row["token_version"]!=data["ver"]:
        raise unauthenticated()
    return User.model_validate(row)

UserDep=Annotated[User,Depends(current_user)]

def require_roles(*roles):
    def check(user: UserDep) -> User:
        if user.role not in roles:
            raise HTTPException(403,"Your role does not permit this operation.")
        return user
    return check

WriterDep=Annotated[User,Depends(require_roles("admin","operator"))]
ReviewerDep=Annotated[User,Depends(require_roles("admin","reviewer"))]
AdminDep=Annotated[User,Depends(require_roles("admin"))]
