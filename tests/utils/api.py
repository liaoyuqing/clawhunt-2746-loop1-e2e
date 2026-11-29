"""Thin HTTP client used by the API-level assertions."""
from __future__ import annotations

from typing import Any, Optional

import httpx


class ApiClient:
    """Cookie-preserving JSON client for the stub CRM endpoints."""

    def __init__(self, base_url: str, timeout: float = 15.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(base_url=self.base_url, timeout=timeout, follow_redirects=False)

    def close(self) -> None:
        self._client.close()

    def login(self, employee_no: str, password: str) -> dict[str, Any]:
        response = self._client.post(
            "/api/auth/login", json={"employee_no": employee_no, "password": password}
        )
        response.raise_for_status()
        return response.json()

    def get(self, path: str, **params: Any) -> httpx.Response:
        return self._client.get(path, params=params or None)

    def post(self, path: str, payload: Optional[dict[str, Any]] = None) -> httpx.Response:
        return self._client.post(path, json=payload or {})

    def delete(self, path: str) -> httpx.Response:
        return self._client.delete(path)

    def company(self, company_id: str) -> dict[str, Any]:
        response = self.get("/api/crm/companies/%s" % company_id)
        response.raise_for_status()
        return response.json()

    def company_total(self) -> int:
        response = self.get("/api/crm/companies", page=1, page_size=1)
        response.raise_for_status()
        return int(response.json()["total"])

    def contacts(self, company_id: str) -> dict[str, Any]:
        response = self.get("/api/crm/companies/%s/contacts" % company_id)
        response.raise_for_status()
        return response.json()

    def baseline(self, companies: list[dict[str, Any]]) -> dict[str, Any]:
        response = self.post("/api/e2e/baseline", {"companies": companies})
        response.raise_for_status()
        return response.json()

    def soft_delete(self, company_id: str) -> None:
        response = self.delete("/api/crm/companies/%s" % company_id)
        response.raise_for_status()

