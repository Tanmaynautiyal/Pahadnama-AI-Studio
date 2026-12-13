"""API router registry — all route modules included here, once."""
from fastapi import APIRouter

from app.api.routes import ai, analytics, auth, health, production, public, resources, users, workflow

api_router = APIRouter()
api_router.include_router(analytics.router)
api_router.include_router(public.public_router)
api_router.include_router(public.journal_router)
api_router.include_router(workflow.router)
api_router.include_router(production.router)
api_router.include_router(ai.router)
api_router.include_router(auth.router)
api_router.include_router(health.router)
api_router.include_router(users.router)
api_router.include_router(resources.resources_router)
