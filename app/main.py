import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.routes_org import router as org_router
from app.api.v1.routes_admin import router as admin_router
from app.db.client import close_client, get_master_db
from app.services.org_service import OrganizationService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    db = get_master_db()
    service = OrganizationService(db)
    await service.ensure_indexes()
    logger.info("Indexes ensured and application started.")
    yield
    # Shutdown
    await close_client()
    logger.info("Mongo client closed.")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Organization Management Service",
        version="1.0.0",
        description="Multi-tenant org management with per-org collections.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(org_router, prefix="/api/v1")
    app.include_router(admin_router, prefix="/api/v1")

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    return app


app = create_app()

