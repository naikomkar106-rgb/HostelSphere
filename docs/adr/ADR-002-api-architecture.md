# ADR-002 — Layered REST API and Jinja2 integration

**Status:** Accepted. The human explicitly approved this ADR in the final design request.

[ADR-004](ADR-004-ai-provider-selection.md) supersedes the Gemini provider choice. The architecture below still applies.

[ADR-005](ADR-005-administrator-account-management.md) extends the approved baseline to 44 versioned method and path pairs.

## Context

One API supports four roles, hostel operations, simulated payments, notice publishing and two Gemini workflows. The browser uses Jinja2 pages and same-origin interactions. The human supplied the AISD Project Studio Guide Section 1.2 recommendation of 8–12 API routes.

## Decision

Routers validate HTTP shape and delegate to services. Services own authorization, business rules, transactions and the common Gemini service. Repositories own scoped persistence calls. Models define database structure. Routers issue no database queries. Jinja2 views share the same services as JSON clients and carry CSRF proof for authenticated writes.

Use versioned REST resources and explicit subresources for state changes that need distinct authorization. Use scoped pagination, consistent JSON success and error envelopes, stable machine-readable errors and centralized validation. Map malformed input, authentication failures, forbidden actions, missing resources and state conflicts consistently. Keep sensitive data out of error payloads. The original catalogue had 38 method-and-path pairs. The authorized Phase 2 logout brings the JSON catalogue to 39. It uses one scoped dashboard and reused list and detail routes. Separate attendance checks, payment intent and confirmation, and distinct student and warden complaint operations preserve approved behavior and reviewable permissions.

## Alternatives considered

- A separate route set for each role would increase duplication and could cause policy drift.
- A generic action endpoint would lower the count while hiding per-action data, permissions and state transitions.
- A standalone browser client would add a separate frontend architecture. Jinja2 supports the approved stack and shares validation and services.

## Consequences

The catalogue is 27 routes above the upper recommendation. It remains a documented scope deviation for final review. Shared behavior reduces duplication, while cross-layer tests will eventually be needed to confirm consistent validation and errors. Gemini availability does not block manual operations.

## Review trigger

Revisit if route groups become redundant, browser integration changes, or core workflows cannot be expressed cleanly in the current resource contracts.
