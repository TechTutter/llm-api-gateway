from gateway.app import app
from gateway.chat.router import router as openai_router
from gateway.health.router import router as health_router

app.include_router(health_router)
app.include_router(openai_router)
