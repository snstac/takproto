"""Interoperability cases for the v1 Detail sender and receiver rules."""

import xml.etree.ElementTree as ET

import pytest

import takproto
from takproto import TAKProtoVer
from takproto.proto import TakMessage

EVENT = """<event version="2.0" type="a-f-G" uid="test-1" how="m-g"
    access="U" opex="exercise" qos="7-r-c"
    time="2024-01-01T00:00:00.001Z" start="2024-01-01T00:00:00Z"
    stale="2024-01-01T00:02:00.123456Z">
    <point lat="0" lon="-77.001" hae="999999" ce="3.25" le="1"/>
    <detail>{}</detail></event>"""

STRUCTURED = """
    <contact callsign="A &amp; B" endpoint="*:4242:tcp"/>
    <__group name="Yellow" role="HQ"/>
    <precisionlocation geopointsrc="GPS" altsrc="DTED"/>
    <status battery="0"/>
    <takv platform="WinTAK-CIV" device="PC" os="Windows" version="1.10"/>
    <track speed="0" course="0"/>
"""


@pytest.mark.parametrize("mode", [TAKProtoVer.MESH, TAKProtoVer.STREAM])
def test_structured_round_trip(mode: TAKProtoVer) -> None:
    frame = takproto.xml2proto(EVENT.format(STRUCTURED), mode)
    message = takproto.parse_proto(bytes(frame))
    cot = message.cotEvent
    assert (cot.type, cot.uid, cot.how) == ("a-f-G", "test-1", "m-g")
    assert (cot.access, cot.opex, cot.qos) == ("U", "exercise", "7-r-c")
    assert cot.sendTime == 1704067200001
    assert cot.startTime == cot.sendTime - 1
    assert cot.staleTime == cot.startTime + 120123
    assert (cot.lat, cot.lon, cot.hae, cot.ce, cot.le) == (0, -77.001, 999999, 3.25, 1)
    detail = cot.detail
    assert not detail.xmlDetail
    assert detail.contact.callsign == "A & B"
    assert detail.contact.endpoint == "*:4242:tcp"
    assert (detail.group.name, detail.group.role) == ("Yellow", "HQ")
    assert detail.precisionLocation.geopointsrc == "GPS"
    assert detail.precisionLocation.altsrc == "DTED"
    assert detail.takv.platform == "WinTAK-CIV"
    assert detail.HasField("status") and detail.status.battery == 0
    assert detail.HasField("track") and detail.track.speed == detail.track.course == 0

    xml = takproto.proto2xml(frame)
    root = ET.fromstring(xml)
    assert root.get("stale") == "2024-01-01T00:02:00.123Z"
    assert root.find("detail/__group") is not None
    assert root.find("detail/precisionlocation") is not None
    assert takproto.xml2message(xml) == message
    assert takproto.xml2proto(xml, mode) == frame


@pytest.mark.parametrize("mode", [TAKProtoVer.MESH, TAKProtoVer.STREAM])
def test_client_extensions(mode: TAKProtoVer) -> None:
    xml = EVENT.format("""
        <uid Droid="Station"/>
        <contact callsign="Station"/>
        <__serverdestination destinations="alpha;beta"/>
        <link uid="one" relation="p-p"/><link uid="two" relation="p-p"/>
        <remarks>First line &amp; café
Second line</remarks>
        <x:contact x:id="42"><x:child>snow 雪</x:child></x:contact>
        <__archive/><marti><dest callsign="HQ"/></marti>
        <track course="72.25" speed="5.5"/>
    """).replace("<event ", '<event xmlns:x="urn:client" ')
    frame = takproto.xml2proto(xml.encode(), mode)
    msg = takproto.parse_proto(frame)
    detail = msg.cotEvent.detail
    assert detail.contact.callsign == "Station"
    assert (detail.track.course, detail.track.speed) == (72.25, 5.5)
    assert "<detail" not in detail.xmlDetail and "<?xml" not in detail.xmlDetail
    assert "<contact " not in detail.xmlDetail and "<track " not in detail.xmlDetail
    result = ET.fromstring(takproto.msg2xml(msg)).find("detail")
    assert result is not None
    assert [e.get("uid") for e in result.findall("link")] == ["one", "two"]
    assert result.findtext("remarks") == "First line & café\nSecond line"
    assert result.find("uid[@Droid='Station']") is not None
    assert result.find("__serverdestination[@destinations='alpha;beta']") is not None
    assert result.find("marti/dest[@callsign='HQ']") is not None
    assert result.find("__archive") is not None
    assert result.findtext("{urn:client}contact/{urn:client}child") == "snow 雪"
    assert result.find("{urn:client}contact[@{urn:client}id='42']") is not None
    assert len(result.findall("contact")) == 1
    assert result.find("contact[@endpoint]") is None
    assert takproto.xml2message(takproto.proto2xml(frame)) == msg


@pytest.mark.parametrize(
    ("field", "fragment"),
    [
        ("contact", '<contact callsign="A" phone="123"/>'),
        ("contact", '<contact endpoint="tcp"/>'),
        ("contact", '<contact callsign="A"/><other/><contact callsign="B"/>'),
        ("contact", '<contact callsign="A"><extra/></contact>'),
        ("group", '<__group name="Red" role="HQ">custom</__group>'),
        ("precisionLocation", '<precisionlocation geopointsrc="GPS"/>'),
        ("takv", '<takv device="Phone" platform="ATAK"/>'),
        ("status", '<status battery="42" readiness="true"/>'),
        ("status", '<status battery="-1"/>'),
        ("status", '<status battery="4294967296"/>'),
        ("status", '<status battery="unknown"/>'),
        ("track", '<track speed="2" course="unknown"/>'),
        ("track", '<track speed="NaN" course="0"/>'),
        ("track", '<track speed="0" course="inf"/>'),
        ("track", '<track speed="0" course="0"/><track speed="1"/>'),
        ("contact", 'prefix &amp; <contact callsign="A"/> suffix'),
    ],
)
def test_whole_element_fallback(field: str, fragment: str) -> None:
    msg = takproto.xml2message(EVENT.format(fragment))
    assert not msg.cotEvent.detail.HasField(field)
    actual = ET.fromstring(takproto.msg2xml(msg)).find("detail")
    expected = ET.fromstring(f"<detail>{fragment}</detail>")
    assert actual is not None
    assert ET.tostring(actual) == ET.tostring(expected)


def test_opaque_xml_wins_on_receive_without_mutating_message() -> None:
    msg = TakMessage()
    detail = msg.cotEvent.detail
    detail.xmlDetail = '<contact callsign="XML" extra="1"/><__group name="Blue"/>'
    detail.contact.callsign = "structured"
    detail.group.name = "Red"
    detail.status.battery = 87
    frame = takproto.msg2proto(msg)
    root = ET.fromstring(takproto.proto2xml(frame))
    assert [c.attrib for c in root.findall("detail/contact")] == [
        {"callsign": "XML", "extra": "1"}
    ]
    assert [g.attrib for g in root.findall("detail/__group")] == [{"name": "Blue"}]
    assert root.find("detail/status[@battery='87']") is not None
    assert takproto.parse_proto(frame) == msg


def test_multiline_geochat_does_not_duplicate_contact() -> None:
    xml = EVENT.replace("test-1", "GeoChat.sender.room.id").format("""
        <__chat chatroom="room"><chatgrp uid0="sender"/></__chat>
        <contact callsign="Sender"/>
        <remarks>Hello
world</remarks>
    """)
    msg = takproto.xml2message(xml)
    assert msg.takControl.contactUid == "sender"
    assert msg.cotEvent.detail.contact.callsign == "Sender"
    assert "<contact" not in msg.cotEvent.detail.xmlDetail
    root = ET.fromstring(takproto.msg2xml(msg))
    assert root.find("detail/__chat/chatgrp[@uid0='sender']") is not None
    assert root.findtext("detail/remarks") == "Hello\nworld"
    assert len(root.findall("detail/contact")) == 1


@pytest.mark.parametrize("body", ["", "<detail/>", "<detail>  </detail>"])
def test_no_detail_data(body: str) -> None:
    msg = takproto.xml2message(f'<event uid="x">{body}</event>')
    assert not msg.cotEvent.HasField("detail")
    assert ET.fromstring(takproto.msg2xml(msg)).find("detail") is None
