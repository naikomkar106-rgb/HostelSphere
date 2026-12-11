"""Groq adapter regression coverage carried forward from the provider diagnostics."""

import asyncio
from json import dumps, loads

import httpx
import pytest

from app.services import ai_generation, groq
from testing import live_groq

PRIVATE_MARKER = "synthetic-private-value"
MODEL = "openai/gpt-oss-20b"


@pytest.mark.parametrize(("status", "code", "expected"), [
    (400, "invalid_request_error", "AI_REQUEST_REJECTED"),
    (404, "model_not_found", "AI_MODEL_UNAVAILABLE"),
    (400, "invalid_api_key", "AI_AUTH_FAILED"),
    (401, None, "AI_AUTH_FAILED"),
    (403, None, "AI_ACCESS_DENIED"),
    (429, "rate_limit_exceeded", "AI_QUOTA_EXHAUSTED"),
    (400, "json_validate_failed", "AI_OUTPUT_INVALID"),
])
def test_provider_error_classification_and_redaction(status, code, expected):
    failure = groq.provider_http_failure(status, {"error": {
        "message": PRIVATE_MARKER, "type": "invalid_request_error", "code": code,
        "param": PRIVATE_MARKER, "failed_generation": PRIVATE_MARKER,
    }})
    assert ai_generation.provider_problem(failure).code == expected
    evidence = failure.evidence()
    assert evidence["http_status"] == status and evidence["request_problem"] is None
    assert PRIVATE_MARKER not in dumps(evidence) and PRIVATE_MARKER not in str(failure)


def test_groq_model_plain_and_strict_wire_requests(monkeypatch):
    requests = []
    suggestion = {"title": "Water leak", "description": "A tap is leaking.", "category": "plumbing",
                  "priority": "medium"}

    def respond(request):
        assert request.url.scheme == "https" and request.url.host == "api.groq.com"
        assert request.headers["Authorization"] == "Bearer " + PRIVATE_MARKER
        payload = loads(request.content) if request.content else None
        requests.append((request.method, request.url.path, payload))
        if payload is None:
            return httpx.Response(200, json={"data": [{"id": MODEL, "active": True}]})
        if "response_format" not in payload:
            content = "Hello"
        elif payload["response_format"]["json_schema"]["schema"] == live_groq.READY_SCHEMA:
            content = '{"answer":"ready"}'
        else:
            content = dumps(suggestion)
        return httpx.Response(200, json={
            "choices": [{"finish_reason": "stop", "message": {"content": content}}],
        })

    monkeypatch.setattr(groq, "groq_client", lambda: httpx.AsyncClient(
        base_url=groq.ENDPOINT, transport=httpx.MockTransport(respond)))
    evidence = {key: {"state": "skipped"} for key in live_groq.STAGES}
    assert asyncio.run(live_groq.preflight(PRIVATE_MARKER, MODEL, evidence))
    assert [evidence[key]["state"] for key in ("model", "plain", "structured")] == ["passed"] * 3
    result = asyncio.run(groq.groq_generate(PRIVATE_MARKER, MODEL, "System instructions",
                                            '{"issue_concepts":["tap"]}', ai_generation.provider_schema(ai_generation.ComplaintDraft)))
    assert ai_generation.validate_suggestion(result, ai_generation.ComplaintDraft) == suggestion
    assert [path for _, path, _ in requests] == ["/openai/v1/models"] + ["/openai/v1/chat/completions"] * 3
    assert "response_format" not in requests[1][2]
    structured = requests[-1][2]
    schema = structured["response_format"]["json_schema"]
    assert schema["strict"] and not schema["schema"]["additionalProperties"]
    assert set(schema["schema"]["properties"]) == set(schema["schema"]["required"])
    assert [row["role"] for row in structured["messages"]] == ["system", "user"]
    assert "tools" not in structured and "tool_choice" not in structured
    assert PRIVATE_MARKER not in dumps(requests)


@pytest.mark.parametrize("choice", [
    {"finish_reason": "length", "message": {"content": "{}"}},
    {"finish_reason": "stop", "message": {"content": "{}", "tool_calls": [{"id": "unexpected"}]}},
    {"finish_reason": "stop", "message": {"content": "{}", "refusal": "denied"}},
    {"finish_reason": "stop", "message": {"content": None}},
])
def test_provider_rejects_truncated_and_untrusted_envelopes(monkeypatch, choice):
    async def reply(*args):
        return {"choices": [choice]}

    monkeypatch.setattr(groq, "request_json", reply)
    with pytest.raises(groq.ProviderFailure) as failure:
        asyncio.run(groq.groq_generate(PRIVATE_MARKER, MODEL, "system", "sample", None))
    assert ai_generation.provider_problem(failure.value).code == "AI_OUTPUT_INVALID"


def test_failed_plain_preflight_does_not_send_structured_request(monkeypatch):
    async def models(*args):
        return {"data": [{"id": MODEL}]}

    called = []

    async def deny(*args):
        called.append(args[-1])
        raise groq.ProviderFailure(401, source="provider")

    monkeypatch.setattr(live_groq, "request_json", models)
    monkeypatch.setattr(live_groq, "groq_generate", deny)
    stages = {key: {"state": "skipped"} for key in live_groq.STAGES}
    assert not asyncio.run(live_groq.preflight(PRIVATE_MARKER, MODEL, stages))
    assert called == [None] and stages["plain"]["code"] == "AI_AUTH_FAILED"
    assert stages["structured"]["state"] == "skipped"


def test_configuration_uses_process_override_and_root_dotenv(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("GROQ_MODEL=openai/gpt-oss-120b\nGEMINI_API_KEY=retired-fixture\n", encoding="utf-8")
    monkeypatch.setattr(live_groq, "ROOT", tmp_path)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert live_groq.configuration().groq_model == "openai/gpt-oss-120b"
    assert live_groq.configuration().groq_api_key is None
    monkeypatch.setenv("GROQ_MODEL", MODEL)
    configured = live_groq.configuration()
    assert configured.groq_model == MODEL and configured.database.get_backend_name() == "sqlite"
