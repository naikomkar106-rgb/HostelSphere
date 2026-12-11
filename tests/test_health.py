"""Operational health behavior is independent of the versioned API."""

import asyncio

import httpx
from sqlalchemy.exc import OperationalError

from app.main import create_app


def test_health_is_plain_and_returns_generic_database_failures(sqlite_foundation):
    async def check():
        app = create_app()
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
                ready = await client.get("/healthz")
                assert ready.status_code == 200 and ready.text == "ok"
                assert ready.headers["Cache-Control"] == "no-store"
                assert "/healthz" not in app.openapi()["paths"]

                class Offline:
                    def connect(self):
                        raise OperationalError(None, None, RuntimeError("private configuration detail"))

                app.state.engine = Offline()
                failure = await client.get("/healthz")
                assert failure.status_code == 503 and failure.text == "unavailable"

    asyncio.run(check())
