# ADR-004 — AI provider selection

**Status:** Accepted by the human authorization in this session. Live Groq verification is pending private account configuration.

## Context

HostelSphere uses one server-side generator for complaint drafts, warden solution suggestions and notice drafts. The Gemini implementation used the Google Gen AI SDK, constrained structured output and local validation. The developer demonstrated a successful direct SDK greeting. The application-style diagnostics still reported HTTP 400 INVALID_ARGUMENT. Earlier reports also showed model metadata succeeding while generation failed. The prior adapter forced v1beta when the SDK defaulted to v1. Aligning the request version corrected that known mismatch, while the precise incompatible setting behind the remaining live error is unresolved. Historical reports remain in the Engineering Logs and testing evidence. The human ended Gemini debugging and approved Groq Cloud.

## Decision

Use the existing HTTPX dependency to call Groq Cloud's HTTPS Chat Completions API. Select the configured GROQ_MODEL with openai/gpt-oss-20b as the default. Use GROQ_API_KEY from server-side configuration. The [Groq models](https://console.groq.com/docs/models), [structured outputs](https://console.groq.com/docs/structured-outputs) and [plan limits](https://console.groq.com/docs/rate-limits) documentation show this model and strict JSON Schema support. Account-level access and remaining quota still require live verification. Keep checkout and billing outside the application.

Retain local privacy projection, role and hostel restrictions, anti-override checks, CSRF, bounded input, strict output validation, throttling and human review. Use closed schemas and reject unavailable, malformed, refused or truncated responses. Send only fixed generic concepts and the requested language/tone. Keep the provider separate from tools, database operations and publishing. Existing manual workflows remain available if AI is disabled, throttled or unavailable.

## Alternatives considered

- Continue with Gemini. This retains the old SDK and is supported by a successful direct greeting, but the application generation failure remained unresolved when the human stopped further debugging.
- Use the official Groq SDK. It offers typed requests, but the existing HTTPX dependency already supports the limited endpoints, timeout, response limit and controlled retries required here.
- Use a local model or an alternate provider. This would add operating and validation work for the prototype. Any alternate model requires explicit review of strict schema and language support.

## Consequences

The app no longer selects Gemini or uses Google credentials. Groq is optional and uses a server-owned key. The request never falls back to a paid or alternate model. Strict schema validation reduces format errors, while semantic accuracy and Hindi/Marathi distinction still require human review. Quotas are account-specific, and app throttling is per process. The six tables, 39 JSON endpoints, existing features and human approval lifecycle remain.

## Review trigger

Revisit if model availability, strict schema support, language quality, privacy or retention policy, free quota, or deployment requirements change.
