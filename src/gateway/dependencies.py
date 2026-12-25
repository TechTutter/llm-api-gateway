from typing import cast

from fastapi import Request

from gateway.provider.registry import Registry


def get_registry(request: Request) -> Registry:
    """Read the registry the lifespan put on the app.

    `app.state` is an untyped bag, so this is the one place where that `Any`
    is acknowledged and narrowed. Everywhere else gets a real `Registry`.
    """
    return cast(Registry, request.app.state.registry)
