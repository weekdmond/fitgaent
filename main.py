from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

from routers.select import router as select_router
from routers.sessions import router as sessions_router

app = FastAPI(title="FitAgent")
app.mount("/static", StaticFiles(directory="static"), name="static")
app.include_router(select_router)
app.include_router(sessions_router)


@app.get("/")
async def root():
    return FileResponse("static/index.html")


@app.get("/health")
async def health():
    return {"status": "ok"}
