from gateway.app import app
from gateway.health.router import router as health_router

app.include_router(health_router)
