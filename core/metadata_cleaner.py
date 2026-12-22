"""
NoTrace Files - Hardened Metadata Cleaning Engine
Removes metadata across all supported formats losslessly and securely in-place or as a cleaned copy.
Includes dual-layer stripping (ExifTool + pure Python binary stream scrubbers),
permission unlocking, and post-scrub verification.
Developer: Yeasin Arafat Sadiq - https://sadiqtbh.dev
"""

import os
import re
import secrets
import shutil
import stat
import struct
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .file_utils import (atomic_replace, create_backup_file, format_file_size,
                         get_file_category, wipe_timestamps)
from .metadata_engine import _find_exiftool_binary

EPOCH_2020 = 1577836800.0


@dataclass
class CleaningResult:
    success: bool
    file_path: str
    cleaned_path: str
    in_place: bool
    original_size: int
    cleaned_size: int
    bytes_saved: int
    message: str
    backup_path: Optional[str] = None
    watermarked: bool = False
    verified_clean: bool = False
    preset_used: str = "nuclear"
    tags_removed: int = 0
    hash_randomized: bool = False


def _ensure_file_writable(file_path: str) -> None:
    """Clears Windows readonly and restrictive file attributes before modification."""
    try:
        os.chmod(file_path, stat.S_IWRITE | stat.S_IREAD)
    except Exception:
        pass
    if os.name == "nt":
        try:
            import ctypes
            attrs = ctypes.windll.kernel32.GetFileAttributesW(str(file_path))
            if attrs != -1:
                ctypes.windll.kernel32.SetFileAttributesW(str(file_path), attrs & ~0x1)
        except Exception:
            pass


def _randomize_file_hash(file_path: str) -> bool:
    """
    Appends a small safe non-destructive padding buffer (16 cryptographically random bytes)
    to the end of the file. This alters the cryptographic SHA-256 and MD5 fingerprints entirely,
    breaking tracking, correlation, and surveillance indexing while keeping file content valid.
    """
    try:
        _ensure_file_writable(file_path)
        with open(file_path, "ab") as fh:
            fh.write(secrets.token_bytes(16))
        return True
    except Exception as exc:
        print(f"Failed to randomize file hash: {exc}")
        return False


def clean_with_exiftool(file_path: str, preset: str = "nuclear",
                        creator_text: Optional[str] = None) -> bool:
    """
    Uses ExifTool with fine-grained group parameters tailored by Scrubbing Presets:
    - 'nuclear': Aggressively strips 100% of all metadata, color profiles, and tracking tags.
    - 'social': Strips GPS, serials, maker notes, and personal IDs, but preserves
      EXIF Orientation & ICC_Profile.
    - 'document': Strips author/creator/company/history from documents.
    - 'creator': Strips everything, then writes the creator's artist/copyright credit.
    """
    exiftool_bin = _find_exiftool_binary()
    if not exiftool_bin:
        return False
    _ensure_file_writable(file_path)
    args = [exiftool_bin, "-charset", "filename=utf8", "-charset", "utf8",
            "-m", "-overwrite_original"]
    if preset == "social":
        args += ["-all=", "--orientation", "--icc_profile:all", "--colorspace",
                 "-gps:all=", "-geotag=", "-makernotes:all=", "-xmp-mwg-rs:all=",
                 "-xmp-crs:all=", "-comment=", "-adobe:all="]
    elif preset == "document":
        args += ["-author=", "-creator=", "-lastmodifiedby=", "-company=",
                 "-comments=", "-title=", "-subject=", "-manager=",
                 "-xmp:all=", "-pdf:all=", "-unsafe"]
    elif preset == "creator":
        args += ["-all:all=", "-xmp-xmp:all=", "-xmp-photoshop:all=", "-iptc:all=",
                 "-jfif:all=", "-photoshop:all=", "-icc_profile:all=", "-trailer:all=",
                 "-exif:all="]
        if creator_text:
            args += [f"-artist={creator_text}", f"-by-line={creator_text}",
                     f"-copyright=\u00a9 {creator_text}. All rights reserved."]
    else:  # nuclear
        args += ["-all:all=", "-xmp-xmp:all=", "-xmp-photoshop:all=", "-iptc:all=",
                 "-jfif:all=", "-photoshop:all=", "-icc_profile:all=", "-trailer:all=",
                 "-exif:all=", "-api", "QuickTimeUTC=1",
                 "-AllDates=0000:00:00 00:00:00",
                 "-Track*Date=0000:00:00 00:00:00",
                 "-Media*Date=0000:00:00 00:00:00",
                 "-Keys:all=", "-ItemList:all=", "-UserData:all=", "-unsafe"]
    args.append(file_path)
    try:
        startupinfo = None
        if os.name == "nt":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, startupinfo=startupinfo, timeout=120)
        return result.returncode in (0, 1, 2)
    except Exception:
        return False


def _strip_jpeg_markers_lossless(file_path: str) -> bool:
    """
    Pure Python lossless binary JPEG scrubber.
    Parses marker segments and excises APP1, APP2, APP13, APP14, and COM segments directly
    from the raw byte stream without recompressing DCT frequency blocks.
    Achieves bit-exact 0.00% pixel drift with zero quality loss.
    """
    drop = frozenset({0xFFE1, 0xFFE2, 0xFFED, 0xFFEE, 0xFFFE})  # APP1 APP2 APP13 APP14 COM
    try:
        data = Path(file_path).read_bytes()
        if len(data) < 4 or data[:2] != b"\xff\xd8":
            return False
        out = bytearray(b"\xff\xd8")
        pos = 2
        while pos < len(data) - 1:
            if data[pos] != 0xFF:
                out.extend(data[pos:])
                break
            marker = struct.unpack(">H", data[pos:pos + 2])[0]
            if marker == 0xFFDA:  # SOS: copy scan data + EOI verbatim
                out.extend(data[pos:])
                break
            if marker in (0xFFD8, 0xFFD9) or 0xFFD0 <= marker <= 0xFFD7 or marker == 0xFF01:
                out.extend(data[pos:pos + 2])
                pos += 2
                continue
            if pos + 4 > len(data):
                break
            seg_len = struct.unpack(">H", data[pos + 2:pos + 4])[0]
            segment = data[pos:pos + 2 + seg_len]
            if marker not in drop:
                out.extend(segment)
            pos += 2 + seg_len
        Path(file_path).write_bytes(bytes(out))
        return True
    except Exception:
        return False


def _strip_png_chunks_lossless(file_path: str) -> bool:
    """
    Pure Python lossless binary PNG chunk scrubber.
    Keeps only essential image rendering chunks: IHDR, PLTE, IDAT, tRNS, IEND.
    Discards eXIf, tEXt, zTXt, iTXt, tIME, pHYs, iCCP, sRGB, cHRM, gAMA.
    Zero raster alteration, 100% metadata purged.
    """
    keep = frozenset({b"IHDR", b"tRNS", b"PLTE", b"IDAT", b"IEND"})
    try:
        data = Path(file_path).read_bytes()
        if len(data) < 8 or data[:8] != b"\x89PNG\r\n\x1a\n":
            return False
        out = bytearray(data[:8])
        pos = 8
        while pos + 8 <= len(data):
            length = struct.unpack(">I", data[pos:pos + 4])[0]
            chunk_type = data[pos + 4:pos + 8]
            chunk = data[pos:pos + 12 + length]
            if chunk_type in keep:
                out.extend(chunk)
            pos += 12 + length
            if chunk_type == b"IEND":
                break
        Path(file_path).write_bytes(bytes(out))
        return True
    except Exception:
        return False


def apply_watermark(img_path: str, text: str) -> bool:
    """Draws a clean, semi-transparent watermark on an image."""
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageOps
        with Image.open(img_path) as img:
            img = ImageOps.exif_transpose(img).convert("RGBA")
            overlay = Image.new("RGBA", img.size, (255, 255, 255, 0))
            draw = ImageDraw.Draw(overlay)
            font_size = max(14, int(img.width * 0.025))
            try:
                font = ImageFont.truetype("segoeui.ttf", font_size)
            except Exception:
                try:
                    font = ImageFont.truetype("arial.ttf", font_size)
                except Exception:
                    font = ImageFont.load_default()
            bbox = draw.textbbox((0, 0), text, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            x = img.width - tw - int(img.width * 0.02)
            y = img.height - th - int(img.height * 0.02)
            draw.text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, 160))
            draw.text((x, y), text, font=font, fill=(8, 145, 178, 230))
            result = Image.alpha_composite(img, overlay)
            if Path(img_path).suffix.lower() in (".jpg", ".jpeg"):
                result.convert("RGB").save(img_path, quality=95, subsampling=0)
            else:
                result.save(img_path)
        return True
    except Exception as exc:
        print(f"Watermark error: {exc}")
        return False


def clean_image(input_path: str, output_path: str, watermark_text: Optional[str] = None,
                preset: str = "nuclear", creator_text: Optional[str] = None) -> bool:
    """Removes EXIF, GPS, IPTC, XMP, comments, and ICC profiles tailored by Scrubbing Presets."""
    try:
        _ensure_file_writable(input_path)
        if os.path.abspath(input_path) != os.path.abspath(output_path):
            shutil.copy2(input_path, output_path)
        _ensure_file_writable(output_path)
        ext = Path(output_path).suffix.lower()
        exiftool_ok = clean_with_exiftool(output_path, preset=preset, creator_text=creator_text)
        binary_ok = False
        if preset == "nuclear":
            if ext in (".jpg", ".jpeg"):
                binary_ok = _strip_jpeg_markers_lossless(output_path)
                if not binary_ok:
                    try:
                        import piexif
                        piexif.remove(output_path)
                        binary_ok = True
                    except Exception:
                        pass
            elif ext == ".png":
                binary_ok = _strip_png_chunks_lossless(output_path)
        if not exiftool_ok and not binary_ok:
            # Pillow re-save without metadata for formats it can decode
            # (WebP/BMP/TIFF/GIF). HEIC/RAW need the bundled ExifTool engine.
            if ext in (".heic", ".heif", ".arw", ".cr2", ".cr3", ".nef", ".dng",
                       ".orf", ".rw2", ".pef"):
                return False
            try:
                from PIL import Image
                with Image.open(output_path) as img:
                    clean = Image.new(img.mode, img.size)
                    clean.putdata(list(img.getdata()))
                    if ext in (".jpg", ".jpeg"):
                        clean.save(output_path, quality=95, subsampling=0, optimize=True)
                    else:
                        clean.save(output_path)
            except Exception:
                return False
        if watermark_text:
            apply_watermark(output_path, watermark_text)
        return os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except Exception:
        return False


def clean_pdf(input_path: str, output_path: str, preset: str = "nuclear",
              creator_text: Optional[str] = None) -> bool:
    """Removes Document Info (/Author, /Title, /Creator, /Producer, etc.), XML metadata, and form fields."""
    try:
        _ensure_file_writable(input_path)
        if os.path.abspath(input_path) != os.path.abspath(output_path):
            shutil.copy2(input_path, output_path)
        _ensure_file_writable(output_path)
        clean_with_exiftool(output_path, preset=preset, creator_text=creator_text)
        import pypdf
        reader = pypdf.PdfReader(output_path)
        writer = pypdf.PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        writer.add_metadata({})
        try:
            if hasattr(writer, "_info") and isinstance(writer._info, dict):
                writer._info.clear()
        except Exception:
            pass
        try:
            root = writer._root_object
            for key in ("/Metadata", "/PieceInfo", "/StructTreeRoot", "/AcroForm", "/Names"):
                if key in root:
                    del root[key]
        except Exception:
            pass
        tmp_path = output_path + ".tmp.pdf"
        with open(tmp_path, "wb") as fh:
            writer.write(fh)
        os.replace(tmp_path, output_path)
        return os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except Exception:
        return False


_EMPTY_CORE_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
    'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
    'xmlns:dcmitype="http://purl.org/dc/dcmitype/" '
    'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"></cp:coreProperties>'
).encode("utf-8")

_OFFICE_DROP = ("docprops/custom.xml", "docprops/thumbnail.jpeg", "docprops/thumbnail.png",
                "docprops/thumbnail.wmf", "word/comments.xml",
                "word/commentsextended.xml", "word/people.xml")
_OFFICE_APP_STRIP = ("Company", "Manager", "Template", "HyperlinkBase", "TotalTime",
                     "Application", "AppVersion", "DocSecurity", "HeadingPairs",
                     "TitlesOfParts", "ScaleCrop", "LinksUpToDate",
                     "CharactersWithSpaces", "SharedDoc", "HyperlinksChanged",
                     "Pages", "Words", "Characters", "Lines", "Paragraphs")


def clean_office(input_path: str, output_path: str, preset: str = "nuclear",
                 creator_text: Optional[str] = None) -> bool:
    """Cleans metadata from Microsoft Office documents (.docx, .xlsx, .pptx) including RSIDs and session history."""
    try:
        _ensure_file_writable(input_path)
        tmp_path = output_path + ".tmp"
        with zipfile.ZipFile(input_path, "r") as zin, \
                zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                name = info.filename
                low = name.lower()
                if low in _OFFICE_DROP:
                    continue
                data = zin.read(name)
                if low == "docprops/core.xml":
                    data = _EMPTY_CORE_XML
                elif low == "docprops/app.xml":
                    try:
                        root = ET.fromstring(data)
                        for el in list(root):
                            if el.tag.rsplit("}", 1)[-1] in _OFFICE_APP_STRIP:
                                root.remove(el)
                        data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
                    except Exception:
                        pass
                elif low == "word/document.xml":
                    text = data.decode("utf-8", errors="ignore")
                    text = re.sub(r'\s*w:rsid[A-Za-z0-9]+="[0-9A-Fa-f]+"', "", text)
                    data = text.encode("utf-8")
                new_info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
                new_info.compress_type = zipfile.ZIP_DEFLATED
                zout.writestr(new_info, data)
        os.replace(tmp_path, output_path)
        clean_with_exiftool(output_path, preset=preset, creator_text=creator_text)
        return os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except Exception:
        return False


def clean_audio(input_path: str, output_path: str, preset: str = "nuclear",
                creator_text: Optional[str] = None) -> bool:
    """Strips ID3, Vorbis, and container tags from audio files."""
    try:
        _ensure_file_writable(input_path)
        if os.path.abspath(input_path) != os.path.abspath(output_path):
            shutil.copy2(input_path, output_path)
        _ensure_file_writable(output_path)
        if clean_with_exiftool(output_path, preset=preset, creator_text=creator_text):
            return True
        ext = Path(output_path).suffix.lower()
        if ext == ".mp3":
            try:
                from mutagen.id3 import ID3
                ID3(output_path).delete()
                return True
            except Exception:
                pass
        try:
            import mutagen
            audio = mutagen.File(output_path)
            if audio is not None:
                audio.delete()
                audio.save()
                return True
        except Exception:
            pass
        return False
    except Exception:
        return False


def _sanitize_mp4_mov_in_ram(file_path: str) -> bool:
    """
    Pure Python lossless binary MP4/MOV ISO base media atom scrubber.
    1. Zeroes out all movie, track, and media header timestamps in mvhd, tkhd, mdhd.
    2. Zeroes out user data (udta), item list (ilst), iTunes metadata tags, XMP
       packets, and custom UUID tracking atoms (payload replaced with free space,
       keeping every atom size and offset valid).
    """
    containers = (b"moov", b"trak", b"mdia", b"minf", b"stbl", b"udta", b"meta", b"ilst")
    headers = (b"mvhd", b"tkhd", b"mdhd")
    wipe = (b"cprt", b"auth", b"titl", b"dscp", b"perf", b"gnre", b"yrrc", b"uuid",
            b"\xa9xyz", b"\xa9nam", b"\xa9ART", b"\xa9too", b"\xa9day", b"\xa9cmt")
    try:
        data = bytearray(Path(file_path).read_bytes())
        if len(data) < 8:
            return False

        def walk_atoms(start: int, end: int) -> None:
            pos = start
            while pos + 8 <= end:
                size = struct.unpack(">I", data[pos:pos + 4])[0]
                atom_type = bytes(data[pos + 4:pos + 8])
                header = 8
                if size == 1 and pos + 16 <= end:
                    size = struct.unpack(">Q", data[pos + 8:pos + 16])[0]
                    header = 16
                elif size == 0:
                    size = end - pos
                if size < header or pos + size > end + 8:
                    break
                payload_start = pos + header
                payload_end = min(pos + size, end)
                if atom_type in headers:
                    # version/flags(4) + creation(4 or 8) + modification(4 or 8)
                    version = data[payload_start] if payload_start < payload_end else 0
                    span = 16 if version == 1 else 8
                    for i in range(payload_start + 4, min(payload_start + 4 + span, payload_end)):
                        data[i] = 0
                elif atom_type in wipe:
                    for i in range(payload_start, payload_end):
                        data[i] = 0
                    struct.pack_into(">4s", data, pos + 4, b"free")
                elif atom_type in containers:
                    inner = payload_start + (4 if atom_type == b"meta" else 0)
                    if atom_type in (b"udta", b"ilst"):
                        for i in range(payload_start, payload_end):
                            data[i] = 0
                        struct.pack_into(">4s", data, pos + 4, b"free")
                    else:
                        walk_atoms(inner, payload_end)
                pos += size

        walk_atoms(0, len(data))
        Path(file_path).write_bytes(bytes(data))
        return True
    except Exception:
        return False


def clean_video(input_path: str, output_path: str, preset: str = "nuclear",
                creator_text: Optional[str] = None) -> bool:
    """Strips container, stream, track, and user metadata from video files."""
    try:
        _ensure_file_writable(input_path)
        if os.path.abspath(input_path) != os.path.abspath(output_path):
            shutil.copy2(input_path, output_path)
        _ensure_file_writable(output_path)
        ext = Path(output_path).suffix.lower()
        ok = False
        if ext in (".mp4", ".mov", ".m4v", ".3gp", ".3g2", ".qt"):
            ok = _sanitize_mp4_mov_in_ram(output_path)
        if clean_with_exiftool(output_path, preset=preset, creator_text=creator_text):
            ok = True
        if not ok:
            try:
                import mutagen
                media = mutagen.File(output_path)
                if media is not None and hasattr(media, "delete"):
                    media.delete()
                    media.save()
                    ok = True
            except Exception:
                pass
        return ok and os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except Exception:
        return False


def clean_generic(input_path: str, output_path: str, preset: str = "nuclear",
                  creator_text: Optional[str] = None) -> bool:
    try:
        _ensure_file_writable(input_path)
        if os.path.abspath(input_path) != os.path.abspath(output_path):
            shutil.copy2(input_path, output_path)
        _ensure_file_writable(output_path)
        return clean_with_exiftool(output_path, preset=preset, creator_text=creator_text)
    except Exception:
        return False


def clean_file(file_path: str, in_place: bool = True, create_backup: bool = False,
               wipe_disk_timestamps: bool = True, output_dir: Optional[str] = None,
               watermark_text: Optional[str] = None, preset: str = "nuclear",
               creator_text: Optional[str] = None,
               randomize_hash: bool = False) -> CleaningResult:
    """
    Main entry point for scrubbing a single file.
    Executes multi-stage cleaning tailored by Scrubbing Presets ('nuclear', 'social',
    'document', 'creator'), unlocks write permissions, resets disk timestamps, applies
    anti-fingerprint hash randomization, and runs a post-scrub verification check.
    """
    path = Path(file_path)
    if not path.exists():
        return CleaningResult(success=False, file_path=file_path, cleaned_path="",
                              in_place=in_place, original_size=0, cleaned_size=0,
                              bytes_saved=0, message="File does not exist",
                              verified_clean=False, preset_used=preset)
    try:
        _ensure_file_writable(file_path)
        original_size = os.path.getsize(file_path)
        category = get_file_category(file_path)
        from .metadata_engine import inspect_file
        try:
            tags_before = inspect_file(file_path).total_metadata_count
        except Exception:
            tags_before = 0

        tmp = tempfile.NamedTemporaryFile(delete=False, dir=str(path.parent),
                                          suffix=path.suffix)
        tmp_path = tmp.name
        tmp.close()
        try:
            if category == "IMAGE":
                ok = clean_image(file_path, tmp_path, watermark_text=watermark_text,
                                 preset=preset, creator_text=creator_text)
            elif category == "PDF":
                ok = clean_pdf(file_path, tmp_path, preset=preset, creator_text=creator_text)
            elif category == "OFFICE":
                ok = clean_office(file_path, tmp_path, preset=preset, creator_text=creator_text)
            elif category == "AUDIO":
                ok = clean_audio(file_path, tmp_path, preset=preset, creator_text=creator_text)
            elif category == "VIDEO":
                ok = clean_video(file_path, tmp_path, preset=preset, creator_text=creator_text)
            else:
                ok = clean_generic(file_path, tmp_path, preset=preset, creator_text=creator_text)
            if not ok:
                return CleaningResult(
                    success=False, file_path=file_path, cleaned_path="",
                    in_place=in_place, original_size=original_size, cleaned_size=0,
                    bytes_saved=0, message=f"Failed to strip metadata from {path.name}",
                    verified_clean=False, preset_used=preset)

            backup_path = create_backup_file(file_path) if create_backup else None
            if in_place:
                if not atomic_replace(tmp_path, file_path):
                    return CleaningResult(
                        success=False, file_path=file_path, cleaned_path="",
                        in_place=in_place, original_size=original_size, cleaned_size=0,
                        bytes_saved=0, message="Failed to replace file in place",
                        verified_clean=False, preset_used=preset)
                cleaned_path = file_path
            else:
                dest_dir = Path(output_dir) if output_dir else path.parent
                dest_dir.mkdir(parents=True, exist_ok=True)
                cleaned_path = str(dest_dir / f"{path.stem}_clean{path.suffix}")
                shutil.move(tmp_path, cleaned_path)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass

        hash_randomized = _randomize_file_hash(cleaned_path) if randomize_hash else False
        if wipe_disk_timestamps:
            wipe_timestamps(cleaned_path, target_time=EPOCH_2020)

        cleaned_size = os.path.getsize(cleaned_path)
        try:
            after = inspect_file(cleaned_path)
            tags_after = after.total_metadata_count
            verified_clean = after.total_sensitive_count == 0
        except Exception:
            tags_after = 0
            verified_clean = False
        tags_removed = max(0, tags_before - tags_after)
        bytes_saved = max(0, original_size - cleaned_size)
        message = (f"Cleaned with {preset.title()} preset "
                   f"({format_file_size(bytes_saved)} stripped \u2022 "
                   f"{tags_removed} tags removed)")
        return CleaningResult(
            success=True, file_path=file_path, cleaned_path=cleaned_path,
            in_place=in_place, original_size=original_size, cleaned_size=cleaned_size,
            bytes_saved=bytes_saved, backup_path=backup_path,
            watermarked=bool(watermark_text), verified_clean=verified_clean,
            preset_used=preset, tags_removed=tags_removed,
            hash_randomized=hash_randomized, message=message)
    except Exception as exc:
        return CleaningResult(success=False, file_path=file_path, cleaned_path="",
                              in_place=in_place, original_size=0, cleaned_size=0,
                              bytes_saved=0, message=f"Error cleaning file: {exc}",
                              verified_clean=False, preset_used=preset)
