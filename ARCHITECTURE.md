# Architecture Specification — Expert Question Management Platform

## 1. System Architecture Overview

The platform is designed as a secure, modular monolith backend paired with an asynchronous worker, a dedicated Telegram bot client, and a responsive Amharic React administration dashboard.

```
                              [ Telegram Users ]
                                      |
                                      v
                             [ Telegram Bot API ]
                                      |
                                      v
                          [ aiogram Bot Service ]
                                      | (Internal REST / Webhook)
                                      v
 [ React Admin Dashboard ] ---> [ Nginx Reverse Proxy ]
                                      |
                                      v
                       [ FastAPI Backend Application ]
                       /              |
                      v               v
                [ PostgreSQL ]     [ Redis ]
               (Database State)  (Broker/Cache)
                                      |
                                      v
                               [ Celery Worker ]
                           (Async Tasks & Delivery)
```

## 2. Component Breakdown

### A. FastAPI Backend (`backend/`)
- **API Engine**: FastAPI with async route handlers and Pydantic v2 schemas.
- **Database Layer**: SQLAlchemy 2.0 ORM with PostgreSQL driver (asyncpg / psycopg).
- **Security & RBAC**: OAuth2 / Bearer JWT tokens with custom dependency injectors verifying user roles and department scope.
- **Audit Service**: Synchronous database triggers and middleware recording mutations across sensitive entities.
- **Domain Services**:
  - `question_service`: Manages ticket creation, lifecycle transitions, attachments.
  - `assignment_service`: Implements hybrid eligibility checks, capacity validation, assignment history.
  - `review_service`: Enforces selective review policies for sensitive answers.
  - `ai_service`: Structured triage analysis (department suggestions, sensitivity detection).

### B. Telegram Bot (`bot/`)
- Built on `aiogram 3.x` with modular routers:
  - `sender_router`: Question intake, tracking, private answer viewing.
  - `expert_router`: Assignment acceptance, notifications, quick status.
  - `admin_router`: Quick escalation alerts for Department Heads.
- Localized strictly in Amharic through localized resource bundles.
- Communicates with FastAPI via internal authenticated HTTP service clients.

### C. Web Administration Dashboard (`frontend/`)
- Single-page application built with React 18, TypeScript, and Vite.
- Styled with Tailwind CSS matching the official brand palette:
  - Primary Navy: `#183B68`
  - Golden Yellow: `#F3E900`
  - Secondary Blue: `#315F98`
  - Light Background: `#F3F6FB`
  - Text: `#172B4D`
- Ethiopic font integration: `Noto Sans Ethiopic`.
- Role-gated dashboard routes for Super Admin, Sub Admin, Department Head, and Expert.

### D. Asynchronous Processing (`worker/`)
- Powered by Redis and Celery.
- Handles asynchronous background jobs:
  - Outgoing Telegram notification delivery with exponential backoff.
  - Delivery status tracking and retry management.

## 3. Database Schema Blueprint (PostgreSQL)

Key tables and relationships:
- `users`: Core account data with Telegram ID and dashboard credentials.
- `roles`: Role definitions (`SUPER_ADMIN`, `SUB_ADMIN`, `DEPARTMENT_HEAD`, `DEPUTY_HEAD`, `EXPERT`, `QUESTION_SENDER`).
- `user_roles`: Many-to-many user-role assignments with optional `department_id` scope.
- `departments`: The 5 core departments in Amharic with head pointers.
- `specializations`: Department-bound capability tracks.
- `expert_profiles`: Workload limits, availability flags, credential notes.
- `expert_specializations`: Verified expert qualification links.
- `questions`: Central ticket repository with UUIDs, status state machine, urgency, sensitivity.
- `ai_classifications`: Historical classification records (table retained for data integrity; no new rows written).
- `assignments`: Complete log of every assignment attempt, acceptance, rejection, and reassignment.
- `answers`: Expert-authored responses.
- `answer_reviews`: Multi-stage review feedback, approvals, and revision requests.
- `publication_records`: Consent tracking, anonymized text, channel post IDs.
- `audit_logs`: Immutable action trail (actor, action, entity, before/after values, IP).
- `system_settings`: Dynamic operational toggles (review thresholds, max workloads).

## 4. Question Status Lifecycle

```
[ NEW ]  ← Question submitted by member; awaits human review
   |
   v (Admin or Sub Admin manually classifies: sets department, urgency, confidentiality)
[ WAITING_DEPARTMENT ]
   |
   v
[ WAITING_EXPERT ]
   |
   v
[ ASSIGNED ] ---> Expert Accepts / Declines (reverts to WAITING_EXPERT)
   |
   v
[ IN_PROGRESS ]
   |
   +---> (Routine: Direct Delivery) -------> [ APPROVED / COMPLETED ]
   |
   +---> (Sensitive: Requires Review)
            |
            v
         [ ANSWER_REVIEW ]
            |
            +--> Head Rejects (back to IN_PROGRESS)
            +--> Head Approves
                   |
                   v
               [ APPROVED ] ---> [ COMPLETED ]
```


## 7. Permanent Dynamic Multilingual Architecture

The platform enforces end-to-end trilingual localization throughout its entire lifecycle:

### A. Supported Languages
1. **Amharic (`am`)** — Platform default language.
2. **English (`en`)**
3. **Afaan Oromoo (`om`)**

### B. Core Architectural Rules
- **No Hardcoded UI Strings**: All components consume translation tokens via `useLanguage()` and `t.<section>.<key>`. Hardcoding user-facing strings is strictly prohibited.
- **Protected Untranslated Content**:
  - Registered personal names of users, experts, administrators, and question senders remain strictly as stored.
  - Role identifiers (`SUPER_ADMIN`, `SUB_ADMIN`, `DEPARTMENT_HEAD`, `DEPUTY_HEAD`, `EXPERT`, `QUESTION_SENDER`) remain in English across all languages.
  - Unique ticket numbers, UUIDs, phone numbers, and emails remain untranslated.
  - Submitted question and answer text remain in their submitted language.
- **Database Multilingual Entities**: The 5 official departments, descriptions, and 23 specializations provide trilingual fields in the database schema (`name_am`, `name_en`, `name_om`, `description_en`, `description_om`), backed by frontend translation helpers (`getDepartmentName`, `getDepartmentDescription`, `getSpecializationName`).
- **Dynamic Language Switching**: State-preserving, instantaneous switching without reload, persisted in `localStorage` and synchronized via `PUT /api/v1/users/me`.
- **Automated Parity Verification**: Automated test suites enforce 100% key parity across `am.ts`, `en.ts`, and `om.ts` and verify translations in both backend and frontend.
