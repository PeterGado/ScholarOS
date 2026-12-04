from fastapi import APIRouter

from app.api.routes import ai_usage, health
from app.auth import routes as auth_routes
from app.modules.agent.interface import routes as agent_routes
from app.modules.chapter.interface import routes as chapter_routes
from app.modules.document.interface import routes as document_routes
from app.modules.guide.interface import routes as guide_routes
from app.modules.knowledge.interface import routes as knowledge_routes
from app.modules.writing.interface import routes as writing_routes

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(ai_usage.router)
api_router.include_router(auth_routes.router)
api_router.include_router(agent_routes.router)
api_router.include_router(document_routes.router)
api_router.include_router(guide_routes.router)
api_router.include_router(chapter_routes.router)
api_router.include_router(knowledge_routes.router)
api_router.include_router(writing_routes.router)
