from collections.abc import AsyncIterator
from typing import Protocol

from gateway.chat.models import ChatRequest, Chunk


class Provider(Protocol):
    def stream(self, request: ChatRequest) -> AsyncIterator[Chunk]: ...
