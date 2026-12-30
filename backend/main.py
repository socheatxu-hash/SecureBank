import hmac
import os
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Depends, Header, Request
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from .bank import Bank, BankError, seed
from .db import Database

ROOT=Path(__file__).resolve().parents[1]

class Body(BaseModel):
    model_config=ConfigDict(extra="forbid")
class Login(Body):
    username: str=Field(min_length=1,max_length=50)
    password: str=Field(min_length=1,max_length=128)
class Review(Body):
    recipient: str=Field(max_length=40)
    riel: StrictInt
class ReviewCheck(Review):
    id: str=Field(max_length=64)

class Confirm(Body):
    id: str=Field(max_length=64)
    pin: str=Field(pattern=r"^[0-9]{4}$")
class Reserve(Body):
    riel: StrictInt
    pin: str=Field(pattern=r"^[0-9]{4}$")
class Redeem(Body):
    code: str=Field(min_length=20,max_length=100)

def create_app(db=None, atm_key=None):
    db=db or Database(os.getenv("DATABASE_URL","postgresql://lab:local-only-lab@localhost:5432/securebank"))
    bank=Bank(db)
    ATM_KEY=atm_key or os.getenv("ATM_KEY","training-kiosk-only")
    @asynccontextmanager
    async def lifespan(app):
        seed(db)
        yield
    app=FastAPI(title="SecureBank • isolated training API",lifespan=lifespan,docs_url=None,redoc_url=None)
    @app.exception_handler(BankError)
    async def error(request:Request, exc:BankError):
        return JSONResponse(status_code=exc.status,content={"detail":exc.message})
    @app.middleware("http")
    async def headers(request,call_next):
        response=await call_next(request)
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Content-Security-Policy"]="default-src 'self'; style-src 'self'; script-src 'self'; frame-ancestors 'none'"
        return response
    def bearer(authorization:str=Header(default="")):
        if not authorization.startswith("Bearer "): raise BankError("Login required",401)
        return authorization[7:]
    def principal(raw=Depends(bearer)):
        return bank.authenticate(raw)
    @app.get("/",include_in_schema=False)
    def index(): return FileResponse(ROOT/"atm/index.html")
    @app.get("/style.css",include_in_schema=False)
    def style(): return FileResponse(ROOT/"atm/style.css")
    @app.get("/app.js",include_in_schema=False)
    def js(): return FileResponse(ROOT/"atm/app.js")
    @app.get("/health")
    def health(): return {"status":"ok","mode":"fictional training"}
    @app.post("/api/auth/login")
    def login(x:Login): return bank.login(x.username,x.password)
    @app.post("/api/auth/logout")
    def logout(raw=Depends(bearer)):
        bank.logout(raw)
        return {"state":"SIGNED_OUT"}
    @app.get("/api/accounts/me")
    def account(user=Depends(principal)): return bank.account(user)
    @app.post("/api/transfers/create")
    def review(x:Review,user=Depends(principal)): return bank.review(user,x.recipient,x.riel)
    @app.post("/api/training/review-check")
    def check_review(x:ReviewCheck,user=Depends(principal)):
        return bank.check_review(user,x.id,x.recipient,x.riel)
    @app.post("/api/transfers/confirm")
    def confirm(x:Confirm,user=Depends(principal)): return bank.confirm(user,x.id,x.pin)
    @app.post("/api/withdrawals/create")
    def reserve(x:Reserve,user=Depends(principal)): return bank.reserve(user,x.riel,x.pin)
    @app.post("/api/withdrawals/cancel")
    def cancel(x:Confirm,user=Depends(principal)): return bank.cancel(user,x.id,x.pin)
    @app.post("/api/atm/redeem")
    def redeem(x:Redeem,x_atm_key:str=Header(default="")):
        if not hmac.compare_digest(x_atm_key,ATM_KEY): raise BankError("Virtual ATM authorization required",403)
        return bank.redeem(x.code)
    @app.get("/api/evidence")
    def evidence(user=Depends(principal)):
        return FileResponse(ROOT/"fixtures/incident.json",media_type="application/json")
    return app

app=create_app()
