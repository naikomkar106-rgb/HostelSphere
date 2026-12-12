"""Verify the configured Groq model and authorized workflows on disposable data."""

from argparse import ArgumentParser
import asyncio
import json
from time import monotonic

import httpx

from app.core.config import Settings
from app.services.ai_generation import provider_problem, unique_fields
from app.services.groq import ProviderFailure, groq_generate, request_json
from testing.isolation import ROOT, ROLES, isolated_database, write_report

ORIGIN = "http://testserver"
API = "/api/v1"
LANGUAGES = {"en": "English", "hi": "Hindi", "mr": "Marathi", "kn": "Kannada"}
STAGES = ("model", "plain", "structured",
          *(f"notice_{language}" for language in LANGUAGES), "manual_fallback")
FATAL = {"AI_AUTH_FAILED", "AI_ACCESS_DENIED", "AI_QUOTA_EXHAUSTED", "AI_MODEL_UNAVAILABLE"}
SAMPLE = {"title": "Leaking tap", "description": "Water is leaking from a tap.",
          "category": "plumbing", "priority": "medium"}
READY_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["answer"],
                "properties": {"answer": {"type": "string", "enum": ["ready"]}}}


OUTAGE_INSTRUCTION = (
    "internet will not available for tommorow on 13 dec and from 6am to 6 pm. "
    "it will availble after than sorry for inconvience"
)


def configuration(env_file=None):
    return Settings(_env_file=env_file or ROOT / ".env", app_env="test",
                    database_url="sqlite:///:memory:", enable_demo_seed=False)


def failure_result(error):
    return {"state": "blocked" if error.source == "transport" else "failed",
            "code": provider_problem(error).code, "provider": error.evidence()}


async def preflight(key, model, results):
    stage = "model"
    try:
        async with asyncio.timeout(8):
            models = await request_json(key, "models")
        if not any(isinstance(row, dict) and row.get("id") == model and row.get("active") is not False
                   for row in (models.get("data") or [])):
            results[stage] = {"state": "failed", "code": "CONFIGURED_MODEL_NOT_LISTED"}
            return False
        results[stage] = {"state": "passed"}
        stage = "plain"
        async with asyncio.timeout(8):
            reply = await groq_generate(key, model, "Reply briefly.", "Say hello.", None)
        if not reply.strip():
            raise ProviderFailure(502, source="response")
        results[stage] = {"state": "passed"}
        stage = "structured"
        async with asyncio.timeout(8):
            reply = await groq_generate(key, model, "Return only the required JSON.",
                                        "Give the answer ready.", READY_SCHEMA)
        if json.loads(reply, object_pairs_hook=unique_fields) != {"answer": "ready"}:
            raise ProviderFailure(502, source="response")
        results[stage] = {"state": "passed"}
        return True
    except TimeoutError:
        results[stage] = failure_result(ProviderFailure(504))
    except ProviderFailure as error:
        results[stage] = failure_result(error)
    except (ValueError, RecursionError):
        results[stage] = failure_result(ProviderFailure(502, source="response"))
    return False


async def login(client, password, actor):
    kind, identifier, *_ = ROLES[actor]
    response = await client.post(API + "/auth/token", headers={"Origin": ORIGIN}, json={
        "identifier_kind": kind, "identifier": identifier, "password": password,
    })
    assert response.status_code == 200, "Synthetic account login failed."
    return {"Origin": ORIGIN, "X-CSRF-Token": response.json()["data"]["csrf_token"]}


async def manual_fallback(password, results):
    from app.main import create_app

    app = create_app()
    async with app.router.lifespan_context(app):
        app.state.ai.generator.secret = None
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=ORIGIN) as client:
            headers = await login(client, password, "warden")
            unavailable = await client.post(API + "/ai/notice-assistance", headers=headers,
                                            json={"instruction": "Announce planned maintenance."})
            assert unavailable.status_code == 503 and unavailable.json()["error"]["code"] == "AI_UNAVAILABLE"
            reply = await client.post(API + "/notices", headers=headers, json={
                "title": "Sample maintenance notice", "body": "Work is planned.", "language": "en",
            })
            assert reply.status_code == 201 and reply.json()["data"]["published_at"] is None
    results["manual_fallback"] = {"state": "passed", "mode": "isolated HTTP with Groq disabled"}


async def workflows(password, model, results):
    from app.main import create_app

    app = create_app()
    async with (app.router.lifespan_context(app),
                httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=ORIGIN) as warden,
                httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=ORIGIN) as alternate):
        generator = app.state.ai.generator
        assert generator.model == model
        warden_headers = await login(warden, password, "warden")
        alternate_headers = await login(alternate, password, "other")
        upstream = None
        attempted = False
        stop = None

        async def once(key, selected_model, system, payload, schema):
            nonlocal attempted, upstream
            if attempted:
                raise upstream or ProviderFailure(504)
            attempted = True
            try:
                return await groq_generate(key, selected_model, system, payload, schema)
            except ProviderFailure as error:
                upstream = error
                raise

        generator.transport = once

        async def generate(stage, client, headers, path, payload):
            nonlocal attempted, upstream, stop
            if stop:
                results[stage] = {"state": "skipped", "detail": "Earlier provider failure.", "stopped_by": stop}
                return None
            attempted, upstream = False, None
            response = await client.post(API + path, headers=headers, json=payload)
            if response.status_code == 200:
                return response.json()["data"]
            code = response.json().get("error", {}).get("code", "UNKNOWN")
            results[stage] = failure_result(upstream) if upstream else {"state": "failed", "code": code}
            if code in FATAL or (upstream and upstream.source == "transport"):
                stop = code
            return None

        for language in LANGUAGES:
            client, headers = (alternate, alternate_headers) if language == "kn" else (warden, warden_headers)
            name = f"notice_{language}"
            draft = await generate(name, client, headers, "/ai/notice-assistance",
                                   {"instruction": f"Announce planned maintenance in {LANGUAGES[language]}."})
            if draft:
                saved = await client.post(API + "/notices", headers=headers, json=draft)
                assert saved.status_code == 201
                row = saved.json()["data"]
                assert row["published_at"] is None and row["language"] == language
                payload = {"reviewed_digest": row["reviewed_digest"]}
                path = API + f"/notices/{row['id']}/publication"
                assert (await client.post(path, headers=headers, json=payload | {"approve": False})).status_code == 422
                published = await client.post(path, headers=headers, json=payload | {"approve": True})
                assert published.status_code == 201 and published.json()["data"]["published_at"]
                results[name] = {"state": "passed", "language": language}


async def main(env_file=None):
    started = monotonic()
    results = {stage: {"state": "skipped"} for stage in STAGES}
    report = {"provider": "Groq Cloud", "checks": results, "maximum_provider_requests": 7}
    try:
        settings = configuration(env_file)
        key = settings.groq_api_key.get_secret_value() if settings.groq_api_key else ""
        report["model"] = settings.groq_model
        report["key_configured"] = bool(key.strip())
        ready = report["key_configured"] and await preflight(key, settings.groq_model, results)
        if not ready:
            reason = "Preflight did not pass." if report["key_configured"] else "GROQ_API_KEY is unset."
            for stage in STAGES:
                if results[stage]["state"] == "skipped":
                    results[stage]["detail"] = reason
        with isolated_database(ORIGIN, key="", model=settings.groq_model) as (password, _, _, revision):
            report["temporary_db_revision"] = revision
            await manual_fallback(password, results)
        if ready:
            with isolated_database(ORIGIN, key=key, model=settings.groq_model) as (password, _, _, _):
                await workflows(password, settings.groq_model, results)
    except Exception as error:
        # Error strings may include provider or configuration inputs.
        report["harness_error"] = type(error).__name__
    finally:
        report["duration_seconds"] = round(monotonic() - started, 2)
        report["counts"] = {state: sum(row["state"] == state for row in results.values())
                            for state in ("passed", "failed", "skipped", "blocked")}
        write_report("live-groq.json", report)
        print(json.dumps(report, indent=2))
    return 0 if all(row["state"] == "passed" for row in results.values()) and "harness_error" not in report else 1


async def verify_outage(env_file=None):
    """Call the actual notice route with the reported synthetic text and live Groq."""
    from app.main import create_app

    started = monotonic()
    report = {"state": "blocked", "provider": "Groq Cloud", "provider_requests": 0, "maximum_provider_requests": 2}
    try:
        settings = configuration(env_file)
        report["model"] = settings.groq_model
        if not settings.groq_api_key or not settings.groq_api_key.get_secret_value().strip():
            report["code"] = "AI_KEY_UNAVAILABLE"
            return 1

        upstream = None

        async def track(*args):
            nonlocal upstream
            # The normal application retries temporary failures. A live audit stops on loss of transport.
            if upstream and upstream.source == "transport":
                raise upstream
            report["provider_requests"] += 1
            try:
                response = await groq_generate(*args)
                upstream = None
                return response
            except ProviderFailure as error:
                upstream = error
                raise

        with isolated_database(ORIGIN, key=settings.groq_api_key.get_secret_value(),
                               model=settings.groq_model) as (password, _, _, revision):
            report["temporary_db_revision"] = revision
            app = create_app()
            async with (app.router.lifespan_context(app),
                        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=ORIGIN) as client):
                app.state.ai.generator.transport = track
                headers = await login(client, password, "warden")
                response = await client.post(API + "/ai/notice-assistance", headers=headers,
                                             json={"instruction": OUTAGE_INSTRUCTION})
                if response.status_code != 200:
                    code = response.json().get("error", {}).get("code", "UNKNOWN")
                    report["state"] = ("blocked" if code in {"AI_AUTH_FAILED", "AI_ACCESS_DENIED", "AI_TIMEOUT"}
                                       or upstream and upstream.source == "transport" else "failed")
                    report["code"] = code
                    if upstream:
                        report["provider_error"] = upstream.evidence()
                    return 1
                draft = response.json()["data"]
                body = draft["body"].casefold()
                if not (any(word in body for word in ("resum", "restor", "available again"))
                        and any(word in body for word in ("apolog", "sorry", "regret"))):
                    report.update(state="failed", code="OUTAGE_WORDING_INCOMPLETE")
                    return 1
                assert not (await client.get(API + "/notices")).json()["data"]
                report.update(state="passed", notice={key: draft[key] for key in ("title", "body", "language")})
                return 0
    except Exception as error:
        report["harness_error"] = type(error).__name__
        return 1
    finally:
        report["duration_seconds"] = round(monotonic() - started, 2)
        write_report("live-groq-outage.json", report)
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--notice-outage", action="store_true")
    parser.add_argument("--env-file")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(verify_outage(args.env_file) if args.notice_outage else main(args.env_file)))
