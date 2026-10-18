# JanConnect: AI-Powered Multilingual Public Awareness and Mass Communication Platform

A full-stack platform for managing audiences, building targeted segments, and planning public-awareness campaigns with reusable message templates.

> **Status: Milestone 1 complete (Tasks 1 to 6).**
> Milestone 2 (AI content and translation) and Milestone 3 (distribution and analytics) are not part of this version.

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
- Emergency campaigns automatically get **High** priority
- Template CRUD with search and category filter, placeholders such as `{name}` and `{area}`, and a placeholder-filled preview
- Four-step campaign creation wizard (basic info, audience, channels and dates, review), with a "use template" option
- Campaigns list with colour-coded status badges, search and filters
- Template Library with category tabs, search, create and edit form, and live preview

### UI
- Create and edit forms for campaigns, templates and segments open in a popup over a blurred background
- A role-aware dashboard home with live counts, recent campaigns, a getting-started checklist, and an audience-by-language chart
- Responsive layout for desktop and mobile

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
│   │   ├── models/        # SQLAlchemy models
│   │   ├── schemas/       # Pydantic schemas
│   │   ├── routers/       # auth, admin, audience, segments, campaigns, templates
│   │   ├── services/      # segment rule engine
│   │   ├── database.py    # engine and session
│   │   └── main.py        # FastAPI app, CORS, /health
│   ├── alembic/           # database migrations
│   ├── alembic.ini
│   └── .env               # local secrets (not committed)
├── frontend/
│   ├── src/
│   │   ├── pages/         # Login, Register, Dashboard, Audience, Segments,
│   │   │                  # Campaigns, Templates, User Management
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
```

Optional frontend variable (`frontend/.env`):

```env
VITE_API_URL=http://127.0.0.1:8000
```

`GEMINI_API_KEY` and `GROQ_API_KEY` appear in the settings file for Milestone 2 and are not used in this version.

**Never commit `.env` files.** They are listed in `.gitignore`.

---

## User Roles

| Role | Access |
|------|--------|
| **Admin** | Everything, plus User Management (change roles, activate or deactivate users) |
| **Campaign Manager** | Audience, segments, campaigns, templates |
| **Communication Team** | Audience, segments, campaigns, templates |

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

---

## Demo Flow

1. Open the landing page and click **Register**.
2. Register a user, then **Log in**. The dashboard menu depends on your role.
3. Go to **Audience**: add members one by one, or bulk-upload a CSV.
4. Go to **Segments**: click **New segment**, add rules (for example language = Tamil, age above 40, city = Chennai), preview the count, and save.
5. Go to **Templates**: click **New Template** and save a message such as `Hello {name}, a health camp is happening in {area}.`
6. Go to **Campaigns**: click **New Campaign**, choose the template in step 1, pick the segment in step 2, choose channels and dates in step 3, and **Save as Draft** in step 4.
7. Back on the **Dashboard**, see the counts, recent campaigns and language chart update.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `No module named 'pydantic_settings'` (or another module) | Activate the virtual environment, then run `pip install pydantic-settings` (or the missing package). |
| Backend cannot connect to the database | Check that PostgreSQL is running and `DATABASE_URL` in `.env` is correct. |
| Tables are missing | Run `alembic upgrade head` from the `backend` folder. |
| Frontend shows "Could not reach the server" | Start the backend on port 8000 and confirm `/health` responds. |
| CORS error in the browser | Run the frontend on port 5173, or change the allowed origin in `main.py`. |
| bcrypt or passlib error on register or login | Install a compatible version: `pip install "bcrypt==4.0.1"`. |

---

## Roadmap

- **Milestone 2:** AI content generation, multilingual translation, personalization, tone analysis, quality review
- **Milestone 3:** Email, SMS, WhatsApp and push delivery, scheduling, engagement tracking, analytics dashboards