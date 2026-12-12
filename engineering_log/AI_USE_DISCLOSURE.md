# AI-use disclosure

Codex assisted with the final responsive workflows, sandbox orders and attendance redesign. Groq receives fixed topic concepts and the selected language and tone. Audience assignments, personal information and exact instructions stay in the app. The current live check was transport-blocked, and the isolated manual fallback passed.

The project uses OpenAI Codex for developer-supervised implementation, documentation, static inspection and automated verification. The developer approves scope changes and reviews evidence. Earlier project phases implemented Gemini, and the provider's successful direct call and unsuccessful application verification are documented in the preserved Engineering Logs. The human subsequently approved Groq Cloud for the in-app assistants. See [ADR-004](../docs/adr/ADR-004-ai-provider-selection.md).

The in-app provider receives fixed general operational concepts derived locally. Complaints require student approval, solution suggestions require warden review, and notices require separate approval before publication. Manual workflows remain available. Agent automated results, developer-reported results and unverified provider behavior are distinguished in the Test Design and Review Records.


## Final QA corrections

Codex implemented the scoped fixes and test extensions, ran local verification and reviewed rendered PDF and browser images. It did not make provider calls or transmit receipt data to an external service during the retest. Hosted release approval and verification remain with the operator.


## Portal redesign session

Codex inspected the deployed source baseline, implemented the approved changes and used local automated tests and rendered browser screenshots. Notice behavior was exercised through synthetic mocked responses. The session did not send production user data to a provider.
