from fastapi import APIRouter
from backend.app.api.v1.health import router as health_router
from backend.app.api.v1.assistant import router as assistant_router
from backend.app.api.v1.tasks import router as tasks_router
from backend.app.api.v1.conversations import router as conversations_router
from backend.app.api.v1.workflows import router as workflows_router
from backend.app.api.v1.system import router as system_router

api_v1_router = APIRouter(prefix="/api/v1")

api_v1_router.include_router(health_router)
api_v1_router.include_router(assistant_router)
api_v1_router.include_router(tasks_router)
api_v1_router.include_router(conversations_router)
api_v1_router.include_router(workflows_router)
api_v1_router.include_router(system_router)
