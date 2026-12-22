"""
NoTrace Files - Metadata Inspection Engine (pure Python readers)
Inspects and extracts metadata across all major file formats with privacy risk assessment.
Used as the fallback when the bundled ExifTool engine is not available.
Developer: Yeasin Arafat Sadiq - https://sadiqtbh.dev
"""

import os
import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .file_utils import (calculate_hashes, format_file_size, get_file_category,
                         get_file_timestamps)


@dataclass
class MetadataItem:
    category: str
    key: str
    value: str
    risk: str
    description: str = ""


@dataclass
class FileMetadataReport:
    file_path: str
    file_name: str
    file_size: int
    file_size_formatted: str
    category: str
    items: List[MetadataItem] = field(default_factory=list)
    overall_risk: str = "CLEAN"
    gps_coordinates: Optional[Tuple[float, float]] = None
    hashes: Tuple[str, str] = ("", "")
    timestamps: Dict[str, Any] = field(default_factory=dict)

    @property
    def total_sensitive_count(self) -> int:
        return len([i for i in self.items if i.risk in ("CRITICAL", "HIGH", "MEDIUM")])

    @property
    def total_metadata_count(self) -> int:
        return len([i for i in self.items if i.category.lower() not in ("system", "raw header")])


def _eval_risk_score(items: List[MetadataItem]) -> str:
    risks = {i.risk for i in items}
    for level in ("CRITICAL", "HIGH", "MEDIUM"):
        if level in risks:
            return level
    return "CLEAN" if not items else "LOW"


def _convert_gps_to_decimal(coords, ref) -> Optional[float]:
    try:
        degrees, minutes, seconds = (float(c) for c in coords)
        value = degrees + minutes / 60.0 + seconds / 3600.0
        if str(ref).upper() in ("S", "W"):
            value = -value
        return value
    except Exception:
        return None


def _risk_for_key(key: str) -> Tuple[str, str]:
    k = key.lower().replace(" ", "").replace("_", "")
    if "gps" in k or "latitude" in k or "longitude" in k:
        return "CRITICAL", "Precise satellite GPS coordinates revealing exact real-world physical location"
    if "serial" in k or "deviceid" in k:
        return "CRITICAL", "Hardware device serial number uniquely identifying your physical camera or phone"
    if any(w in k for w in ("artist", "author", "creator", "owner", "copyright", "lastmodifiedby")):
        return "HIGH", "Discloses personal name or user account identity"
    if any(w in k for w in ("comment", "description", "caption", "notes")):
        return "HIGH", "Embedded personal comment or notes"
    if any(w in k for w in ("software", "application", "hostcomputer")):
        return "MEDIUM", "Software or operating system used to create or edit file"
    if any(w in k for w in ("make", "model", "lens", "camera")):
        return "MEDIUM", "Camera, smartphone, or device hardware model"
    if any(w in k for w in ("datetime", "createdate", "modifydate", "date", "timestamp")):
        return "MEDIUM", "Exact timestamp when media was captured or modified"
    return "LOW", "Standard technical container/stream specification"


def read_image_metadata(file_path: str) -> Tuple[List[MetadataItem], Optional[Tuple[float, float]]]:
    items: List[MetadataItem] = []
    gps = None
    try:
        from PIL import ExifTags, Image
    except Exception:
        return items, gps
    try:
        with Image.open(file_path) as img:
            items.append(MetadataItem("Image", "Format", str(img.format or ""), "LOW",
                                      "Standard container/file format specification"))
            items.append(MetadataItem("Image", "ImageSize", f"{img.width}x{img.height}", "LOW",
                                      "Standard container/file format specification"))
            for key, value in (img.info or {}).items():
                if key in ("exif", "icc_profile", "dpi"):
                    if key == "icc_profile":
                        items.append(MetadataItem("ICC_Profile", "ICC Profile",
                                                  f"{len(value)} bytes", "LOW",
                                                  "Embedded color profile"))
                    continue
                text = value.decode("utf-8", "ignore") if isinstance(value, bytes) else str(value)
                if text.strip():
                    risk, desc = _risk_for_key(str(key))
                    items.append(MetadataItem("PNG" if img.format == "PNG" else "Image",
                                              str(key), text[:350], risk, desc))
            exif = None
            try:
                exif = img.getexif()
            except Exception:
                exif = None
            if exif:
                tag_names = {v: k for k, v in ExifTags.TAGS.items()}
                for tag_id, value in exif.items():
                    name = ExifTags.TAGS.get(tag_id, str(tag_id))
                    if name == "GPSInfo":
                        continue
                    text = str(value)[:350]
                    risk, desc = _risk_for_key(name)
                    items.append(MetadataItem("EXIF", name, text, risk, desc))
                try:
                    gps_ifd = exif.get_ifd(ExifTags.IFD.GPSInfo)
                except Exception:
                    gps_ifd = {}
                lat = lon = None
                for tag_id, value in (gps_ifd or {}).items():
                    name = ExifTags.GPSTAGS.get(tag_id, str(tag_id))
                    items.append(MetadataItem(
                        "GPS", name, str(value)[:350], "CRITICAL",
                        "Precise satellite GPS coordinates revealing exact real-world physical location"))
                if gps_ifd:
                    lat = _convert_gps_to_decimal(gps_ifd.get(2, ()), gps_ifd.get(1, "N"))
                    lon = _convert_gps_to_decimal(gps_ifd.get(4, ()), gps_ifd.get(3, "E"))
                    if lat is not None and lon is not None:
                        gps = (lat, lon)
            # XMP packet embedded in JPEG APP1 / PNG iTXt
            raw = Path(file_path).read_bytes()[:2_000_000]
            if b"<x:xmpmeta" in raw or b"http://ns.adobe.com/xap/1.0/" in raw:
                items.append(MetadataItem(
                    "XMP", "XMP Packet", "Present", "HIGH",
                    "Extensible Metadata Platform (XMP) tracking stream"))
            if b"http://ns.adobe.com/photoshop/1.0/" in raw or b"Photoshop 3.0" in raw:
                items.append(MetadataItem("Photoshop", "IPTC/Photoshop IRB", "Present", "HIGH",
                                          "Embedded IPTC / Photoshop metadata block"))
    except Exception:
        pass
    return items, gps


def read_pdf_metadata(file_path: str) -> List[MetadataItem]:
    items: List[MetadataItem] = []
    try:
        import pypdf
        reader = pypdf.PdfReader(file_path)
        items.append(MetadataItem("PDF", "PageCount", str(len(reader.pages)), "LOW",
                                  "Standard container/file format specification"))
        meta = reader.metadata or {}
        for key, value in meta.items():
            if value:
                clean_key = str(key).lstrip("/")
                risk, desc = _risk_for_key(clean_key)
                items.append(MetadataItem("PDF", clean_key, str(value)[:350], risk, desc))
        root = reader.trailer.get("/Root", {})
        if "/Metadata" in root:
            items.append(MetadataItem("XMP", "XMP Packet", "Present", "HIGH",
                                      "Extensible Metadata Platform (XMP) tracking stream"))
    except Exception:
        pass
    return items


def read_office_metadata(file_path: str) -> List[MetadataItem]:
    items: List[MetadataItem] = []
    try:
        with zipfile.ZipFile(file_path) as zf:
            for name in ("docProps/core.xml", "docProps/app.xml", "docProps/custom.xml"):
                if name not in zf.namelist():
                    continue
                if name.endswith("custom.xml"):
                    items.append(MetadataItem("Office", "Custom Properties", "Present", "HIGH",
                                              "Custom document properties"))
                    continue
                try:
                    root = ET.fromstring(zf.read(name))
                except Exception:
                    continue
                for el in root.iter():
                    text = (el.text or "").strip()
                    if not text:
                        continue
                    key = el.tag.rsplit("}", 1)[-1]
                    risk, desc = _risk_for_key(key)
                    if key.lower() in ("company", "manager"):
                        risk, desc = "HIGH", "Discloses enterprise or employer organization"
                    items.append(MetadataItem("Office", key, text[:350], risk, desc))
            for name in zf.namelist():
                low = name.lower()
                if "thumbnail" in low:
                    items.append(MetadataItem("Office", "Thumbnail", name, "HIGH",
                                              "Embedded visual thumbnail cache"))
                if low in ("word/comments.xml", "word/people.xml"):
                    items.append(MetadataItem("Office", "Comments/People", name, "HIGH",
                                              "Embedded personal comment or notes"))
    except Exception:
        pass
    return items


def read_audio_metadata(file_path: str) -> List[MetadataItem]:
    items: List[MetadataItem] = []
    try:
        import mutagen
        try:
            audio = mutagen.File(file_path)
        except Exception:
            audio = None
        if audio is None and file_path.lower().endswith(".mp3"):
            from mutagen.id3 import ID3
            audio = ID3(file_path)
        tags = getattr(audio, "tags", None) or (audio if audio is not None and hasattr(audio, "items") else None)
        if tags:
            for key, value in tags.items():
                text = ", ".join(str(v) for v in value) if isinstance(value, list) else str(value)
                risk, desc = _risk_for_key(str(key))
                if str(key).upper().startswith(("GEOB", "PRIV")):
                    risk, desc = "CRITICAL", "Private application tracking frame"
                items.append(MetadataItem("Audio", str(key), text[:350], risk, desc))
    except Exception:
        pass
    return items


def read_video_metadata(file_path: str) -> List[MetadataItem]:
    items: List[MetadataItem] = []
    try:
        data = Path(file_path).read_bytes()
        checks = [
            (b"\xa9xyz", "GPSCoordinates", "CRITICAL",
             "Precise satellite GPS coordinates revealing exact real-world physical location"),
            (b"udta", "UserData", "HIGH", "Embedded user data atom"),
            (b"meta", "Meta", "MEDIUM", "Embedded metadata atom"),
            (b"\xa9too", "Encoder", "MEDIUM", "Software or operating system used to create or edit file"),
            (b"\xa9nam", "Title", "HIGH", "Embedded personal comment or notes"),
            (b"\xa9ART", "Artist", "HIGH", "Discloses personal name or user account identity"),
            (b"uuid", "UUID", "HIGH", "Custom UUID tracking atom"),
        ]
        for marker, key, risk, desc in checks:
            if marker in data:
                items.append(MetadataItem("Video", key, "Present", risk, desc))
    except Exception:
        pass
    return items


def inspect_file(file_path: str) -> FileMetadataReport:
    path = Path(file_path)
    size = os.path.getsize(file_path) if path.exists() else 0
    category = get_file_category(file_path)
    report = FileMetadataReport(
        file_path=file_path, file_name=path.name, file_size=size,
        file_size_formatted=format_file_size(size), category=category,
        hashes=calculate_hashes(file_path), timestamps=get_file_timestamps(file_path))
    if category == "IMAGE":
        items, gps = read_image_metadata(file_path)
        report.items.extend(items)
        report.gps_coordinates = gps
    elif category == "PDF":
        report.items.extend(read_pdf_metadata(file_path))
    elif category == "OFFICE":
        report.items.extend(read_office_metadata(file_path))
    elif category == "AUDIO":
        report.items.extend(read_audio_metadata(file_path))
    elif category == "VIDEO":
        report.items.extend(read_video_metadata(file_path))
    report.overall_risk = _eval_risk_score(report.items)
    return report
