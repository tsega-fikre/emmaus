from fastapi import APIRouter
from app.api.v1.endpoints import (
    auth,
    users,
    user_permanent_deletion,
    departments,
    questions,
    assignments,
    answers,
    reviews,
    analytics,
    audit,
    publications,
    bot_management,
    consent,
    telegram_webhook,
)

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["ማረጋገጫ (Auth)"])
api_router.include_router(users.router, prefix="/users", tags=["ተጠቃሚዎችና ባለሙያዎች (Users & Experts)"])
api_router.include_router(user_permanent_deletion.router, prefix="/users", tags=["ተጠቃሚዎችና ባለሙያዎች (Users & Experts)"])
api_router.include_router(departments.router, prefix="/departments", tags=["ዘርፎች (Departments)"])
api_router.include_router(questions.router, prefix="/questions", tags=["ጥያቄዎች (Questions)"])
api_router.include_router(assignments.router, prefix="/assignments", tags=["የባለሙያ ድልድል (Assignments)"])
api_router.include_router(answers.router, prefix="/answers", tags=["ምላሾች (Answers)"])
api_router.include_router(reviews.router, prefix="/reviews", tags=["ግምገማዎች (Reviews)"])
api_router.include_router(publications.router, prefix="/publications", tags=["ህትመት (Publications)"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["ስታቲስቲክስ (Analytics)"])
api_router.include_router(audit.router, prefix="/audit", tags=["የደህንነት ታሪክ (Audit)"])
api_router.include_router(bot_management.router, prefix="/bot-management", tags=["የቴሌግራም ቦት አስተዳደር (Telegram Bot Management)"])
api_router.include_router(consent.router, prefix="/consent", tags=["ፈቃድ (Consent)"])
api_router.include_router(telegram_webhook.router, prefix="/telegram", tags=["Telegram Webhook"])

