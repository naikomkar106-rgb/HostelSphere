"""Disposable local fixtures shared by browser and live integration checks."""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import socket
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import time

import bcrypt
import httpx
import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import select

from app.core.config import DEFAULT_GROQ_MODEL, get_settings
from app.core.database import build_engine, build_session_factory
from app.models import UserAccount

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = Path(os.environ.get("HOSTELSPHERE_TEST_EVIDENCE", ROOT / "testing_evidence")).resolve()
ROLES = {
    "student": ("usn", "BROWSER-STUDENT-A", "student", "DEMO-HOSTEL", "DEMO-DEPT", "Sample Resident A"),
    "second": ("usn", "BROWSER-STUDENT-B", "student", "DEMO-HOSTEL", "DEMO-DEPT", "Sample Resident B"),
    "third": ("usn", "BROWSER-STUDENT-C", "student", "DEMO-HOSTEL", "DEMO-DEPT", "Sample Resident C"),
    "warden": ("staff_id", "BROWSER-WARDEN", "warden", "DEMO-HOSTEL", None, "Sample Warden"),
    "other": ("staff_id", "BROWSER-OTHER", "warden", "OTHER-HOSTEL", None, "Sample Other Warden"),
    "principal": ("staff_id", "BROWSER-PRINCIPAL", "principal", None, None, "Sample Principal"),
    "hod": ("staff_id", "BROWSER-HOD", "hod", None, "DEMO-DEPT", "Sample HOD"),
    "admin": ("admin", "BROWSER-ADMIN", "admin", None, None, "Sample Administrator"),
}


def retained_digest():
    database = ROOT / "hostelsphere.db"
    return hashlib.sha256(database.read_bytes()).digest() if database.exists() else None


def write_report(name, document):
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE / name).write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


def dotenv_ignore_verified():
    """Apply the real workspace ignore rules in disposable Git metadata."""
    EVIDENCE.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=EVIDENCE, prefix=".isolated-git-") as temp:
        path = Path(temp)
        (path / ".gitignore").write_bytes((ROOT / ".gitignore").read_bytes())
        subprocess.run(["git", "init", "-q", temp], check=True, capture_output=True)
        ignored = subprocess.run(["git", "-C", temp, "check-ignore", "--quiet", "--no-index", ".env"])
        example = subprocess.run(["git", "-C", temp, "check-ignore", "--quiet", "--no-index", ".env.example"])
        return ignored.returncode == 0 and example.returncode == 1


@contextmanager
def isolated_database(origin, *, key="", model=DEFAULT_GROQ_MODEL, profiles=None, scope_codes=None):
    profiles = ROLES if profiles is None else profiles
    hostels, departments = scope_codes or ("DEMO-HOSTEL,OTHER-HOSTEL", "DEMO-DEPT")
    EVIDENCE.mkdir(exist_ok=True)
    before = retained_digest()
    with TemporaryDirectory(dir=EVIDENCE, prefix=".isolated-db-") as temp:
        db = Path(temp) / "browser.db"
        overrides = {
            "APP_ENV": "test", "DATABASE_URL": "sqlite:///" + db.as_posix(),
            "ENABLE_DEMO_SEED": "false", "HOSTEL_CODES": hostels,
            "DEPARTMENT_CODES": departments, "JWT_SECRET": token_urlsafe(48),
            "AUTH_PUBLIC_ORIGIN": origin, "GROQ_API_KEY": key, "GROQ_MODEL": model,
        }
        prior = {name: os.environ.get(name) for name in overrides}
        os.environ.update(overrides)
        get_settings.cache_clear()
        engine = None
        try:
            settings = get_settings()
            assert settings.database.get_backend_name() == "sqlite"
            assert Path(settings.database.database).resolve() == db.resolve() and not db.exists()
            command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
            engine = build_engine(settings)
            sessions = build_session_factory(engine, settings)
            password = token_urlsafe(24)
            password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=4)).decode()
            with sessions.begin() as session:
                for kind, identifier, role, hostel, department, name in profiles.values():
                    session.add(UserAccount(**{"usn" if kind == "usn" else "staff_id": identifier}, role=role, full_name=name, hostel_code=hostel,
                                            department_code=department, password_hash=password_hash))
            with sessions() as session:
                users = {kind: session.scalar(select(UserAccount.id).where(
                    getattr(UserAccount, "usn" if actor[0] == "usn" else "staff_id") == actor[1])) for kind, actor in profiles.items()}
            with engine.connect() as conn:
                revision = conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
                assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
                assert conn.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
            yield password, users, sessions, revision
        finally:
            if engine is not None:
                engine.dispose()
            for name, value in prior.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            get_settings.cache_clear()
            if retained_digest() != before:
                raise RuntimeError("Retained SQLite database changed during verification.")


@contextmanager
def isolated_server(**database_options):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        origin = f"http://127.0.0.1:{port}"
        with isolated_database(origin, **database_options) as fixture:
            from app.main import create_app

            server = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=port,
                                                  access_log=False, log_level="critical",
                                                  timeout_graceful_shutdown=3))
            thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
            thread.start()
            try:
                with httpx.Client(trust_env=False, timeout=1) as client:
                    for _ in range(40):
                        if not thread.is_alive():
                            raise RuntimeError("Isolated server exited before reporting readiness.")
                        try:
                            if client.get(origin + "/login").status_code == 200:
                                break
                        except httpx.RequestError:
                            pass
                        time.sleep(0.25)
                    else:
                        raise RuntimeError("Isolated server did not become ready.")
                yield origin, fixture
            finally:
                server.should_exit = True
                thread.join(timeout=8)
                if thread.is_alive():
                    raise RuntimeError("Isolated server did not shut down cleanly.")
