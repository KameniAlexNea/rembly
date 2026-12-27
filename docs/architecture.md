# Architecture

## Runtime

```text
Browser -> Next.js web (3000)
             |
             v
         FastAPI (8000) -> MongoDB single-node replica set (27017)
                                  ^
                                  |
                        separate Python worker
```

The web and API are separate deployable processes. The worker shares the API package and persistence layer but has a separate lifecycle. Docker Compose uses service health and completion conditions to initialize MongoDB as replica set `rs0`, then starts the API and worker, and finally starts the web service.

## Persistence invariants

All business collections are tenant scoped:

```text
organizations
users
teams
categories
field_definitions
expenses
expense_reports
receipts
files
extractions
llm_providers
jobs
audit_events
auth_sessions
login_attempts
```

Every business document carries `orgId` and `schemaVersion`. Compound indexes begin with `orgId`, and `orgId` comes from an authenticated session rather than request data. Money is represented internally by `Decimal128` and externally by strings; application code never converts business amounts to binary floats.

The operational authentication collections store only an opaque-session token digest and bounded login-attempt counters. Session and attempt expiry are enforced with MongoDB TTL indexes.

The collections have distinct responsibilities:

- `organizations` owns tenant settings, locale, retention, provider selection, and the expense policy (default currency, company country, foreign-currency and international-expense allowances).
- `users` stores normalized email, password hash, active state, roles, and team relationships.
- `teams` defines employee membership and manager relationships.
- `categories` contains the name, the administrator-written automatic categorization description, maximum amount, receipt requirement, and active flag.
- `receipts` references a GridFS file with owner, detected media type, size, SHA-256 digest, and the last extraction result.
- `field_definitions` drives generated forms with localized labels, type, options, visibility, required flag, order, and active state.
- `expenses` contains status, owner/team, category, currency/rate/converted amount/taxes, expense country, configurable `custom`, file references, warnings, and revision metadata.
- `files` contains a GridFS reference, owner, detected media type, size, pages, SHA-256 digest, and retention state.
- `extractions` keeps raw validated model output and metrics separate from human-confirmed expense values.
- `llm_providers` references only instance-allow-listed provider definitions.
- `jobs` is the durable claim/lease/retry queue.
- `audit_events` is append-only and records actor, action, target, UTC time, and old/new status.

Critical transitions are compare-and-set MongoDB updates that include both the expected status and authorization predicates. Transition and audit creation occur in a transaction.

## Background work

Upload requests persist a file and enqueue a job, then return immediately. The worker atomically claims an eligible job and writes a lease owner/expiry. A failed leased job is retried with bounded attempts and remains manually reviewable after exhaustion. The model has no application tools and can only return validated structured data.

## PWA and privacy

The service worker caches only the public shell and navigation responses needed for an offline landing page. It does not cache API requests, receipts, or financial responses. Sensitive receipts are returned from permission-checked API endpoints rather than public object URLs.

## Milestone boundaries

1. **Complete:** repository/runtime/health/CI foundation.
2. **Complete:** authentication, organizations, roles, teams, and tenant authorization.
3. **In progress:** categories, manual expenses, expense reports (draft → submitted → approved/rejected → reimbursed), and GridFS receipt upload with protected preview are implemented; configurable field definitions and the worker-driven extraction queue remain (receipt extraction currently runs inline in the API).
4. Jobs, LLM adapters, extraction, validation, and warnings.
5. **In progress:** approval, rejection, and reimbursement transitions are implemented; audit trail, payment, and exports remain.
6. Admin screens, search, localization polish, privacy tooling, and Playwright journey.
