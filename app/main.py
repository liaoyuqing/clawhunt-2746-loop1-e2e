"""FastAPI application that stands in for the S2-CRM slice during loop-1 e2e runs."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Any, Optional

from fastapi import Body, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import service
from .config import Settings, load_settings
from .db import build_engine, build_session_factory, create_schema

STATIC_DIR = Path(__file__).parent / "static"
PAGES_DIR = STATIC_DIR / "pages"
COOKIE_NAME = "crm_session"


def _sign(secret: str, payload: bytes) -> str:
    digest = hmac.new(secret.encode(), payload, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def issue_token(secret: str, data: dict[str, Any]) -> str:
    raw = json.dumps(data, separators=(",", ":"), sort_keys=True).encode()
    body = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    return body + "." + _sign(secret, body.encode())


def read_token(secret: str, token: str) -> Optional[dict[str, Any]]:
    if not token or "." not in token:
        return None
    body, signature = token.rsplit(".", 1)
    if not hmac.compare_digest(signature, _sign(secret, body.encode())):
        return None
    padded = body + "=" * (-len(body) % 4)
    try:
        return json.loads(base64.urlsafe_b64decode(padded.encode()).decode())
    except (ValueError, json.JSONDecodeError):
        return None


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    settings = settings or load_settings()
    engine = build_engine(settings.database_url)
    create_schema(engine)
    factory = build_session_factory(engine)

    app = FastAPI(title="Loop-1 CRM stub", version="1.0.0")
    app.state.settings = settings
    app.state.engine = engine
    app.state.factory = factory

    def ctx() -> dict[str, str]:
        return {"org_id": settings.org_id, "site_id": settings.site_id}

    def current_user(request: Request) -> dict[str, Any]:
        user = read_token(settings.secret_key, request.cookies.get(COOKIE_NAME, ""))
        if not user:
            raise HTTPException(status_code=401, detail="not signed in")
        return user

    def request_ctx(user: dict[str, Any]) -> dict[str, str]:
        return {**ctx(), "user_id": user["user_id"]}

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/auth/login")
    def login(response: Response, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        employee_no = str(payload.get("employee_no") or "").strip()
        password = str(payload.get("password") or "")
        expected_no = os.environ.get("CRM_E2E_MEMBER_MANAGER_NO", "MM-0001")
        expected_pw = os.environ.get("CRM_E2E_MEMBER_MANAGER_PASSWORD", "crm-demo-pass")
        if employee_no != expected_no or password != expected_pw:
            raise HTTPException(status_code=401, detail="wrong credentials")
        data = {
            "user_id": settings.member_manager_id,
            "name": settings.member_manager_name,
            "role": "member_manager",
        }
        response.set_cookie(
            COOKIE_NAME,
            issue_token(settings.secret_key, data),
            httponly=True,
            samesite="lax",
            max_age=3600,
        )
        return {"user_id": data["user_id"], "name": data["name"], "role": data["role"]}

    @app.post("/api/auth/logout")
    def logout(response: Response) -> dict[str, bool]:
        response.delete_cookie(COOKIE_NAME)
        return {"ok": True}

    @app.get("/api/auth/me")
    def me(user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
        return user

    @app.get("/api/crm/companies")
    def list_companies(
        q: str = "",
        page: int = 1,
        page_size: int = 20,
        user: dict[str, Any] = Depends(current_user),
    ) -> dict[str, Any]:
        page = max(1, page)
        page_size = min(max(1, page_size), 100)
        with factory() as session:
            return service.search_companies(session, settings.org_id, q, page, page_size)

    @app.post("/api/crm/companies", status_code=201)
    def create_company(
        payload: dict[str, Any] = Body(...),
        user: dict[str, Any] = Depends(current_user),
    ) -> dict[str, Any]:
        with factory() as session:
            try:
                return service.create_company(session, payload, request_ctx(user))
            except service.ValidationFailed as exc:
                session.rollback()
                raise HTTPException(status_code=422, detail={"errors": exc.errors})

    @app.get("/api/crm/companies/{company_id}")
    def get_company(company_id: str, user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
        with factory() as session:
            company = service.find_active_company(session, settings.org_id, company_id)
            if company is None:
                raise HTTPException(status_code=404, detail="company not found")
            return service.company_to_dict(company)

    @app.delete("/api/crm/companies/{company_id}")
    def delete_company(company_id: str, user: dict[str, Any] = Depends(current_user)) -> dict[str, bool]:
        with factory() as session:
            company = service.find_active_company(session, settings.org_id, company_id)
            if company is None:
                raise HTTPException(status_code=404, detail="company not found")
            service.soft_delete_company(session, company, request_ctx(user))
            return {"deleted": True}

    @app.get("/api/crm/companies/{company_id}/contacts")
    def list_contacts(company_id: str, user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
        with factory() as session:
            company = service.find_active_company(session, settings.org_id, company_id)
            if company is None:
                raise HTTPException(status_code=404, detail="company not found")
            items = [service.contact_to_dict(item) for item in (company.contacts or []) if item.deleted_at is None]
            return {
                "items": items,
                "total": len(items),
                "decision_maker_count": sum(1 for item in items if item["decision_maker"]),
            }

    @app.post("/api/crm/companies/{company_id}/contacts", status_code=201)
    def create_contact(
        company_id: str,
        payload: dict[str, Any] = Body(...),
        user: dict[str, Any] = Depends(current_user),
    ) -> dict[str, Any]:
        with factory() as session:
            company = service.find_active_company(session, settings.org_id, company_id)
            if company is None:
                raise HTTPException(status_code=404, detail="company not found")
            try:
                return service.create_contact(session, company, payload, request_ctx(user))
            except service.ValidationFailed as exc:
                session.rollback()
                raise HTTPException(status_code=422, detail={"errors": exc.errors})

    @app.post("/api/e2e/baseline")
    def load_baseline(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        if os.environ.get("CRM_E2E_ALLOW_BASELINE", "1") != "1":
            raise HTTPException(status_code=403, detail="baseline endpoint disabled")
        companies = payload.get("companies") or []
        with factory() as session:
            result = service.ensure_baseline(
                session,
                {**ctx(), "user_id": settings.member_manager_id},
                companies,
            )
        return result

    def page(name: str) -> HTMLResponse:
        return HTMLResponse((PAGES_DIR / name).read_text(encoding="utf-8"))

    @app.get("/", include_in_schema=False)
    def index() -> RedirectResponse:
        return RedirectResponse("/crm/companies")

    @app.get("/crm/login", include_in_schema=False)
    def login_page() -> HTMLResponse:
        return page("login.html")

    def guarded_page(request: Request, name: str):
        user = read_token(settings.secret_key, request.cookies.get(COOKIE_NAME, ""))
        if not user:
            return RedirectResponse("/crm/login?next=" + request.url.path)
        return page(name)

    @app.get("/crm/companies", include_in_schema=False)
    def companies_page(request: Request):
        return guarded_page(request, "companies.html")

    @app.get("/crm/companies/new", include_in_schema=False)
    def company_new_page(request: Request):
        return guarded_page(request, "company-new.html")

    @app.get("/crm/companies/{company_id}", include_in_schema=False)
    def company_detail_page(company_id: str, request: Request):
        return guarded_page(request, "company-detail.html")

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    return app


app = create_app() if os.environ.get("CRM_E2E_DATABASE_URL") else None

