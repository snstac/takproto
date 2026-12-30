#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Makefile from https://github.com/soulmachine/delimited-protobuf
#
# Copyright Frank Dai https://github.com/soulmachine
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#

"""A read/write library for length-delimited protobuf messages"""

from typing import BinaryIO, Optional, Type, TypeVar

from google.protobuf.message import DecodeError, Message

from .constants import MAX_PAYLOAD_SIZE

T = TypeVar("T", bound=Message)


def check_size(size: int) -> None:
    if not 0 < size <= MAX_PAYLOAD_SIZE:
        raise ValueError(f"Payload size must be between 1 and {MAX_PAYLOAD_SIZE} bytes")


def _read_varint(stream: BinaryIO, offset: int = 0) -> Optional[int]:
    """Read one canonical TAK length, distinguishing clean EOF from truncation."""
    if offset:
        stream.seek(offset)
    value = 0
    for shift in range(0, 70, 7):
        raw = stream.read(1)
        if not raw:
            if shift == 0:
                return None
            raise ValueError("Truncated length varint")
        byte = raw[0]
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            if shift and not byte:
                raise ValueError("Non-canonical length varint")
            if value >= 1 << 63:
                raise ValueError("Length varint overflow")
            return value
    raise ValueError("Length varint exceeds ten bytes")


def decode(payload: bytes, proto_class_name: Type[T]) -> T:
    """Decode a single bounded protobuf payload."""
    check_size(len(payload))
    msg = proto_class_name()
    try:
        msg.ParseFromString(payload)
    except (DecodeError, UnicodeError) as exc:
        raise ValueError("Invalid protobuf payload") from exc
    return msg


def read(stream: BinaryIO, proto_class_name: Type[T]) -> Optional[T]:
    """Read one delimited message, or None at a clean end of stream."""
    size = _read_varint(stream)
    if size is None:
        return None
    check_size(size)
    payload = stream.read(size)
    if len(payload) != size:
        raise ValueError("Truncated protobuf payload")
    return decode(payload, proto_class_name)


def write(stream: BinaryIO, msg: T) -> None:
    """Write a size-prefixed message without relying on protobuf private APIs."""
    size = msg.ByteSize()
    check_size(size)
    while size >= 0x80:
        stream.write(bytes([(size & 0x7F) | 0x80]))
        size >>= 7
    stream.write(bytes([size]))
    stream.write(msg.SerializeToString())
