> **ARCHIVED HISTORICAL SPECIFICATION:** This document is the original project blueprint and is preserved for historical reference only. It does **not** represent the current system. All AI classification, automated triage, and automated expert recommendation features described below have been removed; the current platform operates with a strictly human-controlled workflow.

# TELEGRAM AI-ASSISTED EXPERT QUESTION MANAGEMENT SYSTEM
## Complete Technical and Functional Implementation Blueprint

**Project type:** Telegram-based Human Expert Question Management Platform  
**Primary language:** Amharic (100% user-facing interface)  
**Architecture:** Telegram Bot + Web Administration Dashboard + AI Service + PostgreSQL  
**Answering authority:** Human experts only

---

# 1. SYSTEM OBJECTIVE

Build a platform where people submit questions through Telegram, administrators organize those questions, department heads assign experts, and qualified experts prepare and send answers.

AI is an administrative assistant. It must never independently answer users' questions or impersonate an expert.

The system must support:
- Five initial departments.
- Hierarchical role-based management.
- AI-assisted question classification.
- AI-assisted and controlled automatic assignment.
- Expert availability and workload management.
- Selective answer review.
- Private answer delivery.
- Optional public channel publishing.
- Complete activity history.
- Amharic-only user-facing interfaces.

# 2. ORGANIZATIONAL STRUCTURE

## Level 1: Super Admin
Full system authority.

Permissions:
- Create and manage all accounts.
- Create and manage departments.
- Appoint Department Heads and Sub Admins.
- Approve and deactivate experts.
- Configure AI behavior.
- Configure assignment and review policies.
- Set workload limits.
- View all questions and reports.
- Manage channel publishing.
- Access audit logs.
- Configure privacy and security.

## Level 2: Sub Admin
Central question management.

Permissions:
- Review incoming questions.
- Review AI classifications.
- Correct department classifications.
- Identify sensitive and urgent cases.
- Send questions to departments.
- Monitor unanswered questions.
- Escalate exceptional cases.

## Level 3: Department Head
One Head per department, with an optional Deputy Head.

Permissions:
- View department questions.
- Manage department experts.
- Check expert availability.
- Approve AI recommendations.
- Manually assign and reassign questions.
- Monitor expert workload.
- Review selected answers.
- Handle escalations.
- Generate department reports.

## Level 4: Experts
Qualified human answer providers.

Permissions:
- View assigned questions.
- Accept or decline assignments.
- Write and edit draft answers.
- Submit answers for review when required.
- Send approved or directly authorized answers.
- View personal work history.
- Change availability.

## Level 5: Question Senders
Ordinary Telegram users.

Permissions:
- Submit questions.
- View their question status.
- Receive expert answers.
- Continue a conversation about their question.
- Request clarification.
- Provide feedback.
- Request confidential handling or deletion, subject to applicable retention requirements.

# 3. INITIAL DEPARTMENTS

The system starts with these five departments.

### Department 1: የሥነ-ልቦና ጉዳዮች
Psychology Department

Expert specializations:
- Mental health professionals.
- Counseling professionals.
- Emotional support specialists.
- Stress management specialists.
- Behavioral health professionals.

### Department 2: የቤተክርስቲያንና መንፈሳዊ ጉዳዮች
Church and Spiritual Department

Expert specializations:
- Biblical studies.
- Theology.
- Church teachings.
- Spiritual guidance.
- Religious education.

### Department 3: የግንኙነትና ቤተሰብ ጉዳዮች
Relationship and Family Department

Expert specializations:
- Marriage counseling.
- Family relationships.
- Parenting guidance.
- Relationship communication.
- Family conflict resolution.

### Department 4: የሕይወት ምክር
Life Advice Department

Expert specializations:
- Personal development.
- Career guidance.
- Decision-making.
- Personal goals.
- Life skills.

### Department 5: ሌሎች ጉዳዮች
Other Questions Department

Expert specializations:
- General consultation.
- Specialized referrals.
- Questions outside the other departments.
- Cross-department coordination.

Departments and specializations must be configurable by the Super Admin.

# 4. QUESTION PROCESSING WORKFLOW

## Step 1: Question submission

The user opens the Telegram bot and selects:

- ጥያቄ መላክ
- የጥያቄዬን ሁኔታ ማየት
- የተሰጠኝን መልስ ማየት
- እገዛ

The user submits a written question or supported voice message.

The system creates a unique question ID.

## Step 2: AI classification

The AI analyzes:
- Main subject.
- Possible department.
- Relevant specialization.
- Urgency indicators.
- Whether additional clarification is needed.
- Whether the question may involve sensitive information.

AI generates a classification recommendation with a confidence score and explanation.

AI classification is not a professional diagnosis.

Low-confidence classifications go to the Sub Admin for review.

## Step 3: Human classification

The Sub Admin can:
- Accept the AI recommendation.
- Change the department.
- Add a secondary department.
- Mark the question urgent.
- Request clarification.
- Escalate the question.

The approved classification becomes the official classification.

## Step 4: Department assignment

The Department Head receives the question.

The system checks:
- Expert qualifications.
- Department membership.
- Specialization.
- Current workload.
- Availability.
- Previous assignments.
- Maximum capacity.

## Step 5: Hybrid assignment

The system supports three assignment conditions:

**Automatic assignment**

Routine questions can be assigned automatically when all approved eligibility conditions are met.

**Human-approved assignment**

Sensitive, ambiguous or high-risk questions require Department Head approval.

**Manual assignment**

The Department Head can select any eligible available expert.

If no eligible expert exists, the question stays in the waiting queue.

## Step 6: Expert response

The expert receives the assigned question privately.

Available actions:

- ጥያቄውን መቀበል
- ጥያቄውን አለመቀበል
- መልስ መጻፍ
- ለግምገማ መላክ
- ተጨማሪ መረጃ መጠየቅ

## Step 7: Selective answer review

The system determines the review requirement using configurable policies.

Ordinary questions:
- Expert prepares the answer.
- Expert presses Send.
- Answer is delivered directly to the original sender.

Sensitive questions:
- Expert prepares the answer.
- Expert submits it for review.
- Department Head reviews the answer.
- Head approves or requests changes.
- Authorized expert or Head sends the approved answer.

The system must record who actually authorized and sent the answer.

## Step 8: Answer delivery

The original question sender receives the answer in the original private Telegram conversation.

The system records:
- Answer content.
- Answering expert.
- Reviewer, if applicable.
- Sending user.
- Sending time.
- Delivery status.

## Step 9: Optional channel publishing

Only selected questions and answers can be published.

Before publication:
- Obtain the sender's consent.
- Obtain the required administrative approval.
- Remove personal identifying information.
- Check that the content is appropriate for public viewing.

Private questions must never automatically appear in a public channel.

# 5. QUESTION STATUS MANAGEMENT

Use a controlled status lifecycle:

| Internal status | Amharic label |
|---|---|
| NEW | አዲስ ጥያቄ |
| CLASSIFYING | በመመደብ ላይ |
| REVIEWING | በግምገማ ላይ |
| WAITING_DEPARTMENT | ወደ ዘርፍ በመላክ ላይ |
| WAITING_EXPERT | ባለሙያ በመጠበቅ ላይ |
| ASSIGNED | ለባለሙያ ተሰጥቷል |
| IN_PROGRESS | በመልስ ዝግጅት ላይ |
| ANSWER_REVIEW | ግምገማ በመጠበቅ ላይ |
| APPROVED | መልሱ ጸድቋል |
| COMPLETED | ተጠናቋል |
| REASSIGNED | ወደ ሌላ ባለሙያ ተላልፏል |
| ESCALATED | ወደ ከፍተኛ ኃላፊ ተልኳል |
| CLOSED | ተዘግቷል |

Status changes must be validated by the backend. Users must not be able to skip required approval stages.

# 6. DATABASE DESIGN

Use PostgreSQL as the primary database.

## Main database tables

### users
Stores all platform accounts.

Fields:
- id (UUID, primary key)
- telegram_user_id (unique)
- full_name
- phone_number (optional)
- language
- account_status
- created_at
- updated_at

### roles
Stores available roles.

Fields:
- id
- role_name
- description

Initial roles:
- SUPER_ADMIN
- SUB_ADMIN
- DEPARTMENT_HEAD
- DEPUTY_HEAD
- EXPERT
- QUESTION_SENDER

### user_roles
Links users to their assigned roles.

Fields:
- id
- user_id
- role_id
- department_id (nullable)
- assigned_by
- assigned_at

This allows one person to hold multiple authorized roles.

### departments
Stores departments.

Fields:
- id
- name_am
- name_en (internal reference only)
- description
- department_head_id
- deputy_head_id
- is_active
- created_at

### specializations
Stores department-specific expert fields.

Fields:
- id
- department_id
- name_am
- description
- is_active

### expert_profiles
Stores expert qualifications.

Fields:
- id
- user_id
- professional_title
- qualifications
- experience
- maximum_pending_questions
- availability_status
- verification_status

### expert_specializations
Links experts to their verified areas of expertise.

Fields:
- expert_id
- specialization_id
- verification_status
- verified_by

### questions
Stores incoming questions.

Fields:
- id (UUID)
- ticket_number
- sender_id
- question_text
- question_type
- attachment_reference
- primary_department_id
- secondary_department_id (nullable)
- approved_specialization_id
- urgency_level
- confidentiality_level
- status
- created_at
- updated_at

### ai_classifications
Stores AI recommendations separately from human-approved classifications.

Fields:
- id
- question_id
- suggested_department_id
- suggested_specialization_id
- confidence_score
- urgency_suggestion
- sensitivity_flags
- explanation
- model_version
- created_at

### assignments
Stores assignment history.

Fields:
- id
- question_id
- expert_id
- assigned_by
- assignment_method
- assignment_status
- accepted_at
- completed_at
- created_at

Assignment methods:
- MANUAL
- AI_SUGGESTED_APPROVED
- AI_AUTOMATIC

Never overwrite previous assignment records.

### answers
Stores expert responses.

Fields:
- id
- question_id
- expert_id
- answer_text
- answer_status
- submitted_at
- sent_at
- created_at
- updated_at

### answer_reviews
Stores approval history.

Fields:
- id
- answer_id
- reviewer_id
- review_decision
- review_comment
- reviewed_at

### publication_records
Stores channel publication history.

Fields:
- id
- question_id
- answer_id
- sender_consent
- anonymization_status
- approved_by
- channel_id
- telegram_message_id
- published_at
- publication_status

### notifications
Stores notifications.

Fields:
- id
- recipient_id
- question_id
- notification_type
- message
- delivery_status
- created_at

### audit_logs
Records administrative actions.

Fields:
- id
- actor_id
- action
- entity_type
- entity_id
- previous_values
- new_values
- ip_address (for dashboard actions)
- created_at

### system_settings
Stores configurable platform policies.

Fields:
- id
- setting_key
- setting_value
- updated_by
- updated_at

Additional tables should support conversation messages, consent records, attachments, escalation events, expert availability schedules and AI assignment decisions.

## Database relationships

- One user can have multiple roles.
- One department can have multiple experts.
- One expert can have multiple verified specializations.
- One question can have multiple classification records.
- One question can have multiple assignment records over time.
- One question can have multiple answer drafts and revisions.
- One answer can have multiple review records.
- One question can have an optional publication record.

All question, answer, assignment and review records must retain their history.

# 7. PERMISSION MATRIX

Legend:
- FULL = Full authorized control.
- DEPT = Only within the person's department.
- OWN = Only the person's own records.
- APPROVAL = Approval authority.
- NO = No access.

| Action | Super Admin | Sub Admin | Head | Expert | Sender |
|---|---|---|---|---|---|
| Manage all accounts | FULL | NO | NO | NO | NO |
| Manage departments | FULL | NO | NO | NO | NO |
| View all questions | FULL | FULL | DEPT | OWN | OWN |
| Classify questions | FULL | FULL | DEPT | NO | NO |
| Assign experts | FULL | Limited | DEPT | NO | NO |
| Auto-assignment settings | FULL | NO | Limited | NO | NO |
| Manage experts | FULL | NO | DEPT | OWN profile | NO |
| Write answers | Authorized | NO | If assigned | OWN | NO |
| Review answers | FULL | NO | APPROVAL | NO | NO |
| Send expert answers | Authorized | NO | Policy-based | OWN | NO |
| Publish to channel | FULL | Limited | APPROVAL | NO | NO |
| View system reports | FULL | Limited | DEPT | OWN | NO |
| View audit logs | FULL | Limited | DEPT | NO | NO |

Every permission must be checked on the server, not just hidden from the Telegram menu.

# 8. AI SERVICE ARCHITECTURE

AI should operate as a separate backend service.

It has five permitted responsibilities:

1. Question classification.
2. Specialization identification.
3. Urgency and sensitivity flag suggestions.
4. Expert matching recommendations.
5. Administrative summaries and reports.

## AI assignment logic

An expert is eligible only if:
- They are active.
- They are verified.
- They belong to the appropriate department.
- Their specialization matches the approved requirement.
- They are available.
- Their pending workload is below their capacity.

The AI ranks eligible experts using configurable criteria.

The final automatic assignment must be checked and recorded by the backend. AI recommendations alone must never grant permissions or bypass eligibility rules.

## AI safety restrictions

- AI never generates or sends the final expert answer.
- AI never diagnoses psychological conditions.
- AI never overrides an expert's professional qualifications.
- AI never sends confidential questions to unauthorized departments.
- AI never publishes private questions.
- AI cannot modify its own permissions.
- Every automatic decision is recorded.
- Low-confidence decisions are escalated to a human.

# 9. AMHARIC TELEGRAM INTERFACE

All user-facing strings must be stored in a translation resource system and default to Amharic.

## User interface

Welcome:

"እንኳን ወደ ጥያቄና መልስ አገልግሎታችን በደህና መጡ። ጥያቄዎን ይላኩልን፤ በተገቢው ዘርፍ ላለ ባለሙያ እናስተላልፋለን።"

Main menu:
- ጥያቄ መላክ
- የጥያቄዬን ሁኔታ ማየት
- የተሰጠኝን መልስ ማየት
- የቀድሞ ጥያቄዎቼ
- እገዛ

Question submission:

"እባክዎ ጥያቄዎን በግልጽ ያቅርቡ።"

Confirmation:

"ጥያቄዎ ተቀብሏል። የጥያቄ ቁጥርዎ፦ {ticket_number}"

Answer notification:

"ለጥያቄዎ መልስ ተዘጋጅቷል። መልሱን ለማየት ከታች ይጫኑ።"

## Department Head interface

- የእኔ ዘርፍ
- አዲስ ጥያቄዎች
- ያልተመደቡ ጥያቄዎች
- ባለሙያዎች
- ባለሙያ መመደብ
- የሥራ ጫና
- ለግምገማ የቀረቡ መልሶች
- የቆዩ ጥያቄዎች
- ሪፖርቶች

## Expert interface

- የተመደቡልኝ ጥያቄዎች
- አዲስ ጥያቄዎች
- መልስ መጻፍ
- ረቂቅ መልሶች
- ለግምገማ መላክ
- መልስ መላክ
- የተጠናቀቁ ጥያቄዎች
- የሥራ ሁኔታዬ

## Super Admin interface

- ዋና ዳሽቦርድ
- ተጠቃሚዎች
- አስተዳዳሪዎች
- ዘርፎች
- ባለሙያዎች
- ጥያቄዎች
- የAI ቅንብሮች
- የምደባ ቅንብሮች
- የማጽደቅ ቅንብሮች
- የቴሌግራም ቻናል
- ሪፖርቶች
- የደህንነት ታሪክ
- የስርዓት ቅንብሮች

# 10. ADMINISTRATION WEB DASHBOARD

The Telegram bot should handle daily communication.

The web dashboard should handle complex administration.

Dashboard sections:
- System overview.
- Total questions received.
- Questions waiting for classification.
- Questions waiting for assignment.
- Questions currently being answered.
- Questions waiting for review.
- Completed questions.
- Department performance.
- Expert workload.
- Assignment history.
- Publication history.
- AI classification accuracy.
- Security and activity reports.

The dashboard must be responsive and entirely in Amharic.

# 11. TECHNICAL STACK

Recommended implementation:

| Layer | Technology |
|---|---|
| Telegram integration | Telegram Bot API |
| Backend | Python + FastAPI |
| Telegram framework | aiogram |
| Database | PostgreSQL |
| Database access | SQLAlchemy |
| Migrations | Alembic |
| Background jobs | Redis + Celery |
| AI integration | LLM API with structured outputs |
| Administration dashboard | React + TypeScript |
| API security | Role-based access control |
| Deployment | Docker |
| Reverse proxy | Nginx |

Use webhook-based Telegram updates in production, with secure webhook verification.

Use database transactions to prevent duplicate assignments and duplicate answer delivery.

# 12. SECURITY AND CONFIDENTIALITY

Mandatory controls:

- Encrypted network connections.
- Secure password storage for dashboard accounts.
- Two-factor authentication for administrators.
- Restricted expert access.
- Private Telegram delivery.
- Consent management for public publishing.
- Encrypted backups.
- Audit logs.
- Rate limiting.
- Attachment validation.
- Session management.
- Data retention and deletion policies.

Psychological and family questions require particularly strong confidentiality.

Create an emergency escalation procedure for immediate safety risks, involving qualified humans and appropriate local emergency resources.

# 13. DEVELOPMENT PHASES

Phase 1: Foundation
- Database.
- Authentication.
- User roles.
- Department management.
- Amharic language resources.

Phase 2: Telegram bot
- User registration.
- Question submission.
- Question history.
- Notifications.

Phase 3: Administration
- Super Admin dashboard.
- Sub Admin dashboard.
- Department Head dashboard.
- Expert dashboard.

Phase 4: Expert management
- Expert profiles.
- Qualifications.
- Specializations.
- Availability.
- Workload tracking.

Phase 5: AI integration
- Question classification.
- Specialization suggestions.
- Expert matching.
- Hybrid assignment.
- Administrative reports.

Phase 6: Answer workflow
- Expert drafts.
- Selective review.
- Approval.
- Private delivery.
- Public channel publishing.

Phase 7: Testing and deployment
- Permission testing.
- Security testing.
- Amharic language testing.
- Assignment conflict testing.
- Delivery testing.
- Production deployment.

# 14. ACCEPTANCE CRITERIA

The platform is ready for its first production release when:

1. Users can submit questions through Telegram.
2. Questions are stored with unique identifiers.
3. AI can recommend the correct department.
4. Administrators can correct AI classifications.
5. The five departments operate independently.
6. Heads can see available experts and their workloads.
7. Hybrid assignment works according to approved policies.
8. Experts can accept, decline and answer assigned questions.
9. Sensitive answers require the configured review.
10. Experts can send authorized answers to the original sender.
11. Selected answers can be published with consent and approval.
12. No unauthorized role can access restricted questions.
13. All user-facing menus and messages are in Amharic.
14. All administrative and assignment actions are auditable.
15. AI cannot independently answer or send questions to users.

**FINAL DESIGN PRINCIPLE**

The Super Admin governs the entire platform. Sub Admins coordinate incoming questions. Department Heads manage their departments. Experts provide the answers. Users receive the answers. AI supports the entire administrative process without replacing human expertise.