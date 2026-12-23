# የኢትዮጵያ ኦርቶዶክስ ተዋሕዶ ቤተክርስቲያን — የሊቃውንትና ባለሙያዎች የጥያቄና መልስ መድረክ
# Telegram Human Expert Question Management Platform

[![Python](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18-61dafb.svg)](https://react.dev)
[![Telegram](https://img.shields.io/badge/Telegram-aiogram%203-2CA5E0.svg)](https://aiogram.dev)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791.svg)](https://postgresql.org)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED.svg)](https://docker.com)

---
<img width="1528" height="1339" alt="brave_uydbE1gIr5" src="https://github.com/user-attachments/assets/dac2f950-8b1a-48f7-8880-c4880214d156" />

--

## 1. Overview (አጠቃላይ ገለጻ)

ይህ መድረክ በቴሌግራም በኩል ከተጠቃሚዎች የሚላኩ ጥያቄዎችን ተቀብሎ በአምስቱ ዋና ዘርፎች ለተውጣጡ ብቁና የተመሰከረላቸው ባለሙያዎች የሚያስተላልፍ፣ የባለሙያዎችን ምላሽ በጥራትና በግምገማ መርምሮ ለጠያቂው በግል ሚስጥራዊነት የሚያደርስ የተሟላ ሥርዓት ነው።

**ዋና መርህ (Fundamental Principle):**
> **ይህ መድረክ በሰው ባለሙያዎች (Human Experts) ብቻ ምላሽ የሚሰጥበት ነው።**
> ሁሉም የጥያቄ ምደባ፣ የባለሙያ ድልድል፣ ግምገማ እና ምላሽ አሰጣጥ ሙሉ በሙሉ በተፈቀደላቸው የሰው አስተዳዳሪዎችና ባለሙያዎች ብቻ ይከናወናል።

---

## 2. ዋና ዋና ዘርፎች (The Five Departments)

1. **የሥነ-ልቦና ጉዳዮች (Psychology Department)**
   - የአእምሮ ጤና፣ የማማከር አገልግሎት፣ የስሜት ድጋፍ፣ ውጥረት አያያዝ
2. **የቤተክርስቲያንና መንፈሳዊ ጉዳዮች (Church and Spiritual Department)**
   - መጽሐፍ ቅዱሳዊ ጥናቶች፣ ሥነ-መለኮት፣ የቤተክርስቲያን ትምህርት፣ መንፈሳዊ ምሪት
3. **የግንኙነትና ቤተሰብ ጉዳዮች (Relationship and Family Department)**
   - የጋብቻ ምክር፣ የቤተሰብ ግንኙነት፣ የልጆች አስተዳደግ፣ የቤተሰብ ግጭት አፈታት
4. **የሕይወት ምክር (Life Advice Department)**
   - ራስን ማብቃት፣ የሙያ መመሪያ፣ ውሳኔ አሰጣጥ፣ የሕይወት ግቦች
5. **ሌሎች ጉዳዮች (Other Matters Department)**
   - አጠቃላይ ምክክር፣ ወደ ልዩ ዘርፍ የማስተላለፍ አገልግሎት

---

## 3. የቴክኖሎጂ ስብስብ (Technology Stack)

- **Backend API**: Python 3.12+, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2
- **Telegram Bot**: aiogram 3.x (አማርኛ 100% የበይነገጽ ቋንቋ)
- **Database**: PostgreSQL 16 (UUID Primary Keys, UTC timestamps)
- **Background Tasks**: Redis, Celery
- **Web Administration Dashboard**: React 18, TypeScript, Vite, Tailwind CSS (Noto Sans Ethiopic)
- **Security**: Argon2/Bcrypt Password Hashing, JWT Tokens, Department-Scoped RBAC
- **Deployment**: Docker, Docker Compose, Nginx Reverse Proxy

---

## 4. የስርዓት አጀማመር (Quick Start Guide)

### ሀ. ቅድመ-ሁኔታዎች (Prerequisites)
- Docker & Docker Compose
- Ubuntu WSL 2 (for Windows developers)
- Python 3.12+ and Node.js 20+

### ለ. አካባቢን ማዘጋጀት (Environment Setup)
```bash
# Clone the repository and enter directory
cd /home/tsega/projects/expert-question-platform

# Copy the environment template
cp .env.example .env
```

### ሐ. በDocker ማስኬድ (Run with Docker Compose)
```bash
docker compose up -d --build
```

### መ. የአገልግሎት አድራሻዎች (Service URLs)
- **Web Dashboard**: `http://localhost:5173` (ወይም በNginx `http://localhost:8080`)
- **Backend API Docs**: `http://localhost:8001/docs`
- **Telegram Bot**: በአካባቢው በPolling ወይም Webhook ይጀምራል።

---

## 5. የአሠራር ደንብና ሰነዶች (Documentation)
- [PROJECT_PLAN.md](PROJECT_PLAN.md) — የተሟላ የልማት ዕቅድ (Phases 0–10 + Final Milestone)
- [ARCHITECTURE.md](ARCHITECTURE.md) — የስርዓቱ አርክቴክቸርና ንድፍ
- [DECISIONS.md](DECISIONS.md) — የቴክኒክ ውሳኔዎች (ADRs 001–012)
- [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) — የቀጥታ የሥራ ሁኔታ
- [BACKUP_AND_RESTORE.md](BACKUP_AND_RESTORE.md) — የውሂብ ምትኬና መልሶ ማግኛ መመሪያ

---

## 6. የሙከራ ውጤቶች (Test Status)
- **Backend Tests (Pytest)**: 32/32 passing (including Live Telegram Integration, Trilingual Departments, RBAC, Security & Isolation, and `PUT /api/v1/users/me` profile preferences)
- **Telegram Bot Tests (Pytest)**: 6/6 passing (including Trilingual Locales, Keyboards, & User Preferences)
- **Frontend Dashboard Tests (Vitest)**: 13/13 passing (including 5 Trilingual Departments, 23 Specializations across AM, EN, and OM, Trilingual Switching, 100% Key Parity, & English Role Guarantees)
- **Total Automated Tests**: 51/51 passing (100%)
- **Production Build (Vite & TypeScript)**: 0 errors, 274 kB bundle
- **Supported Languages**: Amharic (አማርኛ - Default), English, Afaan Oromoo (with English-only role identifiers: `SUPER_ADMIN`, `SUB_ADMIN`, `DEPARTMENT_HEAD`, `DEPUTY_HEAD`, `EXPERT`, `QUESTION_SENDER`)

---

## 7. ይፋዊ የማሰማሪያ መመሪያ (Production Deployment)

### ሀ. የምርት አካባቢ ዝግጅት (Production Setup)
```bash
# 1. Clone on production server
git clone <repo-url> /opt/expert-question-platform
cd /opt/expert-question-platform

# 2. Copy and configure production environment variables
cp .env.production.example .env.production
nano .env.production # Fill in domain, secrets, and BotFather token

# 3. Start with Production Docker Compose & HTTPS Nginx
docker compose -f docker-compose.prod.yml up -d --build
```

### ለ. የውሂብ ምትኬና መልሶ ማግኛ (Backup & Restore)
```bash
# Automated daily backup (can be scheduled in cron)
./scripts/backup_db.sh

# Restore from latest backup
./scripts/restore_db.sh
```
