"""Bounded Groq Cloud transport. Do not retain provider payloads in errors."""

import json
from typing import Any

import httpx

ENDPOINT = "https://api.groq.com/openai/v1"
REQUEST_TIMEOUT_SECONDS = 6.5
MAX_RESPONSE_BYTES = 256_000
ALLOWED_CODES = {
    "invalid_api_key", "model_not_found", "model_decommissioned", "rate_limit_exceeded",
    "json_validate_failed", "invalid_request_error", "unsupported_value",
}
ALLOWED_TYPES = {"invalid_request_error", "authentication_error", "rate_limit_error", "server_error"}


class ProviderFailure(Exception):
    def __init__(self, status: int, *, source="transport", code=None, kind=None, request_problem=None, rejection=None):
        super().__init__(f"AI {source} failure ({status})")
        self.status = status
        self.source = source
        self.code = code
        self.kind = kind
        self.request_problem = request_problem
        self.rejection = rejection

    def evidence(self):
        return {"source": self.source, "http_status": self.status if self.source == "provider" else None,
                "provider_code": self.code, "provider_type": self.kind, "request_problem": self.request_problem,
                "rejection": self.rejection}


def provider_http_failure(status, data):
    detail = data.get("error") if isinstance(data, dict) else None
    detail = detail if isinstance(detail, dict) else {}
    code, kind, field = (detail.get(name) for name in ("code", "type", "param"))
    return ProviderFailure(
        status, source="provider",
        code=code if isinstance(code, str) and code in ALLOWED_CODES else None,
        kind=kind if isinstance(kind, str) and kind in ALLOWED_TYPES else None,
        request_problem=field if isinstance(field, str) and field in {"model", "response_format", "messages"} else None,
    )


def groq_client():
    return httpx.AsyncClient(base_url=ENDPOINT, timeout=httpx.Timeout(REQUEST_TIMEOUT_SECONDS),
                             trust_env=False, follow_redirects=False)


async def request_json(api_key, path, payload=None):
    try:
        async with groq_client() as client:
            async with client.stream("GET" if payload is None else "POST", path, json=payload,
                                     headers={"Authorization": f"Bearer {api_key}"}) as response:
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
                        if response.is_success:
                            raise ProviderFailure(502, source="response", rejection="provider_response_size")
                        raise ProviderFailure(response.status_code, source="provider")
                    body.extend(chunk)
                try:
                    data = json.loads(body)
                except (ValueError, RecursionError):
                    data = None
                if not response.is_success:
                    raise provider_http_failure(response.status_code, data)
                if not isinstance(data, dict):
                    raise ProviderFailure(502, source="response", rejection="provider_envelope")
                return data
    except httpx.TimeoutException:
        raise ProviderFailure(504) from None
    except httpx.RequestError:
        raise ProviderFailure(503) from None


async def groq_generate(api_key, model, system, contents, schema):
    messages = [{"role": "system", "content": system}, {"role": "user", "content": contents}]
    payload: dict[str, Any] = {"model": model, "messages": messages, "max_completion_tokens": 2048}
    if schema is not None:
        payload["response_format"] = {"type": "json_schema", "json_schema": {
            "name": "hostelsphere_suggestion", "strict": True, "schema": schema,
        }}
    data = await request_json(api_key, "chat/completions", payload)
    choices = data.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        raise ProviderFailure(502, source="response", rejection="provider_envelope")
    choice = choices[0]
    message = choice.get("message")
    if choice.get("finish_reason") == "length":
        raise ProviderFailure(502, source="response", rejection="provider_truncated")
    if isinstance(message, dict) and (message.get("refusal") or message.get("tool_calls") or message.get("function_call")):
        raise ProviderFailure(502, source="response", rejection="provider_refusal_or_tool")
    if (choice.get("finish_reason") != "stop" or not isinstance(message, dict)
            or not isinstance(message.get("content"), str)):
        raise ProviderFailure(502, source="response", rejection="provider_content")
    return message["content"]
