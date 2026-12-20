"""Application entry point."""

import mimetypes
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import customers, health, orders

STATIC_DIRECTORY = Path(__file__).resolve().parent / "static"

# Windows can be configured with another type for .js files, and browsers would not run them.
mimetypes.add_type("text/javascript", ".js")

app = FastAPI(title="ServiHome FSM")
app.include_router(health.router)
app.include_router(customers.router)
app.include_router(orders.router)
app.mount("/static", StaticFiles(directory=STATIC_DIRECTORY), name="static")


@app.get("/", include_in_schema=False)
def get_web_interface() -> FileResponse:
    """Serve the administrative web interface."""
    return FileResponse(STATIC_DIRECTORY / "index.html")
