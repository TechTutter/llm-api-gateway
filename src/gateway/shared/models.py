from pydantic import BaseModel

from gateway import __version__


class VersionedModel(BaseModel):
    version: str = __version__
