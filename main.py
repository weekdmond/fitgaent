from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

from routers.select import router as select_router
from routers.sessions import router as sessions_router
from routers.skills import router as skills_router
from routers.works import router as works_router
from routers.analytics import router as analytics_router
from routers.pool import router as pool_router
from routers.jobs import router as jobs_router

app = FastAPI(title="FitAgent")
app.mount("/static", StaticFiles(directory="static"), name="static")
app.include_router(select_router)
app.include_router(sessions_router)
app.include_router(skills_router)
app.include_router(works_router)
app.include_router(analytics_router)
app.include_router(pool_router)
app.include_router(jobs_router)


@app.get("/")
async def root():
    return FileResponse("static/index.html")


@app.get("/health")
async def health():
    return {"status": "ok"}


import os as _os

@app.get("/{full_path:path}")
async def spa_fallback(full_path: str):
    """Serve React SPA for all non-API routes."""
    dist_index = "static/dist/index.html"
    if _os.path.exists(dist_index):
        return FileResponse(dist_index)
    return FileResponse("static/index.html")
