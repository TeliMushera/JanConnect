# JanConnect

**AI-Powered Multilingual Public Awareness and Mass Communication Platform**

JanConnect is a full-stack platform for planning, producing, approving, and tracking public-awareness campaigns. It combines role-based campaign management, audience segmentation, AI-assisted multilingual content, configurable communication channels, delivery tracking, engagement analytics, scheduling, and public announcements.

> **Project status:** Milestones 1 and 2 are complete, and Milestone 3 delivery foundations are implemented. Live-provider deployment, public webhook validation, distributed scheduling, and operational monitoring still require environment-specific configuration and testing.

---

## Features

### Audience and campaign management
- JWT authentication with Admin, Campaign Manager, and Communication Team roles
- Audience CRUD, search, filtering, statistics, and CSV/Excel bulk import
- JSON-based saved segments with AND/OR rules and membership previews
- Campaign and reusable template management
- Campaign cloning, statuses, priorities, review, and approval workflows
- Role-aware React dashboard and protected routes

### AI content workflow
- Campaign-aware content generation with Gemini or Groq
- Translation support for Hindi, Kannada, Tamil, Telugu, Marathi, Bengali, Gujarati, Malayalam, Punjabi, and Urdu
- Placeholder protection and reusable translation caching
- Segment-specific personalization and recipient previews
- Tone, sentiment, clarity, and readability analysis
- Compliance rules, AI quality reviews, approval/rejection history, and change tracking
- End-to-end campaign content pipeline

### Distribution and engagement
- Email, SMS, WhatsApp, Web Broadcast, and Firebase Push channel adapters
- Mock mode for safe local testing
- Campaign launches and provider-specific delivery attempts
- Email open tracking, tracked links, feedback, and engagement events
- Scheduled and recurring campaigns with an in-process scheduler
- Automatic retry and optional automated follow-up rules
- SendGrid, Twilio, SMTP, and Fast2SMS integration foundations
- Signed-provider webhook handling and consent-based STOP keyword support
- Funnel, channel, language, segment, campaign, and trend analytics
- CSV and PDF analytics exports

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite, React Router, Axios, Lucide React |
| Backend | Python 3.12, FastAPI, SQLAlchemy, Alembic |
| Database | PostgreSQL 16 |
| Authentication | JWT and bcrypt |
| AI providers | Google Gemini and Groq |
| Notifications | Firebase Cloud Messaging |
| Data import/export | pandas, openpyxl, ReportLab |
| Deployment | Docker and Docker Compose |

---

## Project Structure

```text
MassCommPlatform/
├── backend/
│   ├── app/
│   │   ├── core/           # Configuration and JWT/password security
│   │   ├── models/         # SQLAlchemy models
│   │   ├── routers/        # API endpoints
│   │   ├── schemas/        # Request and response models
│   │   └── services/       # AI, channels, scheduling, analytics, and delivery
│   ├── alembic/            # Database migrations
│   ├── scripts/            # Admin bootstrap and demo-data seeder
│   └── tests/              # Backend unittest suite
├── frontend/
│   └── src/
│       ├── components/
│       ├── pages/
│       ├── services/
│       └── App.jsx
├── docker-compose.yml
└── README.md
```

---

## Prerequisites

- Python 3.12+
- Node.js 20+ (Node.js 22 is used by the frontend Docker image)
- PostgreSQL 16 or Docker with Docker Compose
- A Gemini or Groq API key for live AI features
- Provider accounts only when testing live Email, SMS, WhatsApp, or Push delivery

---

## Quick Start

### 1. Clone and enter the project

```bash
git clone <your-github-repository-url>
cd MassCommPlatform
```

### 2. Configure the backend

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:

**Windows PowerShell**

```powershell
.venv\Scripts\Activate.ps1
```

**macOS/Linux**

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/mass_communication_db
SECRET_KEY=<long-random-secret>
CHANNEL_ENCRYPTION_KEY=<long-random-encryption-secret>
CORS_ORIGINS=http://localhost:5173
PUBLIC_BASE_URL=http://127.0.0.1:8000
PUBLIC_FRONTEND_URL=http://localhost:5173

# Choose one AI provider.
AI_PROVIDER=gemini
GEMINI_API_KEY=<gemini-api-key>
# GROQ_API_KEY=<groq-api-key>
```

Create a PostgreSQL database named `mass_communication_db`, then apply migrations and start FastAPI:

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

Useful backend URLs:

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health
- Database health: http://127.0.0.1:8000/health/db

### 3. Configure and start the frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

For local development, create `frontend/.env` by copying `frontend/.env.example`. The Vite `VITE_*` values are embedded into the frontend at startup/build time:

```env
VITE_API_URL=http://127.0.0.1:8000
VITE_FIREBASE_API_KEY=
VITE_FIREBASE_AUTH_DOMAIN=
VITE_FIREBASE_PROJECT_ID=
VITE_FIREBASE_MESSAGING_SENDER_ID=
VITE_FIREBASE_APP_ID=
VITE_FIREBASE_VAPID_KEY=
```

Restart Vite after changing frontend environment variables. If you use Docker Compose, put the Firebase `VITE_*` values in the root `.env` before running `docker compose up --build`; changing those values requires rebuilding the frontend image.

---

## Docker Compose

Set strong secrets in the terminal or an untracked repository-root `.env` file:

```env
SECRET_KEY=<strong-random-secret>
CHANNEL_ENCRYPTION_KEY=<strong-random-encryption-secret>
POSTGRES_PASSWORD=<database-password>

# Optional Firebase browser configuration
VITE_FIREBASE_API_KEY=
VITE_FIREBASE_AUTH_DOMAIN=
VITE_FIREBASE_PROJECT_ID=
VITE_FIREBASE_MESSAGING_SENDER_ID=
VITE_FIREBASE_APP_ID=
VITE_FIREBASE_VAPID_KEY=
```

Start the stack:

```bash
docker compose up --build
```

- Frontend: http://localhost:8080
- Backend: http://localhost:8000
- Swagger: http://localhost:8000/docs
- PostgreSQL: port 5432 inside the Compose network

Docker migrations run automatically before the backend starts. PostgreSQL data is stored in the `janconnect-db` volume.

Stop the stack without deleting data:

```bash
docker compose down
```

---

## Environment Variables

### Backend

| Variable | Required | Description |
|---|---:|---|
| `DATABASE_URL` | Yes | SQLAlchemy PostgreSQL connection URL |
| `SECRET_KEY` | Yes | Signs and validates application JWTs |
| `CHANNEL_ENCRYPTION_KEY` | Yes for live channels | Encrypts provider credentials in the database |
| `CORS_ORIGINS` | Yes | Comma-separated allowed frontend origins |
| `PUBLIC_BASE_URL` | Recommended | Public API URL used in links and provider callbacks |
| `PUBLIC_FRONTEND_URL` | Recommended | Public frontend URL used in links |
| `GEMINI_API_KEY` | For Gemini | Google Gemini API key |
| `GROQ_API_KEY` | For Groq | Groq API key |
| `AI_PROVIDER` | No | `gemini` (default) or `groq` |
| `GEMINI_MODEL` | No | Defaults to `gemini-3.1-flash-lite` |
| `GROQ_MODEL` | No | Defaults to `llama-3.3-70b-versatile` |
| `AI_REQUEST_TIMEOUT_SECONDS` | No | AI request timeout, 1–120 seconds |
| `AI_MAX_RETRIES` | No | Maximum provider retries, 0–5 |
| `AI_RATE_LIMIT_PER_MINUTE` | No | AI rate limit per worker |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | JWT lifetime; default 720 minutes |
| `MESSAGE_RETRY_GAP_SECONDS` | No | Minimum retry gap; default 60 seconds |

Keep `CHANNEL_ENCRYPTION_KEY` stable. Changing it makes previously stored channel credentials unreadable. Never commit `.env` files or provider secrets.

---

## First Run and Demo Data

Public registration does not permit creating an Admin account.

1. Register a normal account through the frontend.
2. Promote it from the backend:

**Local**

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.bootstrap_admin --email "you@example.com"
```

**Docker**

```bash
docker compose exec backend python -m scripts.bootstrap_admin --email "you@example.com"
```

3. Log out and log back in to refresh the role.
4. Seed repeatable demonstration data:

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.seed_demo_data --email "you@example.com"
```

The demo data includes reserved `.test` recipients, a segment, a template, and a draft campaign. The seeder is repeatable and does not overwrite existing records.

---

## Safe Mock-Mode Demo

1. Register and log in.
2. Add an audience member with consent enabled.
3. Create a segment containing that member.
4. Create a template and campaign.
5. Build campaign content in Content Studio.
6. Submit the content for review and approve it as a Campaign Manager or Admin.
7. Open Channel Settings and set Email or SMS to **Mock**.
8. Use the channel test button, then launch the approved campaign.
9. Inspect delivery tracking and analytics.
10. Open the public announcements page and publish a mock Web Broadcast if that channel is enabled.

Mock mode does not send real Email, SMS, WhatsApp, or Push notifications.

---

## Live Channel Setup

Channel secrets are entered in **Channel Settings** and encrypted in the database.

### Email
- **SMTP:** configure host, port, credentials, TLS/STARTTLS, sender address, and sender name.
- **SendGrid:** configure the API key and signed Event Webhook public key.
- Webhook: `POST /webhooks/Email`

SMTP has no standard delivery-status callback. SendGrid delivery events should be delivered to the public webhook URL.

For Gmail SMTP, use `smtp.gmail.com`, port `587`, your full Gmail address as the username, and a Google App Password (not your normal Google password). Google requires 2-Step Verification for App Passwords. Use the same Gmail address as the sender and test delivery to an inbox you control.

### SMS
- **Twilio:** configure account SID, auth token, sender number, and callback URL.
- **Fast2SMS:** configure the API key, sender ID, route, and webhook token.
- Webhooks: `POST /webhooks/SMS`

Twilio validates callbacks using `X-Twilio-Signature`. Fast2SMS callbacks require the configured `X-Webhook-Token`.

Use the provider's own console to obtain credentials and verify the sender/number is enabled for your destination. Trial accounts may restrict recipients. Save in Live mode, then use the Channel Settings test-message button with your own phone before launching a campaign.

### WhatsApp
- Configure Twilio WhatsApp credentials and approved content templates.
- Status and inbound callbacks: `POST /webhooks/WhatsApp`
- Twilio callback signatures must be verifiable from a publicly reachable API host.

The WhatsApp integration uses Twilio's approved template SID and optional JSON template variables; it does not send arbitrary free-form message text as an unapproved template. Configure an approved WhatsApp sender/template in Twilio first. Use `{{message}}` in a JSON variable value if the generated message should be inserted into a template variable, for example `{"1":"{{message}}"}`.

### Push
1. In the [Firebase Console](https://console.firebase.google.com/), create/select a project and register a **Web app**.
2. In **Project settings → General → Your apps**, copy `apiKey`, `authDomain`, `projectId`, `messagingSenderId`, and `appId` into the matching `VITE_FIREBASE_*` entries in `frontend/.env` (local) or the root `.env` (Compose).
3. In **Project settings → Cloud Messaging**, enable Firebase Cloud Messaging and create a Web Push certificate key pair. Put the key pair's public key in `VITE_FIREBASE_VAPID_KEY`.
4. Restart Vite or rebuild the Docker frontend so its build contains those values.
5. In **Channel Settings**, turn Push on, select Live, and provide the same Firebase project ID plus the project's service-account JSON. Save the settings.
6. On the public Announcements page, click **Enable notifications** and allow notifications in the browser. Push enrollment also requires HTTPS (or localhost). To associate a device with a campaign recipient, enable notifications from the feedback link for that recipient.

Firebase web app configuration and the VAPID public key are browser-visible configuration, not server secrets. Never put the Firebase service-account JSON in `frontend/.env`; it belongs only in the protected backend Channel Settings.

### Public announcements

The public `/announcements` page shows saved announcements and listens for new live updates. Admins and Campaign Managers can publish from that page by selecting a campaign and its **approved content**. Enable **Web Broadcast** in Channel Settings first. Publishing persists the announcement and broadcasts it to currently connected viewers; enabled Push settings also attempt push delivery to enrolled devices. A browser that was offline can see persisted announcements when it reloads the feed.

For recipients outside your local machine, configure `PUBLIC_FRONTEND_URL` and `PUBLIC_BASE_URL` to publicly reachable HTTPS URLs. A `localhost` feedback link only opens on the machine running the app.

---

## API Overview

Interactive API documentation is available at `/docs`.

| Area | Main routes |
|---|---|
| Health | `GET /health`, `GET /health/db` |
| Authentication | `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `POST /auth/logout` |
| Administration | `/api/admin/users` |
| Audience | `/api/audience` |
| Segments | `/api/segments` |
| Campaigns | `/api/campaigns` |
| Templates | `/api/templates` |
| AI content | `/ai/generate`, `/ai/translate`, `/ai/personalize`, `/ai/analyze-tone`, `/ai/review` |
| Content approval | `/ai/compliance-rules`, `/ai/content/{id}/submit`, `/approve`, `/reject`, `/history` |
| Channels | `/channels`, `/channels/{channel}/test` |
| Sending | `/campaigns/{id}/send`, `/campaigns/{id}/schedule`, `/messages/{id}/retry` |
| Delivery | `/campaigns/{id}/delivery`, `/campaigns/{id}/messages`, `/messages/failed` |
| Tracking | `/t/{code}`, `/track/{tracking_id}/open.png`, `/public/feedback` |
| Analytics | `/analytics/dashboard`, `/analytics/export`, `/analytics/export.pdf`, `/analytics/insights` |
| Announcements | `/announcements`, `/public/announcements`, `/public/announcements/ws` |
| Automation | `/automation-rules` |

The route names above are grouped for readability; use `/docs` for exact methods and request schemas.

---

## Tests

Run the backend unittest suite from `backend`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Run frontend checks:

```bash
cd frontend
npm run lint
npm run build
```

The available tests cover core campaign, AI, channel, security, scheduling, engagement, and delivery workflows. They do not replace provider test accounts or manual role-by-role browser testing.

---

## Known Limitations

- The scheduler runs inside each API process. Use a single worker until distributed locking or a queue-backed scheduler is added.
- AI analysis and analytics insights use local deterministic heuristics rather than a model-backed classifier.
- Web Broadcast publishes through the announcement workflow rather than the per-recipient campaign pipeline.
- Email delivery relies on provider support for status callbacks; SMTP itself has no standard delivery webhook.
- SMS and WhatsApp inbound processing requires public callback URLs and environment-specific provider configuration.
- Live provider accounts, credentials, webhook certificates, and push service accounts are not included.
- Interface-wide translation, complete role-by-role browser coverage, production monitoring, and deployment hardening remain outstanding.

---

## Security Notes

- Keep `SECRET_KEY` and `CHANNEL_ENCRYPTION_KEY` out of source control.
- Back up `CHANNEL_ENCRYPTION_KEY` separately; it must remain stable.
- Never commit API keys, Firebase service-account JSON, or database passwords.
- Use mock channel mode unless a live send is explicitly approved.
- Store provider and database secrets using environment variables or a production secrets manager.
- Public webhook endpoints must be validated and served through HTTPS in production.

---

## Contributing

1. Create a feature branch.
2. Keep frontend and backend changes in scope.
3. Run migrations for schema changes.
4. Run targeted tests and frontend lint/build checks.
5. Open a pull request with setup and test details.
