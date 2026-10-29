# JanConnect: AI-Powered Multilingual Public Awareness and Mass Communication Platform

A full-stack platform for managing audiences, building targeted segments, and planning public-awareness campaigns with reusable message templates.

> **Status: Milestones 1 and 2 complete (Tasks 1 to 12).**
> Milestone 2 adds AI drafting, translation, personalization, tone and quality review, compliance, and content approval. Delivery and analytics remain future work.

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Milestone 1: Foundation and Campaign Management (Tasks 1–6)](#milestone-1-foundation-and-campaign-management-tasks-1-6)
3. [Milestone 2: AI Content Workflow (Tasks 7–12)](#milestone-2-ai-content-workflow-tasks-7-12)
4. [Tech Stack](#tech-stack)
5. [Project Structure](#project-structure)
6. [Database Design](#database-design)
7. [Getting Started](#getting-started)
8. [Environment Variables](#environment-variables)
9. [User Roles](#user-roles)
10. [API Overview](#api-overview)
11. [Demo Flow](#demo-flow)
12. [Troubleshooting](#troubleshooting)

---

## Project Overview

JanConnect is a full-stack platform for organizing public-awareness communication. Teams can manage users, audiences, and saved segments; plan campaigns and message templates; then draft, translate, personalize, review, and approve campaign content.

> **Implementation status:** Milestones 1 and 2 (Tasks 1–12) are implemented. The platform prepares and approves content; external message delivery, scheduling execution, and delivery analytics are future work.

## Milestone 1: Foundation and Campaign Management (Tasks 1–6)

### Task 1: Project Setup, Database Design, and Landing Page
- FastAPI backend organized into routers, models, schemas, services, and core configuration.
- SQLAlchemy persistence, environment-based settings, and Alembic database migrations.
- React application with routed public and authenticated experiences, shared navigation, and responsive landing page.
- `GET /health` endpoint and configured frontend/backend CORS.

### Task 2: User Registration
- `POST /auth/register` validates registration details and prevents duplicate accounts.
- Passwords are hashed before storage; they are never saved as plain text.
- Registration form provides validation and clear success/error feedback.
- Users can request supported non-admin roles; administrative access is managed by an Admin.

### Task 3: Login, JWT Authentication, and Role-Based Access
- `POST /auth/login` issues a JWT and `GET /auth/me` returns the authenticated user profile.
- Reusable authentication and role-checking dependencies protect backend routes.
- Admin APIs support listing users, changing roles, and activating or deactivating accounts.
- Frontend attaches the token to API requests, protects dashboard routes, and handles expired authentication.
- Admin-only User Management and role-aware dashboard navigation.

### Task 4: Audience Database Management
- Audience-member CRUD, pagination, search, and filtering.
- CSV/Excel bulk import with row-level validation and an import summary.
- Duplicate contact prevention and audience statistics by language, city, and channel.
- Audience UI provides member management, filtering, sorting, import, and summary metrics.

### Task 5: Audience Segmentation
- Saved segments use JSON filter rules, including demographic, location, language, occupation, department, and engagement criteria.
- AND/OR rule composition and a preview endpoint for estimated membership before saving.
- Paginated segment-member endpoint and UI for creating segments, previewing matches, and inspecting members.

### Task 6: Campaign Creation, Templates, and Content Library
- Campaign CRUD, status updates, and cloning APIs.
- Campaign types include Awareness, Emergency Alert, Educational, and Organizational Announcement.
- Campaign statuses include Draft, In Review, Approved, Scheduled, Running, Completed, and Failed.
- Emergency Alert campaigns automatically receive **High** priority; other campaign priorities can be selected.
- Campaign ownership is associated with the signed-in user, and target segments are validated.
- Template CRUD, category filtering, and search across template content and tags.
- Templates support placeholders such as `{name}` and `{area}`, with a sample-data preview endpoint.
- Four-step campaign wizard covers basic information, audience, channels and dates, and review; templates can be used during campaign creation.
- Campaign list and Template Library provide search, filters, status/category navigation, and create/edit workflows.

## Milestone 2: AI Content Workflow (Tasks 7–12)

### Task 7: AI Content Generation
- Authenticated `POST /ai/generate` accepts campaign type, topic, audience, tone, length/channel, and key points.
- Campaign-type prompts are maintained separately from the API route.
- Configurable LLM provider integration supports Gemini and Groq, with environment-stored credentials, request timeouts, retries, and rate limiting.
- Generated prompts and output are persisted with user and campaign context and are available in generation history.
- Channel-aware output supports concise SMS content, character counting, and clear reporting when SMS text is shortened.
- Content Studio supports editing, regeneration, copying, saving drafts, and saving generated content as a template.

### Task 8: Multilingual Translation
- `POST /ai/translate` translates one message; `POST /ai/translate/bulk` translates to multiple supported Indian languages.
- Supported languages: Hindi, Kannada, Tamil, Telugu, Marathi, Bengali, Gujarati, Malayalam, Punjabi, and Urdu.
- Placeholders, links, dates, and numbers are protected during translation; repeated translations can use cached results.
- Language detection is available through `POST /ai/detect-language`.
- Translations are associated with their source content and support editing, re-translation, review, approval, and status tracking.
- Content Studio presents source and translated messages, language selection, and translation status controls.

### Task 9: Audience-Specific Personalization
- `POST /ai/personalize` supports placeholder filling and audience-aware message personalization.
- Segment-wise variants can be generated, edited, and saved for campaign audiences.
- A preview endpoint renders a message for a sample recipient, including available profile details and language.
- Content Studio provides segment variant editing, placeholder helpers, and recipient preview.

### Task 10: Sentiment-Aware Tone Analysis
- `POST /ai/analyze-tone` returns tone, sentiment, readability, clarity, and campaign-tone alignment information.
- `POST /ai/improve-tone` provides suggestions and an improved version of the message.
- Rule-based checks supplement analysis for channel length and common readability/tone issues.
- Analysis results are persisted, and Content Studio supports reviewing suggestions and comparing original and improved copy.

### Task 11: AI Quality Review, Compliance, and Approval
- `POST /ai/review` returns a structured quality report with an overall score, issues, and suggested fixes.
- Admin-managed compliance rules support banned words, required phrases, and maximum lengths by channel.
- Review results and compliance rules are exposed through APIs and the Content Studio/Compliance Rules UI.
- Content can be submitted for review, then approved or rejected by authorized reviewers with comments.
- Approval is blocked when critical review issues remain or the content has changed since its review.
- Approval actions and comments are recorded in an audit history.

### Task 12: End-to-End Content Workflow
- `POST /campaigns/{id}/content/pipeline` runs the campaign content workflow: generation, translation, personalization, tone analysis, and review.
- Campaign content is stored by campaign, language, segment, channel, and status.
- Content Studio provides a guided Generate → Translate → Personalize → Tone → Review → Approve workflow and campaign-linked content summaries.
- AI health and usage endpoints are available at `/ai/health` and `/ai/usage`; interactive API documentation is available at `/docs`.
- Backend workflow tests include mocked AI-provider calls.

### Shared User Interface
- Role-aware dashboard with audience and campaign summaries, recent activity, and interactive visualizations.
- Responsive layouts for desktop and mobile, consistent form controls, status indicators, empty states, and loading/error feedback.
- Campaign, audience, segment, template, and content-management pages are integrated with the backend APIs.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, FastAPI, SQLAlchemy, Alembic, Pydantic |
| Database | PostgreSQL |
| Auth | JWT (python-jose), bcrypt (passlib) |
| Data import | pandas, openpyxl |
| Frontend | React 19, Vite, React Router, Axios, lucide-react |

---

## Project Structure

```
MassCommPlatform/
├── backend/
│   ├── app/
│   │   ├── core/          # config, security (JWT, hashing)
│   │   ├── models/        # SQLAlchemy models, including AI content workflow
│   │   ├── schemas/       # Pydantic schemas
│   │   ├── routers/       # auth, admin, audience, campaigns, AI, and more
│   │   ├── services/      # segment rules, AI client, prompts, and rate limiting
│   │   ├── database.py    # engine and session
│   │   └── main.py        # FastAPI app, CORS, /health
│   ├── alembic/           # database migrations
│   ├── alembic.ini
│   └── .env               # local secrets (not committed)
├── frontend/
│   ├── src/
│   │   ├── pages/         # Login, Register, Dashboard, Audience, Segments,
│   │   │                  # Campaigns, Templates, Content Studio, User Management
│   │   ├── services/api.js
│   │   ├── App.jsx        # routing and layouts
│   │   └── App.css        # global theme and styles
│   └── package.json
└── README.md
```

---

## Database Design

Main tables:

| Table | Purpose |
|-------|---------|
| `roles` | Admin, Campaign Manager, Communication Team |
| `users` | Registered users with hashed passwords and a role |
| `audience_members` | People who receive communication (language, city, channel, consent, and so on) |
| `segments` | Saved audience groups with JSON filter rules |
| `audience_segment` | Link between audience members and segments |
| `campaigns` | Campaign details, type, priority, status, channels, dates, target segments |
| `templates` | Reusable messages with placeholders, language, category and tags |
| `messages` | Prepared for later milestones |
| `delivery_logs` | Prepared for later milestones |
| `message_engagement` | Prepared for later milestones |
| `feedback` | Prepared for later milestones |
| `generated_contents` | AI prompt/output history, ownership, and review status |
| `content_translations` | Cached translations and human review status |
| `content_variants` | Campaign segment-wise variants |
| `tone_analyses` | Tone, sentiment, clarity, readability, and suggestions |
| `compliance_rules` | Admin-managed review rules |
| `content_reviews` | AI review scores/issues for a specific text revision |
| `approval_audits` | Submission, approval, and rejection actions/comments |
| `campaign_contents` | Campaign content by language, segment, channel, and status |

Schema changes are tracked with Alembic migrations in `backend/alembic/versions/`.

---

## Getting Started

### Prerequisites
- Python 3.12 or newer
- Node.js 20 or newer
- PostgreSQL running locally

### 1. Clone the repository

```bash
git clone <your-repository-url>
cd MassCommPlatform
```

### 2. Create the database

```sql
CREATE DATABASE mass_communication_db;
```

### 3. Backend setup

```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install fastapi "uvicorn[standard]" sqlalchemy alembic "psycopg[binary]" \
    pydantic-settings "pydantic[email]" python-jose passlib bcrypt \
    python-multipart pandas openpyxl
```

Create `backend/.env` (see [Environment Variables](#environment-variables)), then run the migrations and start the server:

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

- API: http://127.0.0.1:8000
- Swagger docs: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

### 4. Frontend setup

```bash
cd frontend
npm install
npm run dev
```

The app opens at http://localhost:5173.

> The backend only allows requests from `http://localhost:5173`. If you run the frontend on another port, update the CORS origin in `backend/app/main.py`.

---

## Environment Variables

Create `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg://<user>:<password>@localhost:5432/mass_communication_db
SECRET_KEY=<a-long-random-string>
GEMINI_API_KEY=<your-gemini-api-key>
# Optional alternative:
# AI_PROVIDER=groq
# GROQ_API_KEY=<your-groq-api-key>
# GEMINI_MODEL=gemini-3.1-flash-lite
# AI_REQUEST_TIMEOUT_SECONDS=30
# AI_MAX_RETRIES=1
# AI_RATE_LIMIT_PER_MINUTE=20
# ACCESS_TOKEN_EXPIRE_MINUTES=720
```

Optional frontend variable (`frontend/.env`):

```env
VITE_API_URL=http://127.0.0.1:8000
```

Choose one supported provider and store its key only in `backend/.env`. Gemini is the default; if Gemini is not configured and a Groq key is present, the service uses Groq. Set `AI_PROVIDER=groq` to select Groq explicitly. AI requests are protected by JWT authentication, and provider errors return a retryable API error.

**Never commit `.env` files.** They are listed in `.gitignore`.

---

## User Roles

| Role | Access |
|------|--------|
| **Admin** | Everything, including User Management and compliance-rule administration |
| **Campaign Manager** | Audience, segments, campaigns, content review, and approval |
| **Communication Team** | Audience, segments, campaigns, and content drafting |

Admin accounts cannot be created through public registration. Users register as Campaign Manager or Communication Team, and an Admin can change roles later in User Management.

---

## API Overview

Full interactive documentation is available at `/docs` (Swagger).

| Area | Endpoints |
|------|-----------|
| Health | `GET /health` |
| Auth | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| Admin | `GET /api/admin/users`, `PATCH /api/admin/users/{id}/role`, `PATCH /api/admin/users/{id}/status` |
| Audience | `POST/GET /api/audience/`, `GET /api/audience/stats`, `POST /api/audience/bulk-upload`, `GET/PUT/DELETE /api/audience/{id}` |
| Segments | `POST/GET /api/segments/`, `POST /api/segments/preview`, `GET/PUT/DELETE /api/segments/{id}`, `GET /api/segments/{id}/members` |
| Campaigns | `POST/GET /api/campaigns/`, `GET/PUT/DELETE /api/campaigns/{id}`, `PATCH /api/campaigns/{id}/status`, `POST /api/campaigns/{id}/clone` |
| Templates | `POST/GET /api/templates/`, `GET/PUT/DELETE /api/templates/{id}`, `POST /api/templates/{id}/preview` |
| AI generation | `POST /ai/generate`, `GET /ai/history`, `PATCH /ai/history/{id}` (edit title), `DELETE /ai/history/{id}` (remove from history) |
| Translation | `POST /ai/translate`, `POST /ai/translate/bulk`, `POST /ai/detect-language` |
| Personalization | `POST /ai/personalize`, `POST /ai/personalize/variants`, `POST /ai/personalize/preview` |
| Tone and review | `POST /ai/analyze-tone`, `POST /ai/improve-tone`, `POST /ai/review` |
| Compliance and approval | `/ai/compliance-rules`, `/ai/content/{id}/submit`, `/approve`, `/reject`, `/history` |
| Campaign content pipeline | `POST /campaigns/{id}/content/pipeline`, `GET /campaigns/{id}/content` |
| AI usage | `GET /ai/health`, `GET /ai/usage` |

---

## Demo Flow

1. Open the landing page and click **Register**.
2. Register a user, then **Log in**. The dashboard menu depends on your role.
3. Go to **Audience**: add members one by one, or bulk-upload a CSV.
4. Go to **Segments**: click **New segment**, add rules (for example language = Tamil, age above 40, city = Chennai), preview the count, and save.
5. Go to **Templates**: click **New Template** and save a message such as `Hello {name}, a health camp is happening in {area}.`
6. Go to **Campaigns**: click **New Campaign**, choose the template in step 1, pick the segment in step 2, choose channels and dates in step 3, and **Save as Draft** in step 4.
7. Open the campaign and select **Build content**. Use the Content Studio wizard to generate a message, translate it, create segment variants, analyze tone, and review it.
8. Edit and review each language/segment message, submit it for approval, then have a Campaign Manager or Admin approve it. Critical compliance issues prevent approval.
9. Back on the **Dashboard**, see the counts, recent campaigns and language chart update.

### Backend unit tests

From the `backend` folder, run:

```bash
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `No module named 'pydantic_settings'` (or another module) | Activate the virtual environment, then run `pip install pydantic-settings` (or the missing package). |
| Backend cannot connect to the database | Check that PostgreSQL is running and `DATABASE_URL` in `.env` is correct. |
| Tables are missing | Run `alembic upgrade head` from the `backend` folder. |
| Frontend shows "Could not reach the server" | Start the backend on port 8000 and confirm `/health` responds. |
| AI endpoint returns "AI is not configured" | Add `GEMINI_API_KEY` or `GROQ_API_KEY` to `backend/.env`, then restart FastAPI. |
| CORS error in the browser | Run the frontend on port 5173, or change the allowed origin in `main.py`. |
| bcrypt or passlib error on register or login | Install a compatible version: `pip install "bcrypt==4.0.1"`. |

---

## Roadmap

- **Milestone 2:** Complete (Tasks 7 to 12): AI content generation, translation, personalization, tone analysis, quality review, compliance, and approval
- **Milestone 3:** Email, SMS, WhatsApp and push delivery, scheduling, engagement tracking, analytics dashboards