# JanConnect: AI-Powered Multilingual Public Awareness and Mass Communication Platform

A full-stack platform for managing audiences, building targeted segments, and planning public-awareness campaigns with reusable message templates.

> **Status: Milestones 1 and 2 complete (Tasks 1 to 12).**
> Milestone 2 adds AI drafting, translation, personalization, tone and quality review, compliance, and content approval. Delivery and analytics remain future work.

---

## Table of Contents

1. [Features (Milestone 1)](#features-milestone-1)
2. [Tech Stack](#tech-stack)
3. [Project Structure](#project-structure)
4. [Database Design](#database-design)
5. [Getting Started](#getting-started)
6. [Environment Variables](#environment-variables)
7. [User Roles](#user-roles)
8. [API Overview](#api-overview)
9. [Demo Flow](#demo-flow)
10. [Troubleshooting](#troubleshooting)

---

## Features (Milestone 1)

### Task 1: Project Setup, Database Design and Landing Page
- FastAPI project with a clean structure: `routers`, `models`, `schemas`, `services`, `core`
- SQLAlchemy database connection, environment-based configuration, Alembic migrations
- Core tables: users, roles, audience members, segments, campaigns, templates, messages, delivery logs, feedback
- `GET /health` endpoint and CORS enabled for the frontend
- React app with routing, a global theme, and a reusable layout (navbar, footer, sidebar)
- Responsive landing page: hero, features, how-it-works steps, Login and Register buttons
- Axios service with a base URL, tested against `/health`

### Task 2: User Registration
- `POST /auth/register` with name, email, phone, organization, password and requested role
- Pydantic validation (email format, strong password, no duplicate email)
- Passwords hashed with bcrypt, never stored in plain text
- Default roles seeded: Admin, Campaign Manager, Communication Team
- Clear responses with proper status codes (201, 400, 409)
- Register page with validation, password-strength indicator, loading spinner, backend error display, and redirect to Login on success

### Task 3: Login, JWT Authentication and Role-Based Access
- `POST /auth/login` returns a JWT access token; `GET /auth/me` returns the current profile and role
- Reusable dependencies to protect routes and check roles
- Admin APIs: list users, change a user's role, activate or deactivate a user
- 401 and 403 handling for expired or invalid tokens
- Login page with "show password" toggle, Axios interceptor that attaches the token, and automatic logout on token expiry
- Protected routes and a dashboard shell whose menu changes by role (only Admin sees User Management)
- Admin-only User Management page

### Task 4: Audience Database Management
- Audience member CRUD with pagination, search and filters
- Bulk upload from CSV or Excel with row-level validation and a summary of added and failed rows
- Duplicate prevention (same email or phone)
- `GET /api/audience/stats` returns totals by language, city and channel
- Audience page with data table, filters, sorting, add and edit modal, drag-and-drop CSV upload with a sample template, delete confirmation, and summary cards

### Task 5: Audience Segmentation
- Segments store their filter rules as JSON
- Rule engine converts rules to database queries: age range, gender, city and state, language, occupation, department, and engagement history
- AND / OR rule combination
- `POST /api/segments/preview` returns the member count and a sample before saving
- `GET /api/segments/{id}/members` with pagination
- Visual segment builder with live preview, segments list, and a members view with a language distribution chart

### Task 6: Campaign Workflow, Templates and Content Library
- Campaign CRUD, status change, and clone APIs
- Types: Awareness, Emergency Alert, Educational, Organizational Announcement
- Statuses: Draft, In Review, Approved, Scheduled, Running, Completed, Failed
- Emergency campaigns automatically get **High** priority; other campaigns can use Low, Normal, or High, and edits preserve their status
- Campaign creator is taken from the signed-in user, and selected audience segments are validated
- Template CRUD with search across names, message bodies, and tags; category filters; placeholders such as `{name}` and `{area}`; and a sample-filled live preview
- Four-step campaign creation wizard (basic info, audience, channels and dates, review), with a "use template" option
- Campaigns list with colour-coded status badges, search and filters
- Template Library with category tabs, search, create and edit form, and live preview

### UI
- Create and edit forms for campaigns, templates and segments open in a popup over a blurred background
- A role-aware dashboard home with live counts, recent campaigns, a getting-started checklist, and an audience-by-language chart
- Responsive layout for desktop and mobile

### Milestone 2: AI Content Workflow (Tasks 7 to 12)
- Gemini-backed (or Groq-compatible) message generation with campaign prompts, per-user rate limiting, retries, timeout, saved prompts/output, editable drafts, templates, and generation history; generated messages include `[Name]` and `[City]` placeholders, with format/length chosen from the selected delivery channel
- SMS-aware drafting and character counters; bulk translation into Hindi, Kannada, Tamil, Telugu, Marathi, Bengali, Gujarati, Malayalam, Punjabi, and Urdu, with placeholders, dates, links, and numbers protected and repeated translations cached
- Segment-level variants based on the segments selected for a campaign, recipient previews, placeholder substitution, and translated recipient messages
- Tone/sentiment/readability/clarity analysis, quick rewrites, and rule-based checks for SMS length, repeated exclamation marks, and all-caps words
- AI review plus admin-managed banned-word, mandatory-phrase, and channel-length compliance rules
- Review submission, manager/admin approval or rejection with comments, approval audit history, and a hard block on approval when critical issues exist or content changed after review
- Campaign Content Studio wizard: Generate → Translate → Personalize → Tone → Review → Approve, with progress navigation, campaign-linked summaries, loading/error/retry states, and a global recent-generations library that shows the latest draft per title and campaign, with edit and remove actions
- AI review findings remain visible while editing; suggested fixes can be selected individually or applied together, and changed content must be reviewed again before submission
- Generations can be edited or removed from the recent library without deleting linked campaign content or approval records; editing approved content creates a separate draft revision
- Swagger documentation at `/docs`, AI health/usage at `/ai/health` and `/ai/usage`, and unit tests with mocked AI calls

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