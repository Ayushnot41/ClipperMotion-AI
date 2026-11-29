"""Provider-backed sign-in for the local studio, with a separate local email profile."""
import base64
import hashlib
import html
import json
import os
import secrets
import time
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from .storage import put, read, remove

router=APIRouter(prefix="/api/auth")
PROVIDERS={
    "google":("https://accounts.google.com/o/oauth2/v2/auth","https://oauth2.googleapis.com/token",
              "https://openidconnect.googleapis.com/v1/userinfo","openid email profile"),
    "twitch":("https://id.twitch.tv/oauth2/authorize","https://id.twitch.tv/oauth2/token",
              "https://api.twitch.tv/helix/users","user:read:email"),
    "kick":("https://id.kick.com/oauth/authorize","https://id.kick.com/oauth/token",
            "https://api.kick.com/public/v1/users","user:read"),
}


def session(provider,sub,name,email,picture=""):
    user=dict(id=provider+"-"+sub,provider=provider,name=name,email=email,avatarUrl=picture,
              plan="Free Forever (No Watermark)")
    token=secrets.token_urlsafe(40)
    put("session",hashlib.sha256(token.encode()).hexdigest(),{"user":user,"expires":time.time()+86400*14})
    return {"user":user,"token":token}


@router.get("/me")
def me(authorization:str=Header("")):
    record=read("session",hashlib.sha256(authorization.removeprefix("Bearer ").encode()).hexdigest())
    if not record or record["expires"]<time.time():
        raise HTTPException(401,"Session expired.")
    return {"user":record["user"]}


@router.post("/email")
def email(body:dict):
    value=str(body.get("email","")).strip()
    if body.get("provider","email")!="email" or len(value)>254 or "@" not in value:
        raise HTTPException(422,"Enter an email address for the local workspace profile.")
    return session("email",hashlib.sha256(value.lower().encode()).hexdigest()[:24],value.split("@")[0],value)


@router.post("/google")
def google(body:dict):
    from google.oauth2 import id_token
    from google.auth.transport.requests import Request as GoogleRequest
    audience=os.getenv("GOOGLE_CLIENT_ID")
    if not audience or not body.get("idToken"):
        raise HTTPException(400,"Use the Google authorization flow.")
    try:
        claims=id_token.verify_oauth2_token(body["idToken"],GoogleRequest(),audience)
    except ValueError as exc:
        raise HTTPException(401,"Invalid Google identity token.") from exc
    return session("google",str(claims["sub"]),claims.get("name",""),claims.get("email",""),claims.get("picture",""))


@router.get("/{provider}/start")
def start(provider:str,origin:str):
    allowed=os.getenv("CLIPPER_ORIGINS","http://localhost:3000,http://127.0.0.1:3000").split(",")
    if origin not in [s.strip() for s in allowed] or provider not in PROVIDERS:
        raise HTTPException(400,"Unsupported origin or provider.")
    client=os.getenv(provider.upper()+"_CLIENT_ID")
    if not client or not os.getenv(provider.upper()+"_CLIENT_SECRET"):
        raise HTTPException(503,"Configure the provider client ID and secret.")
    state=secrets.token_urlsafe(32)
    verifier=secrets.token_urlsafe(48)
    callback=os.getenv("CLIPPER_PUBLIC_URL","http://localhost:8000").rstrip("/")+f"/api/auth/{provider}/callback"
    put("oauth",state,dict(provider=provider,origin=origin,verifier=verifier,callback=callback,expires=time.time()+300))
    url,_,_,scope=PROVIDERS[provider]
    query=dict(client_id=client,redirect_uri=callback,response_type="code",scope=scope,state=state)
    if provider!="twitch":
        query.update(code_challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("="),
                     code_challenge_method="S256")
    return RedirectResponse(url+"?"+urlencode(query))


@router.get("/{provider}/callback")
def callback(provider:str,state:str,code:str=""):
    data=read("oauth",state)
    if not data or data["provider"]!=provider or data["expires"]<time.time() or not remove("oauth",state):
        raise HTTPException(400,"Invalid or expired authorization.")
    _,token_url,profile_url,_=PROVIDERS[provider]
    client=os.environ[provider.upper()+"_CLIENT_ID"]
    form=dict(client_id=client,client_secret=os.environ[provider.upper()+"_CLIENT_SECRET"],
              code=code,redirect_uri=data["callback"],grant_type="authorization_code")
    if provider!="twitch":
        form["code_verifier"]=data["verifier"]
    try:
        token=httpx.post(token_url,data=form,timeout=15).raise_for_status().json()["access_token"]
        headers={"Authorization":"Bearer "+token}
        if provider=="twitch":
            headers["Client-Id"]=client
        profile=httpx.get(profile_url,headers=headers,timeout=15).raise_for_status().json()
        if provider=="google":
            result=session(provider,profile["sub"],profile.get("name",""),profile.get("email",""),profile.get("picture",""))
        else:
            p=profile["data"][0]
            result=session(provider,str(p.get("id") or p["user_id"]),p.get("display_name") or p.get("name",""),
                           p.get("email",""),p.get("profile_image_url") or p.get("profile_picture",""))
    except (httpx.HTTPError,KeyError,IndexError):
        result={"error":"Provider sign-in failed."}
    message=json.dumps({"type":"clippermotion-auth",**result}).replace("<","\\u003c")
    origin=json.dumps(data["origin"])
    return HTMLResponse("<script>if(window.opener){window.opener.postMessage("+message+","+origin+");}window.close();</script>",
                        headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer"})
