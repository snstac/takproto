# Generated from src-protobuf/precisionlocation.proto; relative imports and typed mappings.
from typing import ClassVar as _ClassVar
from typing import Optional as _Optional

from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message

DESCRIPTOR: _descriptor.FileDescriptor

class PrecisionLocation(_message.Message):
    __slots__ = ("altsrc", "geopointsrc")
    GEOPOINTSRC_FIELD_NUMBER: _ClassVar[int]
    ALTSRC_FIELD_NUMBER: _ClassVar[int]
    geopointsrc: str
    altsrc: str
    def __init__(
        self, geopointsrc: _Optional[str] = ..., altsrc: _Optional[str] = ...
    ) -> None: ...
