from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from gateway import __version__
from gateway.chat.openai_schema import ErrorBody, ErrorResponse
from gateway.config import Environment, get_config
from gateway.provider.registry import Registry, UnknownModelError, load_models_file

config = get_config()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.registry = Registry(load_models_file(config.models_file))
    yield


app = FastAPI(
    title="llm-api-gateway",
    version=__version__,
    debug=config.environment is Environment.DEV,
    lifespan=lifespan,
)


@app.exception_handler(UnknownModelError)
async def handle_unknown_model(_: Request, exception: Exception) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorBody(
            message=str(exception),
            type="invalid_request_error",
            code="model_not_found",
        )
    )
    return JSONResponse(status_code=404, content=body.model_dump())
