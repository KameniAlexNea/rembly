# Rembly

Rembly is an open-source, self-hostable expense reimbursement app. The intended workflow is simple: a company configures its process, an employee uploads and checks a receipt, a model suggests values, and a human makes every consequential decision.

> **Milestones 1 and 2 are complete.** The repository/runtime and tenant-safe identity layer are working. The remaining expense, extraction, workflow, and administration features are implemented in later gated milestones.

## Stack

- Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui, English/French PWA
- FastAPI and Pydantic v2
- MongoDB with Beanie on PyMongo's asynchronous driver (never Motor)
- GridFS-oriented file abstraction, implemented in a later milestone
- Separate Python worker and MongoDB lease-based job queue, implemented incrementally
- Docker Compose with a single-node MongoDB replica set for transactions

## Start the app

Requirements: Docker Engine with the Docker Compose v2 plugin, plus a MongoDB replica set.

Set `MONGODB_URI` in `.env` to your MongoDB connection string, then:

```bash
cp .env.example .env
docker compose up --build
```

To use the bundled local MongoDB replica set instead, enable the `local-mongo` profile:

```bash
docker compose --profile local-mongo up --build
```

Then open:

- Web app: <http://localhost:3000>
- API documentation: <http://localhost:8000/docs>
- API liveness: <http://localhost:8000/livez>
- API readiness and MongoDB status: <http://localhost:8000/readyz>

Register your company workspace and its first administrator at <http://localhost:3000/en/register-organization> (company administrators set a password). Everyone signs in at <http://localhost:3000/en/sign-in> with their company email and password. The company is resolved from the email domain; a new employee chooses a password on first sign-in, is attached as pending, and must be approved by a company admin from the dashboard before they can enter. Company domains must be custom domains; public email providers such as Gmail or Yahoo are rejected. Administrators define company teams from the dashboard, and each user selects their own team after signing in. Administrators are review-only accounts; employees submit expenses and reports, and an admin can promote any member to reviewer.

### Expense reimbursement workflow

- Employees record expenses in **Dépenses / Expenses** (title, date, category, amount, currency, description), group them in **Notes / Reports**, and submit a report for approval.
- Employees can also add an expense **from a receipt**: upload a PDF, PNG, or JPG (max 10 MB), the API extracts the fields and picks the category from the administrator's category configuration, then the employee reviews the prefilled overlay next to the receipt preview and saves it as a draft to submit later.
- Administrators create and edit categories in **Paramètres / Settings** (name, description and rules sent to the LLM for automatic categorization, receipt requirement, optional maximum amount, enable/disable), define the **expense policy** (default currency, company country, whether foreign-currency expenses and expenses abroad are allowed — enforced by the API and sent to the extraction model), and manage members. They do not submit expenses themselves: they review, approve, reject, and reimburse submitted reports from **Remboursements / Reimbursements**.
- Admins can grant the **reviewer** (`Validateur`) role to any member in **Paramètres → Membres**. Reviewers see the same review queue and can approve or reject submitted reports, while only admins can reimburse and manage categories, members, and settings.
- **Mileage allowances:** admins define the mileage rate table (`Barème kilométrique` / Rates and Vehicles) in settings; employees add a mileage expense from **Ajouter → Indemnités kilométriques** (vehicle type × distance, amount computed server-side).
- **Budgets:** employees request an upfront budget from **Budgets**, reviewers approve or reject it, and approved budgets can be attached to expenses; the API blocks spending beyond the remaining budget.
- **Expense reports:** employees group draft expenses into named reports with a description, submit them, and follow the audit trail (created, submitted, approved/rejected, reimbursed) with the decision note. Submitting assigns a validator — a reviewer from the owner's team when possible, otherwise any reviewer — and only that validator (or an admin) can decide on the report.
- **Lists and exports:** report lists support search, status filters and CSV export (`/reports/export` for employees, `/admin/reports/export?status=` for reviewers).
- **Spending policies:** besides the company policy, admins can set per-member overrides (spending limit over a rolling period, allowed categories, foreign-currency and abroad allow/block/inherit) and per-category limits over a rolling period; all are enforced by the API, and the **Rôles et permissions** matrix in settings documents who can do what.
- New companies receive default categories in their workspace locale.

Receipt extraction goes through [LiteLLM](https://docs.litellm.ai), so one configuration works with any provider. Each company configures its own model in **Paramètres → Extraction automatique des reçus** (`model`, API key stored write-only and shown as `••••1234`, optional API base URL) with a **Test connection** button; when a field is left empty the deployment-wide `LLM_MODEL`, `LLM_API_KEY` and `LLM_API_BASE` variables from `.env` are used instead (see `.env.example`). Images are sent as vision input. PDFs are sent as a document part when LiteLLM reports that the model accepts PDFs (e.g. `openai/gpt-4o-mini`); otherwise the pages are rendered to PNG (up to 3 pages, `pypdfium2`) and sent as images, so models such as `deepseek/deepseek-flash` still read the receipt. Without a configured model the API falls back to local heuristics (filename and category configuration) and flags the result as non-LLM so the employee reviews every field. Receipts are stored in GridFS, served only to their owner or a company admin in the same organization, and previewed in the expense overlay (images inline, PDFs rendered in-app).

Alternatively, bootstrap the first company and administrator with the CLI. It prompts for the administrator password so it does not enter shell history:

```bash
docker compose exec api python -m rembly.cli seed \
  --siren 100000009 \
  --domain example.com \
  --organization-name "Demo Company" \
  --admin-email admin@example.com
```

`docker compose ps` should report API, worker, and web as healthy (plus MongoDB when using the `local-mongo` profile, initialized as `rs0` for transaction support). Stop the stack with `docker compose down`; add `-v` only when you intentionally want to erase local data.

## Development

API dependencies use `uv` and a committed `uv.lock`; web dependencies use npm and a committed `package-lock.json`.

```bash
make lint
make test
make build
```

Or run the individual checks:

```bash
cd apps/api
uv sync --locked --dev
uv run --locked ruff check src tests
uv run --locked pyrefly check
uv run --locked pytest

cd ../web
npm ci
npm run lint
npx tsc --noEmit
npm run build
```

The API tests require a real MongoDB replica set: start the bundled one with `docker compose --profile local-mongo up -d mongo mongo-init`, or point `TEST_MONGODB_URI` at another replica set. CI validates the Compose configuration, starts an isolated replica set, and runs the full authentication/tenant-isolation suite alongside the web lint, typecheck, and build.

## Repository layout

```text
apps/
  api/       FastAPI app, worker, MongoDB configuration, and pytest suite
  web/       Next.js PWA, translated UI, and TypeScript application
docs/        Architecture, configuration, privacy, and decision records
deploy/      Reserved for operational assets beyond the Compose topology
```

Detailed references:

- [Architecture](docs/architecture.md)
- [Configuration](docs/configuration.md)
- [Data privacy and retention](docs/data-privacy.md)
- [Architecture decisions](docs/decisions.md)

## Security and privacy

Do not commit `.env` or provider credentials. Uploaded receipt content must never be logged, returned by public URL, or exposed to a different company. Production authentication, permission enforcement, retention deletion, and privacy export jobs are added in later milestones.

Rembly is designed for server-side tenant isolation: every business query is scoped by the `orgId` from the authenticated session, never from client input.

## License

Rembly is licensed under the GNU Affero General Public License v3.0. See [LICENSE](LICENSE).

The separately bundled MongoDB server is a third-party database distributed under the Server Side Public License (SSPL), not the AGPL. Review the MongoDB licensing terms when choosing a self-hosted production deployment.
