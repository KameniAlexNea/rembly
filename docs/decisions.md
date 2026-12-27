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

## 12. Reviewers are separate from administrators

Administrators focus on workspace administration and reimbursement and no longer submit expenses themselves: company registration and CLI seeding create admin accounts without the employee role, and the admin navigation hides the employee pages. Any administrator can grant the `reviewer` role to a member; reviewers see the review queue and can approve or reject submitted reports, while reimbursement, categories, members, teams, and settings remain admin-only.

## 13. Server-enforced expense policy with LLM guidance

Administrators configure a company expense policy (default currency, company country, whether foreign-currency expenses and expenses outside the company country are allowed). The API enforces it when creating or updating expenses and passes it to the receipt extraction prompt so the model prefers the default currency and knows the company country. Receipt extraction returns an ISO country and currency; shared parsers (`rembly.parsing`) normalize dates, amounts, currency codes/symbols and country codes coming from the model or from filenames: dates go through `dateparser` (with fuzzy search for file names) and amounts/currency through `price-parser`, then are validated by the money layer.

## 14. Expensya-inspired spending controls

Mirroring the concepts from the Expensya admin tour (which is a corporate-card flow), Rembly maps the applicable parts to expenses without payment cards:

- Mileage rates (`mileage_rates`) per company locale are managed by admins; mileage expenses store the vehicle rate snapshot, the distance, and a server-computed amount.
- Budgets (`budgets`) are upfront requests approved or rejected by reviewers/admins; expenses may reference an approved budget and the API enforces the remaining amount.
- Spending policies are layered: company policy (default currency, country, foreign-currency and abroad allowances) → per-member overrides (limit over a rolling window, allowed categories, allow/block/inherit) → per-category limits (per-expense maximum and rolling-period cap). All checks run server-side on expense creation and updates.
- The role matrix (Admin / Reviewer / Employee) is shown in settings; reimburse, categories, policy, mileage rates, members and roles remain admin-only.
- Not applicable and intentionally skipped: payment cards, bank accounts, transactions, SMS confirmation and physical card ordering.

## 15. Report life cycle: description, history, validator, exports

Mirroring the Expensya report tour, an expense report carries a description and an append-only `events` history (`created`, `submitted`, `approved`, `rejected`, `reimbursed`) with timestamps, actor and decision note. Reports created before the history existed fall back to a synthesized timeline built from `createdAt`/`submittedAt`/`decidedAt`, so no migration is needed.

Submitting a report assigns a validator: a reviewer who shares a team with the owner is preferred, otherwise any active reviewer of the company; admins can always decide, other reviewers get a 403 when the report is assigned to someone else.

Both report lists support search, status filters and CSV export served by the API (`/reports/export`, `/admin/reports/export?status=`), so finance teams can pull the queue with the same filters they see on screen.

## 16. Company-level LLM configuration and document preview

Receipt extraction used to depend only on deployment-wide `LLM_*` variables, which forced every company on an instance to share one provider. Companies now store their own `llmModel`, `llmApiKey` and `llmApiBase`; the API key is write-only (returned as a `••••1234` hint) and admins can run a `POST /admin/settings/llm-test` connection check from the settings page. Resolution order is company configuration first, then the deployment variables, then heuristics.

Models such as `deepseek/deepseek-flash` accept images but not PDF files, and plain text extraction from PDFs is lossy. PDF receipts are therefore sent as a document part only when `litellm.supports_pdf_input` confirms the model supports PDFs; otherwise the pages are rendered to PNG images with `pypdfium2` (up to three pages, max 1400 px wide) and sent as vision input, exactly like uploaded images.

The overlay preview used to embed PDFs in an iframe, which is blank in browsers without a PDF plugin. PDFs are now rendered with `pdfjs-dist` into canvases inside the modal (first five pages), so the employee always sees the uploaded document next to the extracted fields.

## 17. Pyrefly instead of mypy

Mypy's cache and check time grew with the API (and its strict mode needed a dedicated cache store), so the API type check now uses [pyrefly](https://pyrefly.org) (`pyrefly check`, Rust, whole project in ~1s). Configuration lives in `[tool.pyrefly]` of `apps/api/pyproject.toml`: `src` and the project root are on the search path so tests can import their helpers, and the stylistic `unnecessary-type-conversion` diagnostic (e.g. `str(EmailStr)`) is disabled. Pyrefly surfaced three real issues that were fixed: an unreachable `except VerifyMismatchError` (it subclasses `VerificationError`), an `asynccontextmanager` annotated with `AsyncIterator` instead of `AsyncGenerator`, and `FindMany.update(...)` awaited without the typed `update_many(...)`. The dev dependency `mypy` was removed, `types-dateparser` is kept for the `dateparser` stubs, and CI, the Makefile and the README now run `pyrefly check`.
