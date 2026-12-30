# Generated from src-protobuf/contact.proto; relative imports and typed mappings.
from typing import ClassVar as _ClassVar
from typing import Optional as _Optional

from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message

DESCRIPTOR: _descriptor.FileDescriptor

class Contact(_message.Message):
    __slots__ = ("callsign", "endpoint")
    ENDPOINT_FIELD_NUMBER: _ClassVar[int]
    CALLSIGN_FIELD_NUMBER: _ClassVar[int]
    endpoint: str
    callsign: str
    def __init__(
        self, endpoint: _Optional[str] = ..., callsign: _Optional[str] = ...
    ) -> None: ...
