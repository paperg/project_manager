from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes.audit_logs import router as audit_logs_router
from app.api.routes.auth import router as auth_router
from app.api.routes.projects import router as project_router
from app.api.routes.tasks import router as task_router
from app.api.routes.workload import router as workload_router
from app.core.config import settings
from app.core.security import get_password_hash
from app.db.mongodb import close_mongo_connection, connect_to_mongo, get_database
from app.middleware.http_audit import audit_http_middleware


@asynccontextmanager
async def lifespan(_: FastAPI):
    await connect_to_mongo()
    db = get_database()

    # Optional bootstrap: create default admin only if missing (no auto-created member accounts).
    admin = await db.users.find_one({"username": "admin"})
    if not admin:
        await db.users.insert_one(
            {
                "_id": "u_admin",
                "username": "admin",
                "full_name": "System Admin",
                "role": "admin",
                "hashed_password": get_password_hash("admin123"),
                "total_score": 0,
            }
        )

    await db.users.create_index("username", unique=True)
    await db.tasks.create_index("owner_id")
    await db.tasks.create_index("project_id")
    await db.tasks.create_index("status")
    await db.tasks.create_index("priority")
    await db.tasks.create_index("parent_task_id")
    await db.audit_logs.create_index("created_at")
    try:
        yield
    finally:
        await close_mongo_connection()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.middleware("http")(audit_http_middleware)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(project_router, prefix="/api/v1")
app.include_router(task_router, prefix="/api/v1")
app.include_router(workload_router, prefix="/api/v1")
app.include_router(audit_logs_router, prefix="/api/v1")

STATIC_DIST_DIR = Path(__file__).resolve().parents[1] / "static"
STATIC_INDEX_FILE = STATIC_DIST_DIR / "index.html"

if STATIC_DIST_DIR.exists():
    assets_dir = STATIC_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/", include_in_schema=False)
    async def frontend_index():
        return FileResponse(STATIC_INDEX_FILE)

    @app.get("/{full_path:path}", include_in_schema=False)
    async def frontend_spa_fallback(full_path: str):
        if full_path.startswith("api/") or full_path == "health":
            raise HTTPException(status_code=404, detail="Not Found")

        target_path = STATIC_DIST_DIR / full_path
        if target_path.is_file():
            return FileResponse(target_path)

        return FileResponse(STATIC_INDEX_FILE)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
