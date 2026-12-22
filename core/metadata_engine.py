"""
NoTrace Files - Metadata Inspection Engine
Comprehensive metadata extraction powered by ExifTool and pure Python fallback.
Extracts 100% of EXIF, GPS, IPTC, XMP, MakerNotes, Composite tags, and Raw Header.
Developer: Yeasin Arafat Sadiq - https://sadiqtbh.dev
"""

import json
import os
import re
import shutil
import subprocess
import sys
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


# Container / filesystem keys that are not genuine embedded metadata.
TECHNICAL_KEYS = {
'filename',
    'directory',
    'filesize',
    'filemodifydate',
    'fileaccessdate',
    'filecreatedate',
    'filepermissions',
    'filetype',
    'filetypeextension',
    'mimetype',
    'exifbyteorder',
    'raw header (first 144 bytes)',
    'checksum (sha-256)',
    'checksum (md5)',
    'file created',
    'file modified',
    'imagewidth',
    'imageheight',
    'encodingprocess',
    'bitspersample',
    'colorcomponents',
    'ycbcrsubsampling',
    'imagesize',
    'megapixels',
    'bitdepth',
    'colortype',
    'compression',
    'filter',
    'interlace',
    'pdfversion',
    'linearized',
    'pagecount',
    'rotation',
    'majorbrand',
    'minorversion',
    'compatiblebrands',
    'mediadatasize',
    'mediadataoffset',
    'mediadata',
    'movieheaderversion',
    'timescale',
    'duration',
    'preferredrate',
    'preferredvolume',
    'matrixstructure',
    'previewtime',
    'previewduration',
    'postertime',
    'selectiontime',
    'selectionduration',
    'currenttime',
    'nexttrackid',
    'handlertype',
    'handlerdescription',
    'trackheaderversion',
    'trackid',
    'trackduration',
    'tracklayer',
    'trackvolume',
    'mediaheaderversion',
    'mediatimescale',
    'mediaduration',
    'medialanguagecode',
    'graphicsmode',
    'opcolor',
    'compressorid',
    'sourceimagewidth',
    'sourceimageheight',
    'xresolution',
    'yresolution',
    'compressorname',
    'avcconfiguration',
    'videoframerate',
    'sampletochunk',
    'samplesizes',
    'chunkoffset',
    'syncsampletable',
    'balance',
    'audioformat',
    'audiochannels',
    'audiobitspersample',
    'audiosamplerate',
    'unknown_esds',
    'timetosampletable',
    'compositiontimetosample',
    'avgbitrate',
    'cleanaperturedimensions',
    'productionaperturedimensions',
    'encodedpixelsdimensions',
    'unknown_edts',
    'unknown_alis',
    'samplegroupdescription',
    'sampletogroup',
    'compositiontodecodetimeline',
    'compositiontodecodetimelir',
    'compositiontodecodetime',
    'sampletable',
    'timetosample',
    'syncsample',
    'sampledescription',
    'buffersize',
    'maxbitrate',
    'handlerclass',
    'handlervendorid',
    'trackcreatedate',
    'trackmodifydate',
    'mediacreatedate',
    'mediamodifydate',
    'propertieslinksuptodate',
    'linksuptodate',
    'docsecurity',
    'lines',
    'paragraphs',
    'characters',
    'characterswithspaces',
    'words',
    'ziprequiredversion',
    'zipbitflag',
    'zipcompression',
    'zipmodifydate',
    'zipcrc',
    'zipcompressedsize',
    'zipuncompressedsize',
    'zipfilename',
    'propertiespages',
    'propertieswords',
    'propertiescharacters',
    'propertieslines',
    'propertiesparagraphs',
    'propertiesscalecrop',
    'propertiesheadingpairsvectorsize',
    'propertiesheadingpairsvectorbasetype',
    'propertiesheadingpairsvectorvariantlpstr',
    'propertiesheadingpairsvectorvarianti4',
    'propertiestitlesofpartsvectorsize',
    'propertiestitlesofpartsvectorbasetype',
    'propertiestitlesofpartsvectorlpstr',
    'propertiescharacterswithspaces',
    'propertiesshareddoc',
    'propertieshyperlinkschanged',
    'headingpairs',
    'titlesofparts',
    'links_up_to_date',
    'hyperlinks_changed',
    'scale_crop',
    'shared_doc',
    'previewimage',
    'properties'}

EMPTY_VALUES = ("0000:00:00 00:00:00", "0000:00:00", "1904:01:01 00:00:00",
                "1970:01:01 00:00:00", "2020:01:01 00:00:00", "0", "false",
                "none", "n/a", "")


def _is_genuine(item: "MetadataItem") -> bool:
    key = item.key.lower().replace(" ", "")
    if key in TECHNICAL_KEYS or key in ("format", "imagesize", "mode") or key.startswith("unknown_") or key.startswith("track"):
        return False
    if item.category.lower() in ("system", "raw header", "zip", "file"):
        return False
    if str(item.value).strip().lower() in EMPTY_VALUES:
        return False
    return True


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
    gps_formatted: str = ""
    hashes: Tuple[str, str] = ("", "")
    timestamps: Dict[str, Any] = field(default_factory=dict)
    raw_header_hex: str = ""

    @property
    def metadata_items(self) -> List[MetadataItem]:
        """Returns genuine embedded metadata tags (excluding filesystem and container attributes)."""
        return [i for i in self.items if _is_genuine(i)]

    @property
    def technical_items(self) -> List[MetadataItem]:
        """Returns technical file container specifications & cryptographic hashes."""
        return [i for i in self.items
                if i.key.lower().replace(" ", "") in TECHNICAL_KEYS
                or i.category.lower() in ("system", "raw header")]

    @property
    def total_sensitive_count(self) -> int:
        return len([i for i in self.metadata_items
                    if i.risk in ("CRITICAL", "HIGH", "MEDIUM")])

    @property
    def total_metadata_count(self) -> int:
        """Returns count of genuine embedded metadata tags (EXIF, GPS, IPTC, XMP, Audio/Video tags, PDF Info)."""
        return len(self.metadata_items)

    @property
    def privacy_score(self) -> int:
        """
        Calculates Privacy Health Score from 0% (Extremely Exposed) to 100% (Completely Clean & Safe).
        Deductions reflect real-world tracking risk (precise GPS, serial numbers, personal identity).
        """
        if self.total_metadata_count == 0 or self.overall_risk == "CLEAN":
            return 100
        if self.gps_coordinates or self.overall_risk == "CRITICAL":
            base = 5
        elif self.overall_risk == "HIGH":
            base = 35
        elif self.overall_risk == "MEDIUM":
            base = 60
        else:
            base = 85
        deductions = sum({"CRITICAL": 8, "HIGH": 4, "MEDIUM": 2, "LOW": 0}.get(i.risk, 0)
                         for i in self.metadata_items)
        return max(0, min(100, base - min(deductions, 30) + 15)) if base > 5 else max(0, base - deductions // 4)

    @property
    def privacy_score_info(self) -> Tuple[int, str, str, str]:
        """
        Returns (score, label, color_hex, bg_color_hex).
        Scores represent Privacy Security (100% = Clean & Safe, 0% = Severe Leak).
        """
        if self.total_metadata_count == 0 or self.overall_risk == "CLEAN":
            return (100, "100% CLEAN & SAFE", "#15803D", "#DCFCE7")
        if self.gps_coordinates or self.overall_risk == "CRITICAL":
            return (0, "100% CRITICAL EXPOSURE", "#E11D48", "#FFE4E6")
        score = self.privacy_score
        if score >= 75:
            return (score, f"{score}% LOW RISK", "#0284C7", "#E0F2FE")
        if score >= 45:
            return (score, f"{score}% MODERATE RISK", "#B45309", "#FEF3C7")
        return (score, f"{score}% HIGH RISK", "#EA580C", "#FFEDD5")


def shutil_which(cmd: str) -> Optional[str]:
    return shutil.which(cmd)


def _find_exiftool_binary() -> Optional[str]:
    """Finds the bundled ExifTool executable across production, local, and packaging paths."""
    candidates = []
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        candidates += [base / "bin" / "exiftool" / "exiftool.exe",
                       base / "bin" / "exiftool" / "exiftool",
                       Path(sys.executable).parent / "bin" / "exiftool" / "exiftool.exe",
                       Path(sys.executable).parent / "_internal" / "bin" / "exiftool" / "exiftool.exe"]
    root = Path(__file__).resolve().parent.parent
    candidates += [root / "bin" / "exiftool" / "exiftool.exe",
                   root / "bin" / "exiftool" / "exiftool",
                   Path.home() / "NoTraceFiles" / "bin" / "exiftool" / "exiftool.exe"]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "Programs" / "NoTraceFiles" / "bin" / "exiftool" / "exiftool.exe")
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return shutil_which("exiftool")


def _get_raw_header_hex(file_path: str, byte_count: int = 144) -> str:
    """Reads the first N bytes and returns formatted hex pairs (16 bytes per line)."""
    try:
        with open(file_path, "rb") as fh:
            data = fh.read(byte_count)
        lines = []
        for i in range(0, len(data), 16):
            lines.append(" ".join(f"{b:02X}" for b in data[i:i + 16]))
        return "\n".join(lines)
    except Exception:
        return ""


def _classify_tag_risk(category: str, key: str, value: str) -> Tuple[str, str]:
    """Classifies risk level for any metadata tag with zero false positives on container structures."""
    cat = category.lower()
    k = key.lower().replace(" ", "").replace("_", "")
    v = str(value).strip().lower()
    if cat in ("system", "raw header"):
        return ("INFO", "Operating system filesystem attribute")
    if k in TECHNICAL_KEYS or k.startswith("unknown") or (k.startswith("track") and "gps" not in k):
        return ("LOW", "Standard container/file format specification")
    if v in EMPTY_VALUES:
        return ("LOW", "Cleaned or default container parameter")
    if any(w in k for w in ("gpslatitude", "gpslongitude", "gpsposition", "gpsaltitude",
                            "gpsdestlatitude", "gpsdestlongitude", "coordinates", "geolocation")):
        if "binary data" not in v:
            return ("CRITICAL", "Precise satellite GPS coordinates revealing exact real-world physical location")
    if any(w in k for w in ("bodyserialnumber", "cameranumber", "lensserialnumber",
                            "internaluniqueid", "deviceid", "serialnumber")):
        return ("CRITICAL", "Hardware device serial number uniquely identifying your physical camera or phone")
    if k.startswith(("geob", "priv")):
        return ("CRITICAL", "Private application tracking frame")
    if any(w in k for w in ("artist", "author", "creator", "owner", "copyright",
                            "by-line", "byline", "lastmodifiedby", "contributor")):
        if not any(w in k for w in ("compressor", "version", "handler")):
            return ("HIGH", "Discloses personal name or user account identity")
    if any(w in k for w in ("usercomment", "caption", "notes", "instructions", "comment", "description")):
        if not any(w in k for w in ("sample", "cleanaperture", "productionaperture", "encodedpixels")):
            return ("HIGH", "Embedded personal comment or notes")
    if any(w in k for w in ("company", "manager", "organization")):
        return ("HIGH", "Discloses enterprise or employer organization")
    if "thumbnail" in k or "previewimage" in k:
        return ("HIGH", "Embedded visual thumbnail cache")
    if "xmp" in cat or k.startswith("xmp"):
        return ("HIGH", "Extensible Metadata Platform (XMP) tracking stream")
    if any(w in k for w in ("software", "processingsoftware", "application", "appversion", "hostcomputer")):
        return ("MEDIUM", "Software or operating system used to create or edit file")
    if any(w in k for w in ("make", "model", "lens", "camera")):
        return ("MEDIUM", "Camera, smartphone, or device hardware model")
    if any(w in k for w in ("datetime", "createdate", "modifydate", "datecreated",
                            "capturedate", "subsectime", "timetag", "timestamp", "offsettime")):
        if not any(w in k for w in ("sample", "uptodate", "scale")):
            return ("MEDIUM", "Exact timestamp when media was captured or modified")
    if any(w in k for w in ("revision", "totaltime", "template")):
        return ("MEDIUM", "Document revision count or template file path")
    return ("LOW", "Standard technical container/stream specification")


def _eval_overall_risk(items: List[MetadataItem]) -> str:
    """Evaluates privacy risk based solely on genuine embedded metadata tags."""
    genuine = [i for i in items if _is_genuine(i)]
    risks = {i.risk for i in genuine}
    for level in ("CRITICAL", "HIGH", "MEDIUM"):
        if level in risks:
            return level
    return "CLEAN" if not genuine else "LOW"


def _base_report(file_path: str) -> FileMetadataReport:
    path = Path(file_path)
    size = os.path.getsize(file_path) if path.exists() else 0
    report = FileMetadataReport(
        file_path=file_path, file_name=path.name, file_size=size,
        file_size_formatted=format_file_size(size),
        category=get_file_category(file_path),
        hashes=calculate_hashes(file_path),
        timestamps=get_file_timestamps(file_path),
        raw_header_hex=_get_raw_header_hex(file_path))
    md5, sha256 = report.hashes
    report.items.append(MetadataItem("System", "Checksum (SHA-256)", sha256, "INFO",
                                     "Cryptographic SHA-256 integrity hash"))
    report.items.append(MetadataItem("System", "Checksum (MD5)", md5, "INFO", "Legacy MD5 hash"))
    report.items.append(MetadataItem("System", "Filename", path.name, "INFO", "Filename on disk"))
    report.items.append(MetadataItem("System", "Filesize", report.file_size_formatted, "INFO",
                                     "Exact file size in bytes"))
    report.items.append(MetadataItem("System", "File Created",
                                     report.timestamps.get("created", "N/A"), "INFO",
                                     "Disk creation date"))
    report.items.append(MetadataItem("System", "File Modified",
                                     report.timestamps.get("modified", "N/A"), "INFO",
                                     "Disk modification date"))
    return report


def _finish_report(report: FileMetadataReport) -> FileMetadataReport:
    report.items.append(MetadataItem("Raw Header", "Raw Header (First 144 bytes)",
                                     report.raw_header_hex, "INFO",
                                     "Raw binary file signature and container magic bytes"))
    report.overall_risk = _eval_overall_risk(report.items)
    return report


def inspect_with_exiftool(file_path: str, exiftool_bin: str) -> Optional[FileMetadataReport]:
    """Inspects file using ExifTool with complete tag extraction."""
    try:
        startupinfo = None
        if os.name == "nt":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        cmd = [exiftool_bin, "-charset", "filename=utf8", "-charset", "utf8",
               "-json", "-a", "-u", "-g1", file_path]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, encoding="utf-8", errors="ignore",
                                startupinfo=startupinfo, timeout=60)
        if result.returncode not in (0, 1) or not result.stdout.strip():
            return None
        data = json.loads(result.stdout)
        if not isinstance(data, list) or not data:
            return None
        report = _base_report(file_path)
        lat = lon = None
        for group, tags in data[0].items():
            if group in ("SourceFile", "ExifTool") or not isinstance(tags, dict):
                continue
            for key, value in tags.items():
                if isinstance(value, list):
                    text = ", ".join(str(v) for v in value)
                elif isinstance(value, dict):
                    text = json.dumps(value)
                else:
                    text = str(value)
                if len(text) > 350:
                    text = text[:350] + "..."
                risk, desc = _classify_tag_risk(group, key, text)
                report.items.append(MetadataItem(group, key, text, risk, desc))
                lk = key.lower()
                if lk == "gpslatitude" and "binary data" not in text.lower():
                    nums = re.findall(r"[-+]?\d*\.\d+|\d+", text)
                    if nums:
                        lat = float(nums[0])
                        if "S" in text:
                            lat = -abs(lat)
                if lk == "gpslongitude" and "binary data" not in text.lower():
                    nums = re.findall(r"[-+]?\d*\.\d+|\d+", text)
                    if nums:
                        lon = float(nums[0])
                        if "W" in text:
                            lon = -abs(lon)
                if lk == "gpsposition":
                    report.gps_formatted = text
        if lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180:
            report.gps_coordinates = (lat, lon)
            if not report.gps_formatted:
                report.gps_formatted = f"{lat:.5f}, {lon:.5f}"
        return _finish_report(report)
    except Exception as exc:
        print(f"ExifTool inspect error: {exc}")
        return None


def inspect_with_pure_python(file_path: str) -> FileMetadataReport:
    """Pure Python fallback inspector when ExifTool is not available."""
    from . import metadata_engine_legacy as legacy

    report = _base_report(file_path)
    try:
        if report.category == "IMAGE":
            items, gps = legacy.read_image_metadata(file_path)
            report.items.extend(MetadataItem(i.category, i.key, i.value, i.risk, i.description)
                                for i in items)
            report.gps_coordinates = gps
            if gps:
                report.gps_formatted = f"{gps[0]:.5f}, {gps[1]:.5f}"
        elif report.category == "PDF":
            report.items.extend(MetadataItem(i.category, i.key, i.value, i.risk, i.description)
                                for i in legacy.read_pdf_metadata(file_path))
        elif report.category == "OFFICE":
            report.items.extend(MetadataItem(i.category, i.key, i.value, i.risk, i.description)
                                for i in legacy.read_office_metadata(file_path))
        elif report.category == "AUDIO":
            report.items.extend(MetadataItem(i.category, i.key, i.value, i.risk, i.description)
                                for i in legacy.read_audio_metadata(file_path))
        elif report.category == "VIDEO":
            report.items.extend(MetadataItem(i.category, i.key, i.value, i.risk, i.description)
                                for i in legacy.read_video_metadata(file_path))
        else:
            report.items.append(MetadataItem("General", "File Type", report.category, "LOW",
                                             "Identified file type"))
            report.items.append(MetadataItem(
                "Inspection", "Note",
                f"Standard inspection ({report.category})", "INFO",
                "Metadata parser note"))
    except Exception:
        pass
    return _finish_report(report)


def inspect_file(file_path: str) -> FileMetadataReport:
    """Unified entry point: prefers ExifTool for exhaustive tags; falls back to pure Python."""
    exiftool_bin = _find_exiftool_binary()
    if exiftool_bin:
        report = inspect_with_exiftool(file_path, exiftool_bin)
        if report is not None:
            return report
    return inspect_with_pure_python(file_path)
