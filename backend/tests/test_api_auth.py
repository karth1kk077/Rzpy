import asyncio
import unittest
from secrets import token_hex
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings
from app.main import app


READ_ROUTES = [
    "/api/session",
    "/api/dashboard",
    "/api/transactions",
    "/api/transactions/1",
    "/api/policy-rules",
]
WRITE_ROUTES = [
    ("POST", "/api/seed?count=1"),
    ("POST", "/api/transactions/1/process"),
    ("PUT", "/api/transactions/1/mark-recovered"),
]


class ApiAuthorizationTests(unittest.TestCase):
    def setUp(self):
        viewer_token = token_hex(32)
        operator_token = token_hex(32)
        self.viewer = {"Authorization": f"Bearer {viewer_token}"}
        self.operator = {"Authorization": f"Bearer {operator_token}"}
        self.enterContext(patch.multiple(
            settings,
            API_VIEWER_TOKEN=SecretStr(viewer_token),
            API_OPERATOR_TOKEN=SecretStr(operator_token),
            GEMINI_API_KEY="placeholder_gemini_key",
        ))

        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.addCleanup(lambda: asyncio.run(engine.dispose()))
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        self.enterContext(patch.multiple("app.models.database", engine=engine, SessionLocal=sessions))
        self.enterContext(patch("app.seed.synthetic_data.SessionLocal", sessions))
        self.client = self.enterContext(TestClient(app))

    def test_all_api_routes_require_a_valid_token(self):
        routes = [("GET", path) for path in READ_ROUTES] + WRITE_ROUTES
        for method, path in routes:
            for headers in ({}, {"Authorization": "Bearer invalid"}, {"Authorization": "Basic invalid"}):
                with self.subTest(method=method, path=path, headers=headers):
                    response = self.client.request(method, path, headers=headers)
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.headers["WWW-Authenticate"], "Bearer")
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_viewer_can_read_but_cannot_change_transactions(self):
        for method, path in WRITE_ROUTES:
            with self.subTest(method=method, path=path):
                self.assertEqual(self.client.request(method, path, headers=self.viewer).status_code, 403)

        self.assertEqual(self.client.post("/api/seed?count=1", headers=self.operator).status_code, 200)
        for path in READ_ROUTES:
            with self.subTest(path=path):
                response = self.client.get(path, headers=self.viewer)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(self.client.get("/api/session", headers=self.viewer).json(), {"role": "viewer"})

    def test_operator_can_run_recovery_actions(self):
        self.assertEqual(self.client.get("/api/session", headers=self.operator).json(), {"role": "operator"})
        for method, path in WRITE_ROUTES:
            with self.subTest(method=method, path=path):
                self.assertEqual(self.client.request(method, path, headers=self.operator).status_code, 200)
        detail = self.client.get("/api/transactions/1", headers=self.viewer).json()
        self.assertEqual(detail["transaction"]["status"], "recovered")
        self.assertIn("marked_recovered", [entry["event"] for entry in detail["audit_log"]])

    def test_unconfigured_tokens_grant_no_access(self):
        with patch.multiple(settings, API_VIEWER_TOKEN=None, API_OPERATOR_TOKEN=None):
            self.assertEqual(self.client.get("/api/dashboard", headers=self.operator).status_code, 401)

    def test_only_configured_frontend_origins_can_send_browser_requests(self):
        for origin, expected_status in (("http://127.0.0.1:3000", 200), ("https://other.example", 400)):
            with self.subTest(origin=origin):
                response = self.client.options("/api/seed", headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "authorization",
                })
                self.assertEqual(response.status_code, expected_status)
