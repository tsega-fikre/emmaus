# Architectural & Engineering Decisions (ADR)

## ADR-001: Modular Monolith vs Microservices
- **Context**: Need high velocity, clear transaction boundaries, strict relational constraints, and simplified deployment on Ubuntu WSL 2 and Docker.
- **Decision**: Adopt a modular monolith (FastAPI backend + Redis/Celery worker + aiogram bot + React SPA frontend).
- **Consequence**: Avoid distributed transactions and network latency while preserving clean module boundaries.

## ADR-002: Human-Only Answering Guarantee
- **Context**: Risk of automated or unverified systems generating inaccurate, offensive, or unqualified medical/theological advice.
- **Decision**: All question classification, triage, expert assignment, and answering are performed strictly by verified human administrators and experts.
- **Consequence**: Full ethical compliance, safety, and human accountability.

## ADR-003: Pure Amharic User-Facing Localization
- **Context**: The primary user demographic interacts in Amharic across Telegram and the administration dashboard.
- **Decision**: All customer and administrator touchpoints (prompts, buttons, tables, errors, notifications) are authored natively in Amharic with Ethiopic Unicode typography (`Noto Sans Ethiopic`). Internal code symbols, APIs, schema column names, and logs remain in clean standard English.
- **Consequence**: Seamless user experience without translation dissonance.

## ADR-004: Human-Controlled Assignment Workflow
- **Context**: Every incoming question requires accurate departmental routing and expert assignment with full human oversight.
- **Decision**: Implement a human-controlled assignment workflow:
  1. *Manual Triage*: Sub Admins or Super Admins classify incoming questions (department, urgency, confidentiality).
  2. *Manual Assignment*: Department Heads review eligible experts (filtered and sorted by department, specialization, workload, and availability) and explicitly assign questions.
- **Consequence**: Balances operational clarity with safety and human discretion.

## ADR-005: Department-Scoped RBAC
- **Context**: Department Heads and Experts must only view and manage tickets within their authorized departmental jurisdiction.
- **Decision**: Role-based access control enforces `user_roles.department_id` filtering at the database query layer via FastAPI dependencies. Super Admins retain global visibility; Sub Admins hold triage visibility.
- **Consequence**: Strict confidentiality, preventing unauthorized cross-department data exposure.

## ADR-006: Asynchronous Telegram Dispatch with Delivery History
- **Context**: Telegram API rate limits or network drops must not cause message loss or duplicate deliveries.
- **Decision**: Message dispatch is executed through Celery background tasks with database idempotency checks and exponential backoff retry.
- **Consequence**: Zero dropped messages and full audit tracking in `notifications` and `answers` tables.

## ADR-007: Web Dashboard Visual Architecture from Church Reference Image
- **Context**: A dedicated visual reference image (`Amharic Church Q&A Dashboard.png`) defines the layout, color scheme, typography, and component styling.
- **Decision**: Implement the React dashboard faithfully matching this reference:
  1. *Palette*: Deep navy sidebar and headers (`#183B68`, `#112A4D`), golden yellow action buttons and active indicators (`#F3E900`), light background (`#F3F6FB`), dark text (`#172B4D`).
  2. *Layout*: Left fixed navy sidebar with church emblem and navigation pills; top navy header with platform motto ("መጠየቅ • መማር • መገንባት"), notifications, and user role profile; main content area with welcome hero card, 4 metric cards, 7-day activity chart, recent questions list, active experts table, and 4 performance metric tiles; sticky dark navy footer.
  3. *Amharic Typography*: Integrated Ethiopic script (`Noto Sans Ethiopic`).
- **Consequence**: Strict fidelity to the official visual identity with full interactive functionality.

## ADR-008: Manual Expert Selection by Department Heads
- **Context**: Department Heads need full administrative control when assigning questions to experts, without automated recommendations or algorithmic scoring.
- **Decision**: Removed `recommend_experts_for_question` and all automated expert recommendation endpoints. Department Heads manually inspect the list of verified experts in their department (viewing their specializations, availability status, and current workload) and explicitly select whom to assign.
- **Consequence**: Total human accountability and zero automated or rule-based expert selection.

## ADR-009: Four-Gate Consent Pipeline for Public Channel Publishing
- **Context**: Church questions and expert answers possess high educational and pastoral value, but publishing them publicly must never compromise sender privacy or expose sensitive personal situations.
- **Decision**: Physically enforce 4 sequential, independent security gates before any content can be published:
  1. *Sender Consent Gate*: Question sender must have explicitly granted consent (`sender_consent=True`).
  2. *Answer Approval Gate*: The answer must be in `APPROVED` status from a verified expert and reviewed by a Department Head if sensitive.
  3. *Anonymization Gate*: Text must be explicitly scrubbed of names, locations, and identifying details, with non-empty `anonymized_text` stored.
  4. *Super Admin Gate*: Only Super Admins may execute the final approval (`POST /publications/{id}/approve`).
- **Consequence**: Zero accidental privacy breaches; church community benefits from safe, anonymized pastoral teachings.

## ADR-010: Three-Language Internationalization (Amharic, English, Afaan Oromo) & Hierarchical User Management
- **Context**: The platform serves a diverse community across Ethiopia requiring Amharic (primary), English, and Afaan Oromo. Furthermore, administrative security requires strict separation between Super Admin and Sub Admin capabilities.
- **Decision**:
  1. *Trilingual Architecture*: Full translations across all components for Amharic (`am`), English (`en`), and Afaan Oromo (`om`). Amharic remains the default. Language switcher in the dashboard header and login page toggles instantly without session loss, persists in `localStorage`, and synchronizes with user profile settings. Telegram bot also supports `am`, `en`, and `om` string catalogs.
  2. *Sub Admin vs Super Admin Separation*:
     - `SUPER_ADMIN` has unrestricted global access and manages Sub Admins, settings, and audit logs.
     - `SUB_ADMIN` manages all 5 departments, Department Heads, Experts, questions, triage, and workflows, but CANNOT create, modify, disable, or delete `SUPER_ADMIN` or `SUB_ADMIN` accounts (enforced at API level with 403 Forbidden).
     - Deactivation guards prevent deactivating the last active `SUPER_ADMIN`.
- **Consequence**: Full linguistic inclusivity across Ethiopia's major languages and robust privilege separation preventing privilege escalation.

## ADR-011: Permanent Dynamic Multilingual Architecture & Content Integrity Enforcement
- **Context**: As the platform evolves with new features, components, and workflows, linguistic parity must never regress or degrade. User-facing text must never be hardcoded, and specific system identifiers and registered personal names must be strictly protected from distortion.
- **Decision**:
  1. *Global Language Coverage*: Complete trilingual support across Amharic (`am` - default), English (`en`), and Afaan Oromoo (`om`) spanning all dashboards, navigation, forms, modals, tables, filters, notifications, charts, and future features.
  2. *Prohibition of Hardcoded Strings*: Never hardcode user-facing strings in UI components. Every new element must define synchronized keys across `am.ts`, `en.ts`, and `om.ts`.
  3. *Protected Content (Never Translated or Transliterated)*:
     - Expert, Administrator, and User registered personal names.
     - Question sender names.
     - Official system role identifiers: `SUPER_ADMIN`, `SUB_ADMIN`, `DEPARTMENT_HEAD`, `DEPUTY_HEAD`, `EXPERT`, `QUESTION_SENDER`.
     - Ticket numbers (`TKT-...`), UUIDs, email addresses, usernames, and phone numbers.
     - Original submitted question texts and expert answers (preserved in their original language).
  4. *Database-Driven Multilingual Content*: All dynamically managed entities (the 5 official departments, their descriptions, and 23 specializations) must store and expose trilingual data (`name_am`, `name_en`, `name_om`, `description_en`, `description_om`) with frontend fallback helpers (`getDepartmentName`, `getDepartmentDescription`, `getSpecializationName`).
  5. *State-Preserving Dynamic Switching*: Language toggling operates seamlessly without reloading, retains active page, form inputs, modal states, and authentication, persisting to `localStorage` and synchronizing with `PUT /api/v1/users/me`.
  6. *Automated Parity Enforcement*: Automated regression tests in Vitest and Pytest verify:
     - 100% key structure parity across `am.ts`, `en.ts`, and `om.ts`.
     - Trilingual department and specialization rendering.
     - Immutability of role identifiers and personal names.
- **Consequence**: Zero untranslated strings, guaranteed long-term maintainability, and consistent multilingual experience for all Ethiopian and global users.

## ADR-012: Comprehensive Six-Role Workflow Verification & Security Hardening
- **Context**: The platform operates across six distinct roles (`SUPER_ADMIN`, `SUB_ADMIN`, `DEPARTMENT_HEAD`, `DEPUTY_HEAD`, `EXPERT`, `QUESTION_SENDER`) with critical requirements for department isolation, anti-tampering, horizontal privilege separation, and privacy protection.
- **Decision**:
  1. *Sub Admin Horizontal Isolation*: A Sub Admin cannot create, edit, deactivate, or delete `SUPER_ADMIN` or peer `SUB_ADMIN` accounts. Any attempt yields `403 Forbidden` with an informative Amharic error message. Sub Admin can create and manage `DEPARTMENT_HEAD` and `EXPERT` accounts, assign them to departments and specializations, and oversee triage and questions across all 5 departments.
  2. *Last Active Super Admin Guard*: The platform prevents deleting or disabling the final active Super Admin account, returning `400 Bad Request` to avert administrative lockout.
  3. *Self-Privilege Escalation Prevention*: The profile update endpoint (`PUT /api/v1/users/me`) permits updates solely to `language`, `full_name`, `phone_number`, and `password`; role modification parameters are strictly ignored and forbidden.
  4. *Expert Department & Assignment Isolation*:
     - An Expert can only draft or submit answers for questions in departments to which they belong (`has_department_access`), OR questions explicitly assigned to them.
     - An Expert is strictly forbidden (`403 Forbidden`) from answering questions assigned to another expert.
  5. *Telegram Question Sender Ownership Verification*:
     - Questions submitted via Telegram route through `POST /api/v1/questions/telegram`, creating a persistent question and sender with `QUESTION_SENDER` role.
     - Question lookup endpoint `GET /api/v1/questions/ticket/{ticket_number}` accepts `telegram_user_id` query parameter and verifies that `question.sender.telegram_user_id == telegram_user_id`. Any attempt by another user to view status or answers yields `403 Forbidden`.
  6. *Human-Only Workflow Invariant*: All classification, triage, assignment, and answering are performed strictly by verified human roles. Automated systems are barred from drafting answers or communicating directly with question senders.
- **Consequence**: Complete structural isolation across all six roles, zero privilege escalation vectors, protected Telegram user privacy, and verified end-to-end question lifecycle.

