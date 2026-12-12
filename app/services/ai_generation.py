"""Structured AI suggestions, local validation and generation policy."""

import asyncio
from json import dumps, loads
import logging
from typing import Annotated, Literal
from unicodedata import category, name

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.core.auth_security import LoginRateLimiter
from app.services.ai_privacy import PRIVATE_NOTICE
from app.services.notice_facts import preserves_notice_facts
from app.services.groq import ProviderFailure, groq_generate
from app.services.hostel_operations import OperationProblem

Language = Literal["en", "hi", "mr", "kn"]
Category = Literal["electrical", "plumbing", "cleanliness", "internet", "furniture", "safety", "other"]
Priority = Literal["low", "medium", "high"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Paragraph = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2400)]


class Suggestion(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ComplaintDraft(Suggestion):
    title: Title
    description: Paragraph
    category: Category
    priority: Priority


class NoticeDraft(Suggestion):
    title: Title
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=6000)]
    language: Language


def provider_problem(error):
    status, code = error.status, error.code
    if status == 401 or code == "invalid_api_key" or error.kind == "authentication_error":
        return OperationProblem(503, "AI_AUTH_FAILED", "AI provider authentication failed. Continue manually.")
    if status == 403:
        return OperationProblem(503, "AI_ACCESS_DENIED", "AI provider access was denied. Continue manually.")
    if status == 429 or code == "rate_limit_exceeded":
        return OperationProblem(503, "AI_QUOTA_EXHAUSTED", "AI quota is unavailable. Continue manually.")
    if status == 404 or code in {"model_not_found", "model_decommissioned"}:
        return OperationProblem(503, "AI_MODEL_UNAVAILABLE", "The configured AI model is unavailable. Continue manually.")
    if error.source == "response" or code == "json_validate_failed":
        return OperationProblem(502, "AI_OUTPUT_INVALID", "The AI response could not be used. Continue manually.")
    if status in {400, 422}:
        return OperationProblem(503, "AI_REQUEST_REJECTED", "The AI provider rejected the generation request. Continue manually.")
    if status == 504:
        return OperationProblem(503, "AI_TIMEOUT", "AI assistance timed out. Continue manually or retry.")
    return OperationProblem(503, "AI_UNAVAILABLE", "AI assistance is unavailable. Continue manually.")


def provider_schema(output):
    # Use a small supported schema subset. Full constraints are validated again locally.
    schema = output.model_json_schema()
    for item in schema["properties"].values():
        for field in ("title", "minLength", "maxLength"):
            item.pop(field, None)
        if "items" in item:
            for field in ("minLength", "maxLength"):
                item["items"].pop(field, None)
    schema.pop("title", None)
    return schema


logger = logging.getLogger(__name__)
SCRIPTS = {"en": "LATIN", "hi": "DEVANAGARI", "mr": "DEVANAGARI", "kn": "KANNADA"}
CORRECTION = (
    " Return only the required JSON object, with a concise, complete notice in the supplied language. "
    "Check every date, time, amount and condition against the source. Do not omit or add operational facts."
)


class DuplicateFields(ValueError):
    """A structured response repeated a JSON key."""


class InvalidSuggestion(OperationProblem):
    def __init__(self, rejection):
        super().__init__(502, "AI_OUTPUT_INVALID", "The AI response could not be used. Continue manually or regenerate.")
        self.rejection = rejection


def unique_fields(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise DuplicateFields("Duplicate JSON field")
    return data


def validate_suggestion(raw, output, *, allowed_source=None, expected_language=None):
    if not isinstance(raw, str) or len(raw) > 20_000:
        raise InvalidSuggestion("output_size_or_type")
    try:
        parsed = loads(raw, object_pairs_hook=unique_fields)
    except DuplicateFields:
        raise InvalidSuggestion("duplicate_json_fields") from None
    except (ValueError, RecursionError):
        raise InvalidSuggestion("invalid_json") from None
    try:
        data = output.model_validate(parsed).model_dump()
    except ValueError:
        raise InvalidSuggestion("structured_schema") from None
    for value in data.values():
        for text in value if isinstance(value, list) else [value]:
            if (any(char in "<>" or (category(char) in {"Cc", "Cs"} and char not in "\n\t")
                    or (char.isnumeric() and not char.isdecimal()) for char in text)
                    or any(cue in text.casefold() for cue in ("http:", "https:", "www.", "javascript:", "mailto:", "upi:"))):
                raise InvalidSuggestion("unsafe_output")
            if output is not NoticeDraft and any(char.isdecimal() for char in text):
                raise InvalidSuggestion("numeric_facts")

    if output is NoticeDraft:
        if any(PRIVATE_NOTICE.search(data[field]) for field in ("title", "body")):
            raise InvalidSuggestion("private_output")
        if expected_language is not None and (data["language"] != expected_language or not all(
            any(char.isalpha() and name(char, "").startswith(SCRIPTS[expected_language] + " ") for char in data[field])
            for field in ("title", "body")
        )):
            raise InvalidSuggestion("language")
        if not preserves_notice_facts(allowed_source or "", data["title"], data["body"]):
            raise InvalidSuggestion("numeric_facts")
    return data


class AiGenerationService:
    def __init__(self, secret, model, *, transport=groq_generate, sleep=asyncio.sleep):
        self.secret = secret
        self.model = model
        self.transport = transport
        self.sleep = sleep
        self.actor_limit = LoginRateLimiter(limit=4, window=60)
        self.worker_limit = LoginRateLimiter(limit=30, window=60)

    async def generate(self, actor_id, instructions, safe_data, output, *, allowed_source=None, expected_language=None):
        if self.secret is None or not self.secret.get_secret_value().strip():
            raise OperationProblem(503, "AI_UNAVAILABLE", "AI assistance is not configured. Continue manually.")
        if self.actor_limit.retry_after(str(actor_id)) is not None or self.worker_limit.retry_after("groq") is not None:
            raise OperationProblem(429, "AI_RATE_LIMITED", "AI request limit reached. Wait a minute or continue manually.")

        schema = provider_schema(output)
        contents = dumps(safe_data, ensure_ascii=True)
        for attempt in range(2):
            try:
                async with asyncio.timeout(8):
                    raw = await self.transport(self.secret.get_secret_value(), self.model, instructions, contents, schema)
                return validate_suggestion(raw, output, allowed_source=allowed_source, expected_language=expected_language)
            except InvalidSuggestion as error:
                if output is NoticeDraft:
                    logger.warning("Notice generation rejected: %s (attempt %d)", error.rejection, attempt + 1)
                    if attempt == 0 and error.rejection not in {"unsafe_output", "private_output"}:
                        instructions += CORRECTION
                        continue
                raise
            except TimeoutError:
                failure = ProviderFailure(504)
            except ProviderFailure as error:
                failure = error

            problem = provider_problem(failure)
            if output is NoticeDraft:
                rejection = failure.rejection or ("provider_schema" if failure.code == "json_validate_failed" else problem.code)
                logger.warning("Notice generation rejected: %s (attempt %d)", rejection, attempt + 1)
            if attempt == 0:
                if failure.status in {500, 502, 503, 504, 529} and problem.code in {"AI_UNAVAILABLE", "AI_TIMEOUT"}:
                    await self.sleep(0.25)
                    continue
                if (output is NoticeDraft and problem.code == "AI_OUTPUT_INVALID"
                        and failure.rejection != "provider_refusal_or_tool"):
                    instructions += CORRECTION
                    continue
            raise problem from None
