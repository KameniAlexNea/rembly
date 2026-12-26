# Configuration

Copy `.env.example` to `.env` before starting Compose. The checked-in example contains development placeholders only.

| Variable | Default | Purpose |
| --- | --- | --- |
| `REMBLY_ENV` | `development` | Runtime environment returned by readiness; use `production` outside local development. |
| `MONGODB_URI` | `mongodb://mongo:27017/rembly?replicaSet=rs0` | MongoDB connection string. Use an external server by setting this explicitly; the default targets the bundled MongoDB started with `--profile local-mongo`. Keep `replicaSet=rs0` for transactions. |
| `MONGO_PORT` | `27017` | Loopback-only host port for the optional bundled MongoDB (`--profile local-mongo`). Add authentication, TLS, and a reviewed production network policy before remote use. |
| `API_PORT` | `8000` | Host port for FastAPI. |
| `WEB_PORT` | `3000` | Host port for Next.js. |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Browser-visible API origin embedded into the web build. Rebuild the web image after changing it. |
| `WEB_ORIGIN` | `http://localhost:3000` | Browser origin allowed to send credentialed CORS requests. |
| `SESSION_SECRET` | development placeholder | Replace with at least 32 cryptographically random bytes before exposing authentication. |
| `SESSION_TTL_HOURS` | `12` | Absolute opaque-session lifetime, between 1 and 168 hours. |
| `JOB_POLL_SECONDS` | `2` | Worker idle polling interval. |

## Production notes

- Put the web and API behind HTTPS. In production, use `Secure`, `HttpOnly`, and `SameSite` session cookies and provide a trusted same-site origin.
- Restrict MongoDB networking and add authentication for any deployment beyond local Compose.
- Do not expose provider keys in browser settings or logs. Later provider configuration will read keys from environment variables referenced by an allow-listed instance manifest.
- Back up MongoDB volumes and test restore procedures.
- Review MongoDB's SSPL when deploying the database.
- Set a finite receipt-retention policy that satisfies the organization's legal and accounting obligations.

Provider base URLs are not company-admin input. Instance operators maintain the allow-list, and companies select a provider by identifier. Fallback to a second provider is disabled unless explicitly configured.
