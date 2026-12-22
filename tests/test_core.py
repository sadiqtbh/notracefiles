"""NoTrace Files engine tests. All destructive checks run on generated temp files.
Developer: Yeasin Arafat Sadiq - https://sadiqtbh.dev
"""
import os
import struct
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.file_utils import calculate_hashes, format_file_size, get_file_category
from core.metadata_cleaner import clean_file
from core.metadata_engine import inspect_file


def make_jpeg_with_exif(path):
    from PIL import Image
    img = Image.new("RGB", (32, 24), (200, 30, 30))
    exif = Image.Exif()
    exif[271] = "TestMake"          # Make
    exif[272] = "TestModel X1"      # Model
    exif[315] = "Jane Example"      # Artist
    exif[306] = "2026:01:02 03:04:05"  # DateTime
    img.save(path, exif=exif.tobytes())
    # Append a COM segment carrying a secret-looking comment is not valid
    # after EOI, so instead verify via EXIF tags above.


def make_png_with_text(path):
    from PIL import Image, PngImagePlugin
    img = Image.new("RGB", (16, 16), (10, 120, 200))
    info = PngImagePlugin.PngInfo()
    info.add_text("Author", "Jane Example")
    info.add_text("Comment", "secret location note")
    img.save(path, pnginfo=info)


def test_categories_and_hashes(tmp_path):
    assert get_file_category("a.JPG") == "IMAGE"
    assert get_file_category("a.pdf") == "PDF"
    assert get_file_category("a.docx") == "OFFICE"
    assert get_file_category("a.mp3") == "AUDIO"
    assert get_file_category("a.mp4") == "VIDEO"
    f = tmp_path / "x.bin"
    f.write_bytes(b"hello")
    md5, sha256 = calculate_hashes(str(f))
    assert len(md5) == 32 and len(sha256) == 64
    assert format_file_size(512) == "512 B"


def test_jpeg_inspect_and_clean_lossless(tmp_path):
    src = tmp_path / "photo.jpg"
    make_jpeg_with_exif(src)
    before = inspect_file(str(src))
    assert before.total_metadata_count >= 3
    assert before.overall_risk in ("HIGH", "MEDIUM", "CRITICAL")
    pixels_before = src.read_bytes()
    result = clean_file(str(src), in_place=True, preset="nuclear")
    assert result.success, result.message
    assert result.tags_removed >= 3
    after = inspect_file(str(src))
    assert after.total_sensitive_count == 0
    assert b"Jane Example" not in src.read_bytes()
    assert b"TestModel" not in src.read_bytes()
    # Lossless: scan data after SOS is untouched, file still a valid JPEG.
    from PIL import Image
    with Image.open(src) as img:
        assert img.size == (32, 24)
    assert len(src.read_bytes()) < len(pixels_before)


def test_png_clean_copy_and_timestamps(tmp_path):
    src = tmp_path / "img.png"
    make_png_with_text(src)
    assert inspect_file(str(src)).total_metadata_count >= 2
    result = clean_file(str(src), in_place=False, preset="nuclear",
                        wipe_disk_timestamps=True)
    assert result.success, result.message
    cleaned = Path(result.cleaned_path)
    assert cleaned.name == "img_clean.png"
    assert b"Jane Example" not in cleaned.read_bytes()
    assert abs(os.path.getmtime(cleaned) - 1577836800) < 2
    assert inspect_file(str(cleaned)).total_sensitive_count == 0


def test_pdf_clean(tmp_path):
    import pypdf
    src = tmp_path / "doc.pdf"
    writer = pypdf.PdfWriter()
    writer.add_blank_page(200, 200)
    writer.add_metadata({"/Author": "Jane Example", "/Title": "Secret Doc",
                         "/Creator": "SomeApp"})
    with open(src, "wb") as fh:
        writer.write(fh)
    assert inspect_file(str(src)).total_metadata_count >= 2
    result = clean_file(str(src), in_place=True, preset="document")
    assert result.success, result.message
    assert b"Jane Example" not in src.read_bytes()
    assert inspect_file(str(src)).total_sensitive_count == 0


def test_office_clean(tmp_path):
    src = tmp_path / "doc.docx"
    core = ('<?xml version="1.0"?><cp:coreProperties '
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            "<dc:creator>Jane Example</dc:creator></cp:coreProperties>")
    with zipfile.ZipFile(src, "w") as zf:
        zf.writestr("docProps/core.xml", core)
        zf.writestr("docProps/custom.xml", "<Properties/>")
        zf.writestr("word/document.xml",
                    '<w:document xmlns:w="x"><w:p w:rsidR="00AB12CD"/></w:document>')
    result = clean_file(str(src), in_place=True, preset="document")
    assert result.success, result.message
    with zipfile.ZipFile(src) as zf:
        names = zf.namelist()
        assert "docProps/custom.xml" not in names
        assert b"Jane Example" not in zf.read("docProps/core.xml")
        assert b"rsid" not in zf.read("word/document.xml")


def test_mp4_atom_scrub(tmp_path):
    def atom(kind, payload):
        return struct.pack(">I", 8 + len(payload)) + kind + payload
    mvhd = atom(b"mvhd", b"\x00\x00\x00\x00" + struct.pack(">II", 3800000000, 3800000000) + b"\x00" * 80)
    udta = atom(b"udta", atom(b"\xa9xyz", b"+23.8103+090.4125/"))
    moov = atom(b"moov", mvhd + udta)
    ftyp = atom(b"ftyp", b"isom\x00\x00\x02\x00isomiso2")
    src = tmp_path / "clip.mp4"
    src.write_bytes(ftyp + moov)
    result = clean_file(str(src), in_place=True, preset="nuclear")
    assert result.success, result.message
    data = src.read_bytes()
    assert b"23.8103" not in data
    assert struct.pack(">I", 3800000000) not in data
    assert len(data) == len(ftyp + moov)  # offsets preserved


def test_backup_and_hash_randomize(tmp_path):
    src = tmp_path / "photo.jpg"
    make_jpeg_with_exif(src)
    _, sha_before = calculate_hashes(str(src))
    result = clean_file(str(src), in_place=True, create_backup=True,
                        randomize_hash=True)
    assert result.success and result.backup_path
    assert Path(result.backup_path).exists()
    assert result.hash_randomized
    _, sha_after = calculate_hashes(str(src))
    assert sha_before != sha_after


def test_missing_file():
    result = clean_file("/nonexistent/nope.jpg")
    assert not result.success


def test_mp3_id3_clean(tmp_path):
    from mutagen.id3 import ID3, TIT2, TPE1
    src = tmp_path / "song.mp3"
    src.write_bytes(b"\xff\xfb\x90\x00" + b"\x00" * 500)
    tags = ID3()
    tags.add(TIT2(encoding=3, text="Secret Song"))
    tags.add(TPE1(encoding=3, text="Jane Example"))
    tags.save(str(src))
    assert inspect_file(str(src)).total_metadata_count >= 2
    result = clean_file(str(src), in_place=True, preset="nuclear")
    assert result.success, result.message
    assert b"Jane Example" not in src.read_bytes()
    assert inspect_file(str(src)).total_metadata_count == 0
