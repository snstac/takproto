# Generated from src-protobuf/takcontrol.proto; relative imports and typed mappings.
from typing import ClassVar as _ClassVar
from typing import Optional as _Optional

from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message

DESCRIPTOR: _descriptor.FileDescriptor

class TakControl(_message.Message):
    __slots__ = ("contactUid", "maxProtoVersion", "minProtoVersion")
    MINPROTOVERSION_FIELD_NUMBER: _ClassVar[int]
    MAXPROTOVERSION_FIELD_NUMBER: _ClassVar[int]
    CONTACTUID_FIELD_NUMBER: _ClassVar[int]
    minProtoVersion: int
    maxProtoVersion: int
    contactUid: str
    def __init__(
        self,
        minProtoVersion: _Optional[int] = ...,
        maxProtoVersion: _Optional[int] = ...,
        contactUid: _Optional[str] = ...,
    ) -> None: ...
