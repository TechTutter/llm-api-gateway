from collections.abc import AsyncIterator
from typing import Protocol

from gateway.chat.models import ChatRequest, Chunk


class Provider(Protocol):
    def stream(self, request: ChatRequest) -> AsyncIterator[Chunk]: ...


class UpstreamError(Exception):
    """An upstream refused or failed. Carries its status so M4 can decide
    whether the failure is worth a retry."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(f"upstream returned {status_code}: {message}")
        self.status_code = status_code
