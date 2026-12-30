#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# functions.py from https://github.com/snstac/takproto
#
# Copyright Sensors & Signals LLC https://www.snstac.com
# Copyright 2020 Delta Bravo-15 <deltabravo15ga@gmail.com>
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#

"""TAKProto Functions for manipulating TAK Protocol Version 1 messages."""

import math
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from io import BytesIO
from typing import Optional, Union

from . import delimited_protobuf as dpb
from ._xml import XMLInput, decode_detail, encode_detail, parse_xml
from .constants import (
    DEFAULT_MESH_HEADER,
    DEFAULT_PROTO_HEADER,
    ISO_8601_UTC,
    MAX_PAYLOAD_SIZE,
    W3C_XML_DATETIME,
    TAKProtoVer,
)
from .proto import TakMessage

Frame = Union[bytes, bytearray]
_EPOCH = datetime(1970, 1, 1)
_EVENT_FIELDS = ("type", "access", "qos", "opex", "uid", "how")
_TIME_FIELDS = (("time", "sendTime"), ("start", "startTime"), ("stale", "staleTime"))
_POINT_FIELDS = ("lat", "lon", "hae", "ce", "le")


def parse_proto(msg: Frame) -> TakMessage:
    """Decode exactly one v1 mesh/stream frame or a CoT XML document."""
    if msg.startswith(DEFAULT_MESH_HEADER):
        return parse_mesh(msg)
    if msg.startswith(DEFAULT_PROTO_HEADER):
        return parse_stream(msg)
    dpb.check_size(len(msg))
    if msg.lstrip().startswith((b"<", b"\xef\xbb\xbf")):
        return xml2message(msg)
    raise ValueError("Unrecognized TAK frame header")


def _validate(msg: TakMessage) -> TakMessage:
    if not (msg.HasField("cotEvent") or msg.HasField("takControl")):
        raise ValueError("Expected a TAK event or control message")
    fragment = msg.cotEvent.detail.xmlDetail
    if fragment:
        parse_xml(fragment, fragment=True)
    return msg


def parse_mesh(msg: Frame) -> TakMessage:
    """Parse one datagram with a v1 mesh header."""
    if not msg.startswith(DEFAULT_MESH_HEADER):
        raise ValueError("Invalid v1 mesh header")
    start = len(DEFAULT_MESH_HEADER)
    dpb.check_size(len(msg) - start)
    return _validate(dpb.decode(bytes(msg[start:]), TakMessage))


def parse_stream(msg: Frame) -> TakMessage:
    """Parse one complete, length-delimited v1 stream frame."""
    if not msg.startswith(DEFAULT_PROTO_HEADER):
        raise ValueError("Invalid stream header")
    if len(msg) > MAX_PAYLOAD_SIZE + 11:  # magic byte and at most ten varint bytes
        raise ValueError("Stream frame too large")
    stream = BytesIO(msg[1:])
    message = dpb.read(stream, TakMessage)
    if message is None:
        raise ValueError("Missing stream length")
    if stream.read(1):
        raise ValueError("Trailing bytes after stream frame")
    return _validate(message)


def format_time(time: str) -> int:
    """Convert UTC CoT time to integer milliseconds, truncating sub-ms digits."""
    pattern = W3C_XML_DATETIME if "." in time else ISO_8601_UTC
    timestamp = datetime.strptime(time, pattern)
    return (timestamp - _EPOCH) // timedelta(milliseconds=1)


def _xml_time(milliseconds: int) -> str:
    try:
        timestamp = _EPOCH + timedelta(milliseconds=milliseconds)
    except OverflowError as exc:
        raise ValueError("CoT timestamp out of range") from exc
    return timestamp.isoformat(timespec="milliseconds") + "Z"


def xml2message(xml: XMLInput) -> TakMessage:
    """Convert CoT XML to a v1 message, retaining unsupported detail as XML."""
    event = parse_xml(xml)
    if event.tag != "event":
        raise ValueError("Expected a CoT event")
    msg = TakMessage()
    cot = msg.cotEvent
    cot.SetInParent()
    for key in _EVENT_FIELDS:
        if key in event.attrib:
            setattr(cot, key, event.attrib[key])
    if cot.uid.startswith("GeoChat."):
        msg.takControl.contactUid = cot.uid.split(".", 2)[1]
    for key, field in _TIME_FIELDS:
        if key in event.attrib:
            setattr(cot, field, format_time(event.attrib[key]))

    point = event.find("point")
    if point is not None:
        for key in _POINT_FIELDS:
            if key in point.attrib:
                value = float(point.attrib[key])
                if not math.isfinite(value):
                    raise ValueError(f"Non-finite CoT point {key}")
                setattr(cot, key, value)

    details = event.findall("detail")
    if len(details) > 1:
        raise ValueError("Expected at most one CoT detail container")
    if details:
        encode_detail(details[0], cot.detail)
    return msg


def msg2xml(msg: TakMessage) -> str:
    """Render a CoT event, merging its structured fields and opaque XML."""
    if not msg.HasField("cotEvent"):
        raise ValueError("Control-only message has no CoT event")
    cot = msg.cotEvent
    event = ET.Element("event", version="2.0")
    for key in _EVENT_FIELDS:
        value = getattr(cot, key)
        if value:
            event.set(key, value)
    for key, field in _TIME_FIELDS:
        event.set(key, _xml_time(getattr(cot, field)))
    point = ET.SubElement(event, "point")
    for key in _POINT_FIELDS:
        coordinate = getattr(cot, key)
        if not math.isfinite(coordinate):
            raise ValueError(f"Non-finite CoT point {key}")
        point.set(key, str(coordinate))
    if cot.HasField("detail"):
        event.append(decode_detail(cot.detail))
    xml = ET.tostring(event, encoding="unicode")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", xml):
        raise ValueError("Invalid XML character in protobuf message")
    dpb.check_size(len(xml.encode("utf-8")))
    return xml


def proto2xml(msg: Frame) -> str:
    """Convert a v1 mesh or stream frame to CoT XML."""
    return msg2xml(parse_proto(msg))


def xml2proto(xml: XMLInput, protover: Optional[TAKProtoVer] = None) -> bytearray:
    """Convert CoT XML to a framed v1 protobuf."""
    return msg2proto(xml2message(xml), protover)


def msg2proto(msg: TakMessage, protover: Optional[TAKProtoVer] = None) -> bytearray:
    """Frame a v1 message, using mesh by default."""
    if protover is None or protover == TAKProtoVer.MESH:
        dpb.check_size(msg.ByteSize())
        return DEFAULT_MESH_HEADER + msg.SerializeToString()
    if protover == TAKProtoVer.STREAM:
        stream = BytesIO()
        dpb.write(stream, msg)
        return DEFAULT_PROTO_HEADER + stream.getvalue()
    raise ValueError(f"Unsupported TAKProtoVer: {protover}")
