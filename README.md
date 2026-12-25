<div align="center">

<img src="https://notracefiles.app/__l5e/assets-v1/dbd4d751-ddcf-49d7-8799-bc1e2f77dc9a/notracefiles-official-logo.png" alt="NoTrace Files icon" width="128" height="128" />

# NoTrace Files

> [!IMPORTANT]
> **🌟 100% Open Source & Free** — the full source code is public in this repo under the [MIT license](LICENSE). If it helps you, [⭐ star this repo](https://github.com/sadiqtbh/notracefiles/stargazers) — it really helps other people find it.

**Strip hidden GPS/camera metadata before you share — 100% offline, free.**

Your photo knows where you live. NoTrace Files removes that hidden metadata on your device, with no uploads.

[![GitHub stars](https://img.shields.io/github/stars/sadiqtbh/notracefiles?style=for-the-badge)](https://github.com/sadiqtbh/notracefiles/stargazers) ![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Android-0078D6?style=for-the-badge) [![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)](LICENSE) ![Price](https://img.shields.io/badge/Price-Free-brightgreen?style=for-the-badge)

[Demo](#demo) · [Features](#features) · [Download](#download) · [Official links](#official-links)

</div>

## Demo

<div align="center">

<img src="https://raw.githubusercontent.com/sadiqtbh/notracefiles/main/assets/screenshots/01-your-files-clean-and-private.png" alt="NoTrace Files" width="850" />

</div>

<div align="center">

*Your files, clean and private.*

</div>

## Features

- **Deep metadata inspector** — reveal what cameras hide inside files: GPS coordinates, altitude and compass headings, camera body and lens serials, device fingerprints, hidden preview thumbnails, and exact timestamps (140+ technical tags)
- **Privacy risk scoring** — inspect a file before cleaning and see whether sensitive geolocation or personal identity markers are attached
- **Lossless metadata stripping** — remove EXIF, IPTC, XMP, ICC profiles, GPS geo-tags, maker notes and vendor metadata with zero re-encoding, so pixel and frame quality stays 100% untouched
- **In-place or clean copy** — scrub files in place, or automatically generate a sanitized copy with a clean suffix
- **Batch & recursive cleaning** — sanitize whole folders, SD cards and archives; nested subfolders are scanned automatically, folder structure is maintained, and multi-core parallel workers process files locally
- **All your essential formats** — JPEG/JPG, PNG, HEIC, MP4/MOV, PDF, WebP, DSLR RAW (DNG, CR2, NEF, ARW) and audio (ID3v1, ID3v2, WAV tags)
- **You control the output** — PNG or JPEG output with quality and size controls, batch-clean to ZIP on Android, and SHA-256 verification that nothing else changed
- **100% offline** — no uploads, no account, no analytics, no telemetry; files are cleaned on your device
- **Windows & Android** — Windows 10/11 desktop app plus an Android edition with system share-sheet integration, so you can clean photos before posting

### 1. See every hidden tag

Modern smartphones and cameras silently embed over 140 technical tags in every photo. NoTrace Files exposes GPS and altitude, camera and lens serials, device fingerprints, hidden preview thumbnails, and exact timestamps — before you share.

<div align="center">

<img src="https://raw.githubusercontent.com/sadiqtbh/notracefiles/main/assets/screenshots/02-see-every-hidden-tag.png" alt="See every hidden tag" width="850" />

</div>

### 2. Know your risk before you clean

Instant inspection with privacy risk scoring tells you exactly whether sensitive geolocation or personal identity markers are attached to a file.

<div align="center">

<img src="https://raw.githubusercontent.com/sadiqtbh/notracefiles/main/assets/screenshots/03-know-your-risk.png" alt="Know your risk" width="850" />

</div>

### 3. Deep, lossless cleaning

Drop any image, video or document in and wipe EXIF, IPTC, XMP, ICC profiles, GPS geo-tags and maker notes instantly — with zero compression or quality loss. Only the invisible metadata segments are removed; your pixels and frames are never re-encoded.

<div align="center">

<img src="https://raw.githubusercontent.com/sadiqtbh/notracefiles/main/assets/screenshots/04-deep-exiftool-cleaning.png" alt="Deep metadata cleaning" width="850" />

</div>

### 4. Clean in place, or keep a clean copy

Scrub files in place, or automatically generate a sanitized copy with a clean suffix — your choice, every time.

<div align="center">

<img src="https://raw.githubusercontent.com/sadiqtbh/notracefiles/main/assets/screenshots/05-clean-in-place-or-copy.png" alt="Clean in place or copy" width="850" />

</div>

### 5. Batch-clean entire folders

Sanitize whole SD cards, photo shoots, or hard-drive archives. Recursive scanning traverses nested subfolders and maintains folder structure, while multi-threaded workers process files locally at full disk speed.

<div align="center">

<img src="https://raw.githubusercontent.com/sadiqtbh/notracefiles/main/assets/screenshots/06-batch-clean-entire-folders.png" alt="Batch-clean entire folders" width="850" />

</div>

### 6. On Android: inspect, batch, control output, share

Pick one photo or a whole batch straight from your gallery, inspect its metadata, batch-clean to ZIP, choose PNG or JPEG with quality and size controls, then save and share — including straight from the system share sheet.

<div align="center">

<img src="https://raw.githubusercontent.com/sadiqtbh/notracefiles/main/assets/screenshots/android/03-inspect-metadata-reveal.png" alt="Inspect metadata on Android" width="360" />

</div>

<div align="center">

<img src="https://raw.githubusercontent.com/sadiqtbh/notracefiles/main/assets/screenshots/android/04-batch-clean-and-zip.png" alt="Batch clean and ZIP on Android" width="360" />

</div>

<div align="center">

<img src="https://raw.githubusercontent.com/sadiqtbh/notracefiles/main/assets/screenshots/android/05-output-quality-controls.png" alt="Output quality controls on Android" width="360" />

</div>

<div align="center">

<img src="https://raw.githubusercontent.com/sadiqtbh/notracefiles/main/assets/screenshots/android/06-save-and-share.png" alt="Save and share on Android" width="360" />

</div>

### 7. 100% offline, on Windows and Android

No uploads, no account, no analytics, no telemetry. Disconnect your Wi-Fi entirely and NoTrace Files still works at full speed — your files never leave your device.

## Download

| Platform | Get it |
|---|---|
| Windows | [Microsoft Store](https://apps.microsoft.com/detail/9N2R2KZL33NG) |
| Android | [Softonic](https://notrace-files.en.softonic.com/android) · [APK.com](https://notracefilesphotoprivacy.apk.com) · [APKPure](https://apkpure.com/notracefiles/dev.sadiqtbh.notracefiles) |

Install from the Microsoft Store (Windows). See the app page for other platforms.

## Source code

The desktop app source is in this repository: `main.py` (entry point), `core/` (metadata inspection + cleaning engine), `gui/` (WebView2 interface + CustomTkinter fallback), `assets/web/` (desktop UI) and `tests/`. See [BUILDING.md](BUILDING.md) to run or build it. The project website lives under `website/`. Android edition source is not in this repository yet.

## Official links

- Official website: https://notracefiles.app
- Press kit: https://notracefiles.app/presskit
- App page: https://sadiqtbh.dev/apps/notracefiles
- Microsoft Store: https://apps.microsoft.com/detail/9N2R2KZL33NG
- Softonic (Android): https://notrace-files.en.softonic.com/android
- APK.com (Android): https://notracefilesphotoprivacy.apk.com
- APKPure (Android): https://apkpure.com/notracefiles/dev.sadiqtbh.notracefiles

## Privacy

No account. No subscription. 100% offline — files are cleaned on your device, nothing is uploaded.

## License

MIT — see [LICENSE](LICENSE).

Issues and feedback welcome.

---

## 👨‍💻 Developer & Attribution

Developed by **Yeasin Arafat Sadiq**  
🌐 **Official Website**: [https://notracefiles.app](https://notracefiles.app)  
👨‍💻 **Developer Portfolio**: [https://www.sadiqtbh.dev](https://www.sadiqtbh.dev)  
🐙 **GitHub Profile**: [@sadiqtbh](https://github.com/sadiqtbh)
