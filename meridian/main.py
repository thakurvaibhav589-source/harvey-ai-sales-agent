"""Meridian's independent user-facing web application."""
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
load_dotenv()
from meridian import db
from meridian.api import router

WEB=Path(__file__).resolve().parent/"web"

@asynccontextmanager
async def lifespan(_app):
    db.initialize()
    configured=db.row("SELECT value FROM settings WHERE key='model'")
    if configured:
        from meridian import inference
        inference.MODEL=configured["value"]
    # Keep the upstream discovery schema in its own adjacent database because
    # its prospect table differs from Meridian's product-scoped prospects.
    from sellbird.state import StateManager
    await StateManager(db_path=str(db.discovery_db_path())).init_db()
    yield

app=FastAPI(title="Meridian Sales Intelligence",description="Local-first multi-product sales intelligence",version="0.1.0",docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
app.include_router(router)
app.mount("/assets",StaticFiles(directory=WEB),name="meridian-assets")

@app.get("/",include_in_schema=False)
def dashboard():return FileResponse(WEB/"index.html",media_type="text/html")

@app.get("/health",include_in_schema=False)
def health():return {"status":"healthy","application":"Meridian"}
