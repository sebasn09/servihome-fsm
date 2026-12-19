"""Application entry point."""

from fastapi import FastAPI

from app.api import health

app = FastAPI(title="ServiHome FSM")
app.include_router(health.router)
