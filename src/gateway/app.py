from fastapi import FastAPI

from gateway import __version__
from gateway.config import Environment, get_config

config = get_config()

app = FastAPI(
    title="llm-api-gateway",
    version=__version__,
    debug=config.environment is Environment.DEV,
)
