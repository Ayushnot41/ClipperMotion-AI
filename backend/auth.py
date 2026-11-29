"""Studio authentication with loopback compatibility and strict token enforcement option."""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import smtplib
import time
from email.message import EmailMessage
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response

from .storage import put, read, remove

router = APIRouter(prefix="/api/auth")
PLAN = "Free Forever (No Watermark)"
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _is_loopback(req: Request) -> bool:
    host = req.client.host if req.client else ""
    return host in LOOPBACK_HOSTS


def session(
    resp: Response,
    subject: str,
    name: str,
    email: str,
    provider: str,
    *,
    verified: bool = False,
) -> dict[str, Any]:
    user = {
        "id": digest(subject),
        "name": name,
        "email": email,
        "provider": provider,
        "plan": PLAN,
        "verified": verified,
    }
    token = secrets.token_urlsafe(40)
    put(
        "session",
        digest(token),
        {"user": user, "expires": time.time() + 14 * 86400},
    )
    resp.set_cookie(
        "cm_session",
        token,
        httponly=True,
        samesite="lax",
        max_age=14 * 86400,
    )
    return {"user": user, "token": token}


def _extract_token(req: Request) -> str:
    auth_header = req.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        tok = auth_header.removeprefix("Bearer ").strip()
        if tok and tok != "local-free-session":
            return tok
    return req.cookies.get("cm_session", "").strip()


def current(req: Request) -> dict[str, Any]:
    token = _extract_token(req)
    if token:
        data = read("session", digest(token))
        if data and data["expires"] >= time.time():
            return data["user"]
        if os.environ.get("CLIPPER_REQUIRE_AUTH", "0") == "1":
            raise HTTPException(401, "Sign in to the studio.")
    if (
        os.environ.get("CLIPPER_REQUIRE_AUTH", "0") != "1"
        and os.environ.get("CLIPPER_LOCAL", "1") == "1"
        and _is_loopback(req)
    ):
        return {
            "id": digest("local-workspace"),
            "name": "Local Studio Creator",
            "email": "studio@localhost",
            "provider": "email",
            "plan": PLAN,
            "verified": False,
        }
    raise HTTPException(401, "Sign in to the studio.")


@router.get("/me")
def me(req: Request):
    return {"user": current(req)}


@router.post("/logout")
def logout(req: Request, resp: Response):
    token = _extract_token(req)
    if token:
        remove("session", digest(token))
    resp.delete_cookie("cm_session")
    return {"ok": True}


@router.post("/local")
@router.post("/login")
def local_or_login(req: Request, resp: Response, body: dict[str, Any] | None = None):
    if not _is_loopback(req) or os.environ.get("CLIPPER_LOCAL", "1") != "1":
        raise HTTPException(403, "Local studio sign-in requires a loopback connection.")
    payload = body or {}
    provider = str(payload.get("provider", "email"))
    addr = str(payload.get("email", "creator@clippermotion.ai")).strip()
    name = str(payload.get("name") or (addr.split("@")[0] if "@" in addr else "Ayush Creator"))
    return session(resp, f"local:{provider}:{addr}", name, addr, provider, verified=False)


@router.post("/google")
def google(body: dict[str, Any], req: Request, resp: Response):
    audience = os.getenv("GOOGLE_CLIENT_ID")
    token_str = str(body.get("idToken") or "").strip()
    if audience and token_str:
        from google.auth.transport.requests import Request as GoogleRequest
        from google.oauth2 import id_token

        try:
            info = id_token.verify_oauth2_token(token_str, GoogleRequest(), audience)
            if not info.get("email_verified"):
                raise ValueError("Unverified Google account.")
            return session(
                resp,
                "google:" + str(info["sub"]),
                info.get("name", info["email"]),
                info["email"],
                "google",
                verified=True,
            )
        except ValueError as exc:
            raise HTTPException(401, "Google credential verification failed.") from exc

    if _is_loopback(req) and os.environ.get("CLIPPER_LOCAL", "1") == "1":
        addr = str(body.get("email") or "creator@clippermotion.ai").strip()
        name = str(body.get("name") or "Ayush Creator").strip()
        return session(resp, "local:google:" + addr, name, addr, "google", verified=False)

    raise HTTPException(503, "Google sign-in requires GOOGLE_CLIENT_ID.")


@router.post("/email")
def email(body: dict[str, Any], req: Request, resp: Response):
    provider = str(body.get("provider", "email"))
    addr = str(body.get("email") or "").lower().strip()
    host = os.getenv("SMTP_HOST")

    if provider == "email" and host and body.get("code") is not None:
        if len(addr) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", addr):
            raise HTTPException(422, "Enter a valid email.")
        key = digest(addr)
        previous = read("challenge", key)
        if not previous or previous["expires"] < time.time() or previous["attempts"] >= 5:
            raise HTTPException(401, "Request a new code.")
        previous["attempts"] += 1
        put("challenge", key, previous)
        if not hmac.compare_digest(previous["hash"], digest(previous["salt"] + str(body["code"]))):
            raise HTTPException(401, "The email code is invalid.")
        remove("challenge", key)
        return session(resp, "email:" + addr, addr.split("@")[0], addr, "email", verified=True)

    if provider == "email" and host and not body.get("code") and os.environ.get("CLIPPER_EMAIL_OTP") == "1":
        if len(addr) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", addr):
            raise HTTPException(422, "Enter a valid email.")
        key = digest(addr)
        code = f"{secrets.randbelow(1000000):06}"
        salt = secrets.token_hex(24)
        put("challenge", key, {"hash": digest(salt + code), "salt": salt, "expires": time.time() + 600, "attempts": 0})
        msg = EmailMessage()
        msg["From"] = os.environ["SMTP_FROM"]
        msg["To"] = addr
        msg["Subject"] = "Your ClipperMotion sign-in code"
        msg.set_content(f"Your sign-in code is {code}. It expires in ten minutes.")
        try:
            with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=18) as smtp:
                smtp.starttls()
                if os.getenv("SMTP_USER"):
                    smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
                smtp.send_message(msg)
        except (OSError, smtplib.SMTPException) as exc:
            remove("challenge", key)
            raise HTTPException(503, "Email delivery failed.") from exc
        return {"ok": True, "message": "Check your email for the sign-in code."}

    if _is_loopback(req) and os.environ.get("CLIPPER_LOCAL", "1") == "1":
        if provider not in ("google", "apple", "twitch", "kick", "email"):
            raise HTTPException(422, "Unsupported sign-in provider.")
        resolved_email = addr or f"{provider}@clippermotion.ai"
        display_names = {
            "google": "Google Creator",
            "apple": "Apple Creator",
            "twitch": "Twitch Streamer",
            "kick": "Kick Streamer",
            "email": resolved_email.split("@")[0],
        }
        return session(
            resp,
            f"local:{provider}:{resolved_email}",
            display_names[provider],
            resolved_email,
            provider,
            verified=False,
        )

    raise HTTPException(503, "Email authentication requires SMTP configuration.")
