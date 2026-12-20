"""Application entry point."""

from fastapi import FastAPI

from app.api import customers, health, orders

app = FastAPI(title="ServiHome FSM")
app.include_router(health.router)
app.include_router(customers.router)
app.include_router(orders.router)
