"""Application entry point."""

from fastapi import FastAPI

from app.api import customers, health

app = FastAPI(title="ServiHome FSM")
app.include_router(health.router)
app.include_router(customers.router)
