#!/usr/bin/env python3
"""Fail if any image in the site folder carries metadata (EXIF, XMP, ICC, C2PA or text).

Reads the file structure directly, with no third-party packages:
- WebP: only image-data chunks are allowed, and the VP8X flags must not announce ICC, EXIF or XMP.
- PNG: only image and colour chunks are allowed, so eXIf, iCCP, tEXt, zTXt, iTXt and caBX (C2PA) fail.
- ICO: each embedded PNG is checked as a PNG.
- JPEG: APP1 (EXIF/XMP), APP2 (ICC), APP11 (C2PA), APP13 (IPTC) and comment segments fail.

Usage: python3 tools/check_images.py [site_dir]
"""
import struct
import sys
from pathlib import Path

WEBP_ALLOWED = {b"VP8 ", b"VP8L", b"VP8X", b"ALPH", b"ANIM", b"ANMF"}
PNG_ALLOWED = {b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND", b"sRGB", b"gAMA", b"cHRM", b"pHYs", b"sBIT", b"bKGD"}
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_METADATA = {0xE1: "APP1 (EXIF/XMP)", 0xE2: "APP2 (ICC)", 0xEB: "APP11 (C2PA/JUMBF)", 0xED: "APP13 (IPTC)", 0xFE: "comment"}


def check_webp(data):
    if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return ["not a valid WebP file"]
    problems, offset = [], 12
    while offset + 8 <= len(data):
        kind = data[offset:offset + 4]
        size = struct.unpack("<I", data[offset + 4:offset + 8])[0]
        if kind not in WEBP_ALLOWED:
            problems.append(f"{kind.decode('latin-1')!r} chunk")
        if kind == b"VP8X" and data[offset + 8] & 0x2C:
            problems.append("VP8X flags announce ICC, EXIF or XMP")
        offset += 8 + size + (size % 2)
    return problems


def check_png(data):
    if not data.startswith(PNG_SIGNATURE):
        return ["not a valid PNG file"]
    problems, offset = [], 8
    while offset + 8 <= len(data):
        size = struct.unpack(">I", data[offset:offset + 4])[0]
        kind = data[offset + 4:offset + 8]
        if kind not in PNG_ALLOWED:
            problems.append(f"{kind.decode('latin-1')!r} chunk")
        offset += 12 + size
    return problems


def check_ico(data):
    reserved, kind, count = struct.unpack("<HHH", data[:6])
    if reserved != 0 or kind != 1:
        return ["not a valid ICO file"]
    problems = []
    for index in range(count):
        size, start = struct.unpack("<II", data[6 + 16 * index + 8:6 + 16 * index + 16])
        image = data[start:start + size]
        if image.startswith(PNG_SIGNATURE):
            problems += [f"icon {index + 1}: {p}" for p in check_png(image)]
    return problems


def check_jpeg(data):
    if data[:2] != b"\xff\xd8":
        return ["not a valid JPEG file"]
    problems, offset = [], 2
    while offset + 4 <= len(data) and data[offset] == 0xFF:
        marker = data[offset + 1]
        if marker == 0xDA:  # start of image data: no metadata segments follow
            break
        size = struct.unpack(">H", data[offset + 2:offset + 4])[0]
        if marker in JPEG_METADATA:
            problems.append(f"{JPEG_METADATA[marker]} segment")
        offset += 2 + size
    return problems


CHECKERS = {".webp": check_webp, ".png": check_png, ".ico": check_ico, ".jpg": check_jpeg, ".jpeg": check_jpeg}
IMAGE_TYPES = set(CHECKERS) | {".gif", ".svg", ".avif", ".bmp", ".tif", ".tiff", ".heic"}


def main(argv):
    root = Path(argv[1] if len(argv) > 1 else "site")
    images = sorted(p for p in root.rglob("*") if p.suffix.lower() in IMAGE_TYPES)
    failures = 0
    for path in images:
        checker = CHECKERS.get(path.suffix.lower())
        try:
            problems = checker(path.read_bytes()) if checker else ["unsupported image type; add a check before using it"]
        except (OSError, struct.error) as error:
            problems = [f"could not read: {error.__class__.__name__}"]
        if problems:
            failures += 1
            print(f"  FAIL {path.as_posix()}: {', '.join(problems)}")
    print(f"Checked {len(images)} images.")
    print("Image metadata check passed." if not failures else f"Image metadata check failed: {failures} file(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
