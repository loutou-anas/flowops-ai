from fastapi import APIRouter, HTTPException
from .schemas import Login, Token, User
from .security import (AccountDep, UserDep, rate_limit, login_slots, check_password, dummy_hash,
                       issue_token, unauthenticated, TTL_SECONDS, secret)

router=APIRouter(prefix="/api/v1/auth",tags=["authentication"])

@router.post("/login",response_model=Token)
def login(data: Login, accounts: AccountDep):
    rate_limit()
    if not login_slots.acquire(blocking=False):
        raise HTTPException(429,"Login capacity reached. Try again shortly.")
    try:
        try:
            secret()
            row=accounts.by_name(data.username)
        except Exception:
            raise HTTPException(503,"Authentication unavailable.") from None
        valid=check_password(data.password,row["password_hash"] if row else dummy_hash())
        if not row or not valid or not row["active"]:
            raise unauthenticated()
        return Token(access_token=issue_token(row),expires_in=TTL_SECONDS,user=User.model_validate(row))
    finally:
        login_slots.release()

@router.get("/me",response_model=User)
def me(user: UserDep):
    return user
