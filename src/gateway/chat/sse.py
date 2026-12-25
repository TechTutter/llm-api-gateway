"""Server-Sent Events framing"""

from pydantic import BaseModel

MEDIA_TYPE = "text/event-stream"
HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
DONE = "data: [DONE]\n\n"


def event(payload: BaseModel) -> str:
    """Frame a model as one SSE event.

    The blank line is the record separator: drop it and the client waits
    forever for an event that already arrived.
    """
    return f"data: {payload.model_dump_json()}\n\n"
