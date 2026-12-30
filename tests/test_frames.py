"""Offline frame boundaries, decoding failures and XML input policy."""

from io import BytesIO

import pytest

import takproto
from takproto import MAX_PAYLOAD_SIZE, TAKProtoVer
from takproto import delimited_protobuf as dpb
from takproto.proto import TakMessage

MESH = b"\xbf\x01\xbf"
STREAM = b"\xbf"
CONTROL = b"\x0a\x02\x08\x01"  # takControl.minProtoVersion = 1


def test_control_only_wire_vectors() -> None:
    mesh = MESH + CONTROL
    stream = STREAM + b"\x04" + CONTROL
    msg = takproto.parse_mesh(mesh)
    assert msg.takControl.minProtoVersion == 1
    assert not msg.HasField("cotEvent")
    assert takproto.parse_stream(stream) == msg
    assert takproto.parse_proto(bytearray(stream)) == msg
    assert takproto.msg2proto(msg) == mesh
    assert takproto.msg2proto(msg, TAKProtoVer.STREAM) == stream
    with pytest.raises(ValueError, match="Control-only"):
        takproto.msg2xml(msg)
    with pytest.raises(ValueError, match="Unsupported"):
        takproto.msg2proto(msg, TAKProtoVer.XML)


@pytest.mark.parametrize(
    "frame",
    [
        b"",
        b"unknown",
        STREAM,
        STREAM + b"\x00",
        STREAM + b"\x01",
        STREAM + b"\x80",
        STREAM + b"\x84\x00" + CONTROL,
        STREAM + b"\x80" * 10,
        STREAM + b"\xff" * 9 + b"\x02",
        STREAM + b"\x03" + CONTROL,
        STREAM + b"\x05" + CONTROL,
        STREAM + b"\x04" + CONTROL + b"\x00",
        STREAM + b"\x01\xff",
        MESH,
        MESH + b"\x12\x05\x00",
        MESH + b"\x12\x03\x2a\x01\xff",  # malformed UTF-8 in uid
        MESH + b"\x18\x01",  # no recognized v1 message field
        b"\xbf\x02\xbf" + CONTROL,
    ],
)
def test_bad_frames_raise_value_error(frame: bytes) -> None:
    with pytest.raises(ValueError):
        takproto.parse_proto(frame)


def test_direct_parsers_check_headers() -> None:
    for frame in (b"", b"\x00\x01\xbf" + CONTROL, b"\xbf\x02\xbf" + CONTROL):
        with pytest.raises(ValueError):
            takproto.parse_mesh(frame)
    for frame in (b"", b"\x00\x04" + CONTROL, MESH + CONTROL):
        with pytest.raises(ValueError):
            takproto.parse_stream(frame)


def test_delimited_reader_distinguishes_eof_and_short_read() -> None:
    stream = BytesIO()
    first = takproto.parse_mesh(MESH + CONTROL)
    second = TakMessage()
    second.cotEvent.uid = "a" * 200
    dpb.write(stream, first)
    dpb.write(stream, second)
    stream.seek(0)
    assert dpb.read(stream, TakMessage) == first
    assert dpb.read(stream, TakMessage) == second
    assert dpb.read(stream, TakMessage) is None
    with pytest.raises(ValueError, match="Truncated"):
        dpb.read(BytesIO(b"\x05" + CONTROL), TakMessage)


def test_oversize_length_rejected_before_body_read() -> None:
    stream = BytesIO(b"\x81\x80\x40" + CONTROL)  # 1 MiB + 1
    with pytest.raises(ValueError, match="size"):
        dpb.read(stream, TakMessage)
    assert stream.tell() == 3


@pytest.mark.parametrize("mode", [TAKProtoVer.MESH, TAKProtoVer.STREAM])
def test_payload_limit(mode: TAKProtoVer) -> None:
    message = TakMessage()
    # Two field tags plus two three-byte lengths at the 1 MiB boundary.
    message.cotEvent.uid = "x" * (MAX_PAYLOAD_SIZE - 8)
    assert message.ByteSize() == MAX_PAYLOAD_SIZE
    frame = takproto.msg2proto(message, mode)
    assert takproto.parse_proto(frame) == message
    message.cotEvent.uid += "x"
    with pytest.raises(ValueError, match="size"):
        takproto.msg2proto(message, mode)
    with pytest.raises(ValueError):
        takproto.parse_proto(frame + b"x" * 12)


@pytest.mark.parametrize(
    "xml",
    [
        b"<event/>",
        b" \n<event/>",
        b"\xef\xbb\xbf<event/>",
        b'<?xml version="1.0" encoding="UTF-8"?><event/>',
    ],
)
def test_mixed_mode_xml(xml: bytes) -> None:
    assert takproto.parse_proto(bytearray(xml)).HasField("cotEvent")


@pytest.mark.parametrize(
    "xml",
    [
        "<event>",
        "<not-an-event/>",
        "<event><detail/><detail/></event>",
        "<!DOCTYPE event><event/>",
        '<!DOCTYPE event [<!ENTITY x "test">]><event uid="&x;"/>',
        '<?xml version="1.0" encoding="unknown-encoding"?><event/>',
        '<event time="not-a-time"/>',
        '<event><point lat="NaN"/></event>',
        '<event><point lon="bad"/></event>',
        "<event>" + "<x>" * 128 + "</x>" * 128 + "</event>",
    ],
)
def test_invalid_or_unsafe_xml(xml: str) -> None:
    with pytest.raises(ValueError):
        takproto.xml2proto(xml)
    with pytest.raises(ValueError):
        takproto.parse_proto(xml.encode())


def test_xml_limit_counts_utf8_bytes() -> None:
    xml = "<event>" + "é" * (MAX_PAYLOAD_SIZE // 2) + "</event>"
    with pytest.raises(ValueError, match="size"):
        takproto.xml2message(xml)


@pytest.mark.parametrize("fragment", ["<broken>", "</detail><event/>", "<!DOCTYPE x>"])
def test_invalid_embedded_xml(fragment: str) -> None:
    msg = TakMessage()
    msg.cotEvent.detail.xmlDetail = fragment
    with pytest.raises(ValueError):
        takproto.parse_proto(MESH + msg.SerializeToString())
    with pytest.raises(ValueError):
        takproto.msg2xml(msg)


def test_unrepresentable_protobuf_values() -> None:
    msg = TakMessage()
    msg.cotEvent.lat = float("inf")
    with pytest.raises(ValueError, match="point"):
        takproto.msg2xml(msg)
    msg.cotEvent.lat = 0
    msg.cotEvent.detail.track.speed = float("nan")
    with pytest.raises(ValueError, match="track"):
        takproto.msg2xml(msg)
    msg.cotEvent.ClearField("detail")
    msg.cotEvent.sendTime = 2**64 - 1
    with pytest.raises(ValueError, match="timestamp"):
        takproto.msg2xml(msg)
    msg.cotEvent.sendTime = 0
    msg.cotEvent.uid = "invalid\x00uid"
    with pytest.raises(ValueError, match="character"):
        takproto.msg2xml(msg)
