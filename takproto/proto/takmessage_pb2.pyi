# Generated from src-protobuf/takmessage.proto; relative imports and typed mappings.
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar
from typing import Optional as _Optional
from typing import Union as _Union

from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message

from . import cotevent_pb2 as _cotevent_pb2
from . import takcontrol_pb2 as _takcontrol_pb2

DESCRIPTOR: _descriptor.FileDescriptor

class TakMessage(_message.Message):
    __slots__ = ("cotEvent", "takControl")
    TAKCONTROL_FIELD_NUMBER: _ClassVar[int]
    COTEVENT_FIELD_NUMBER: _ClassVar[int]
    takControl: _takcontrol_pb2.TakControl
    cotEvent: _cotevent_pb2.CotEvent
    def __init__(
        self,
        takControl: _Optional[
            _Union[_takcontrol_pb2.TakControl, _Mapping[str, object]]
        ] = ...,
        cotEvent: _Optional[
            _Union[_cotevent_pb2.CotEvent, _Mapping[str, object]]
        ] = ...,
    ) -> None: ...
