"""Local workspace sessions and optional verified accounts."""
import hashlib
import hmac
import os
import re
import secrets
import smtplib
import time
from email.message import EmailMessage
from fastapi import APIRouter, HTTPException, Request, Response

from .storage import put, read, remove
from .engine import gate

router=APIRouter(prefix="/api/auth")
PLAN="Free Forever (No Watermark)"


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def session(resp,subject,name,email,provider):
    user=dict(id=digest(subject),name=name,email=email,provider=provider,plan=PLAN)
    token=secrets.token_urlsafe(40)
    put("session",digest(token),dict(user=user,expires=time.time()+7*86400))
    resp.set_cookie("cm_session",token,httponly=True,samesite="lax",max_age=7*86400)
    return {"user":user,"token":token}


def current(req:Request):
    token=req.headers.get("Authorization","").removeprefix("Bearer ") or req.cookies.get("cm_session","")
    data=read("session",digest(token))
    if not data or data["expires"]<time.time():
        raise HTTPException(401,"Sign in to the studio.")
    return data["user"]


@router.get("/me")
def me(req:Request):
    return {"user":current(req)}


@router.post("/logout")
def logout(req:Request,resp:Response):
    for token in [req.headers.get("Authorization","").removeprefix("Bearer "),req.cookies.get("cm_session","")]:
        if token:
            remove("session",digest(token))
    resp.delete_cookie("cm_session")
    return {"ok":True}


@router.post("/local")
def local(req:Request,resp:Response):
    if req.client.host not in ("127.0.0.1","::1","testclient") or os.getenv("CLIPPER_LOCAL","1")!="1":
        raise HTTPException(403,"Local studio access requires a loopback connection.")
    return session(resp,"local-workspace","Local creator","","email")


@router.post("/google")
def google(body:dict,resp:Response):
    audience=os.getenv("GOOGLE_CLIENT_ID")
    if not audience:
        raise HTTPException(503,"Google sign-in requires GOOGLE_CLIENT_ID.")
    from google.oauth2 import id_token
    from google.auth.transport.requests import Request as GoogleRequest
    try:
        info=id_token.verify_oauth2_token(body.get("idToken",""),GoogleRequest(),audience)
        if not info.get("email_verified"):
            raise ValueError()
    except ValueError as e:
        raise HTTPException(401,"Google credential verification failed.") from e
    return session(resp,"google:"+info["sub"],info.get("name",info["email"]),info["email"],"google")


@router.post("/email")
def email(body:dict,resp:Response):
    if body.get("provider","email")!="email":
        raise HTTPException(501,"This identity provider is not configured.")
    addr=str(body.get("email","")).lower().strip()
    if len(addr)>254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",addr):
        raise HTTPException(422,"Enter a valid email.")
    host=os.getenv("SMTP_HOST")
    if not host:
        raise HTTPException(503,"Email sign-in requires SMTP. Use the local studio on this computer.")
    key=digest(addr)
    with gate:
        previous=read("challenge",key)
        if body.get("code"):
            if not previous or previous["expires"]<time.time() or previous["attempts"]>=5:
                raise HTTPException(401,"Request a new code.")
            previous["attempts"]+=1
            put("challenge",key,previous)
            if not hmac.compare_digest(previous["hash"],digest(previous["salt"]+str(body["code"]))):
                raise HTTPException(401,"The email code is invalid.")
            remove("challenge",key)
            return session(resp,"email:"+addr,addr.split("@")[0],addr,"email")
        if previous and previous["expires"]>time.time()+540:
            raise HTTPException(429,"A code was sent recently.")
        code=f"{secrets.randbelow(1000000):06}"
        salt=secrets.token_hex(24)
        put("challenge",key,dict(hash=digest(salt+code),salt=salt,expires=time.time()+600,attempts=0))
    msg=EmailMessage()
    msg["From"]=os.environ["SMTP_FROM"]
    msg["To"]=addr
    msg["Subject"]="Your ClipperMotion sign-in code"
    msg.set_content(f"Your sign-in code is {code}. It expires in ten minutes.")
    try:
        with smtplib.SMTP(host,int(os.getenv("SMTP_PORT","587")),timeout=18) as smtp:
            smtp.starttls()
            if os.getenv("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"],os.environ["SMTP_PASSWORD"])
            smtp.send_message(msg)
    except (OSError,smtplib.SMTPException) as e:
        remove("challenge",key)
        raise HTTPException(503,"Email delivery failed.") from e
    return {"ok":True,"message":"Check your email for the sign-in code."}

