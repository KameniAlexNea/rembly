# Architecture decisions

## 1. One monorepo, independent services

The API, worker, and web ship from one repository but run as separate processes. This preserves independent failure domains and makes the non-waiting upload/job boundary explicit.

## 2. CLI-first company bootstrap

Approved on 2026-12-24. The first company and users are created by a one-time interactive CLI/seed path, not an unauthenticated public setup screen. This avoids opening a security-sensitive bootstrap endpoint.

## 3. PyMongo async through Beanie

Beanie's documented asynchronous PyMongo engine is used. Motor is excluded. PyMongo's async client also allows direct transactions, GridFS support, and future lower-level compare-and-set updates.

## 4. MongoDB replica set in all Compose environments

Even local and CI MongoDB runs as `rs0`, allowing the same transaction paths and exposing topology mistakes early.

## 5. Opaque cookie sessions for the first authentication implementation

The initial authentication provider will use a modern password hash and server-side sessions identified by an HTTP-only cookie. The dependency boundary is kept behind an authentication interface so OIDC can be added without changing expense authorization.

## 6. Allowlists for LLM providers

Instance operators declare providers in a file with environment-variable references. Company admins choose an allow-listed provider ID; they cannot enter arbitrary base URLs or secrets. Provider fallback is off by default.

Current implementation: the operator configures one provider through `LLM_MODEL`, `LLM_API_KEY`, and an optional `LLM_API_BASE` (see `.env.example`). Provider routing uses LiteLLM, so the same code path serves Groq, OpenAI, Anthropic, Ollama, and other supported providers through their model prefixes (`groq/...`, `anthropic/...`, `ollama/...`); unsupported parameters are dropped per provider. Company admins never supply URLs or secrets; they only describe each category so the model can choose among company-configured categories. Without a configured model the API falls back to local heuristics and flags the extraction result as non-LLM, so the employee always reviews the prefilled fields.

## 7. Decimal money at rest and at the boundary

MongoDB uses `Decimal128`; FastAPI emits decimal strings. Floats are prohibited for monetary values.

## 8. Public shell only in the service worker

The PWA caches no receipt or API response. It caches only public navigation/assets for a minimal offline shell.

## 9. Version and lock direct dependencies

Python uses exact direct versions in `pyproject.toml` plus `uv.lock`. Web direct dependencies are exact in `package.json` plus `package-lock.json`. Container base images and key tooling use pinned release tags.

## 10. Company email domain identifies the login tenant

Company administrators and employees sign in with their company email address and password; the server resolves the email domain to an organization and scopes all subsequent user/session queries with that organization ID. A new employee email at a company domain chooses its password on first sign-in, is attached as pending, and requires administrator approval before access so knowing an email alone is not enough. Each organization has a unique custom company email domain (e.g. `acme.com`, public providers rejected) and a unique Luhn-validated 9-digit SIREN. This avoids global email uniqueness and supports the same email in different companies. Verification codes (OTP) will be added later.

## 11. Opaque HMAC-signed session cookies

Session cookies contain an organization ID, a random token, and an HMAC signature. MongoDB stores only a SHA-256 digest of the random token. The signature prevents using an untrusted cookie-provided organization ID, while a constant-time CSRF double-submit cookie protects mutations.
