from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.core.config import settings
from backend.app.core.database import init_db
from backend.app.core.logger import logger
from backend.app.api.v1.router import api_v1_router


from backend.app.services.task_queue_service import task_queue_service


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing ASIS 1 Backend services...")
    await init_db()
    await task_queue_service.start()
    yield
    logger.info("Shutting down ASIS 1 Backend services...")
    await task_queue_service.stop()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="ASIS 1 (Adaptive Smart Intelligence System) Core Orchestration API",
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_v1_router)


@app.get("/")
async def root():
    return {
        "system": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs_url": "/docs",
        "api_v1": "/api/v1"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
