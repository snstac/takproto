"""Bounded XML parsing and the whole-element mapping in src-protobuf/detail.proto."""

import math
import xml.etree.ElementTree as ET
from collections import Counter
from io import BytesIO
from typing import Optional, Union
from xml.sax.saxutils import escape

from defusedxml import ElementTree as safe_et
from defusedxml.common import DefusedXmlException

from .delimited_protobuf import check_size
from .proto.detail_pb2 import Detail

XMLInput = Union[str, bytes, bytearray]

# XML tag -> (protobuf field, XML attributes). Only endpoint is optional.
_FIELDS = {
    "contact": ("contact", ("callsign", "endpoint")),
    "__group": ("group", ("name", "role")),
    "precisionlocation": ("precisionLocation", ("geopointsrc", "altsrc")),
    "status": ("status", ("battery",)),
    "takv": ("takv", ("device", "platform", "os", "version")),
    "track": ("track", ("speed", "course")),
}


def parse_xml(xml: XMLInput, *, fragment: bool = False) -> ET.Element:
    """Stop excessive nesting before ElementTree's recursive serialization."""
    check_size(len(xml))
    data = xml.encode("utf-8") if isinstance(xml, str) else bytes(xml)
    check_size(len(data))
    # xmlDetail holds siblings, not a document. Count the enclosing event
    # toward nesting depth but do not charge synthetic tags to the byte limit.
    if fragment:
        data = b"<detail>" + data + b"</detail>"
    depth = 1 if fragment else 0
    root: Optional[ET.Element] = None
    try:
        parser = safe_et.iterparse(BytesIO(data), ("start", "end"), forbid_dtd=True)
        for action, element in parser:
            if root is None:
                root = element
            depth += 1 if action == "start" else -1
            if depth > 128:
                raise ValueError("XML nesting exceeds 128 levels")
    except (ET.ParseError, DefusedXmlException, LookupError) as exc:
        raise ValueError("Invalid or forbidden CoT XML") from exc
    if root is None:
        raise ValueError("Missing XML root")
    return root


def _promote(child: ET.Element, detail: Detail) -> bool:
    """Only write a sub-message if it can represent the entire child."""
    if child.tag not in _FIELDS or len(child) or child.text:
        return False
    field, attrs = _FIELDS[child.tag]
    if child.attrib.keys() - set(attrs):
        return False
    if any(not child.get(key) for key in attrs if key != "endpoint"):
        return False

    if field == "status":
        raw = child.attrib["battery"]
        if not raw.isdecimal() or len(raw) > 10 or int(raw) >= 1 << 32:
            return False
        detail.status.battery = int(raw)
    elif field == "track":
        try:
            speed = float(child.attrib["speed"])
            course = float(child.attrib["course"])
        except ValueError:
            return False
        if not (math.isfinite(speed) and math.isfinite(course)):
            return False
        detail.track.speed = speed
        detail.track.course = course
    else:
        target = getattr(detail, field)
        for key, value in child.attrib.items():
            setattr(target, key, value)
    return True


def encode_detail(source: ET.Element, detail: Detail) -> None:
    """Keep repeated, extended and unmappable elements in their original order."""
    counts = Counter(child.tag for child in source)
    # Moving an element out of mixed content would detach it from its text.
    mixed = bool((source.text or "").strip()) or any(
        (child.tail or "").strip() for child in source
    )
    parts = [escape(source.text or "")] if mixed else []
    size = len(parts[0].encode("utf-8")) if parts else 0
    for child in source:
        if not mixed:
            if counts[child.tag] == 1 and _promote(child, detail):
                continue
            child.tail = None  # indentation between siblings
        # Serialize children separately so inherited namespace declarations survive.
        fragment = ET.tostring(child, encoding="unicode")
        size += len(fragment.encode("utf-8"))
        check_size(size)
        parts.append(fragment)
    if parts:
        check_size(size)
        detail.xmlDetail = "".join(parts)


def decode_detail(detail: Detail) -> ET.Element:
    """An existing XML child takes precedence over the same structured field."""
    root = (
        parse_xml(detail.xmlDetail, fragment=True)
        if detail.xmlDetail
        else ET.Element("detail")
    )
    existing = {child.tag for child in root}
    for tag, (field, attrs) in _FIELDS.items():
        if tag in existing or not detail.HasField(field):
            continue
        submessage = getattr(detail, field)
        child = ET.SubElement(root, tag)
        for key in attrs:
            value = getattr(submessage, key)
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError(f"Non-finite CoT {tag} {key}")
            if key != "endpoint" or value:
                child.set(key, str(value))
    return root
