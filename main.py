#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DARK PHOTO METADATA OSINT v4.0.4
================================
Read the real metadata hidden inside a photo and show what it leaks.

Developer : DRAK HEX
Title     : Black Hat Hacker
Ordered by DRAK HEX — teacher of DARK IBRAHIM

What it does (real code, no demo data):
  * Reads real EXIF from JPEG / PNG / WebP / TIFF with Pillow:
    camera make & model, lens, software, original date & time,
    exposure, ISO, focal length, image size.
  * Converts real GPS coordinates (DMS rationals) to decimal degrees,
    builds a Google Maps link, and reverse-geocodes the place name
    with OpenStreetMap Nominatim (fixed host only, TLS verify ON).
  * Scores the privacy risk 0-100 with a grade and a plain-language
    explanation of what each finding leaks.
  * Writes TXT and JSON reports, and --strip writes a cleaned copy
    of the photo WITHOUT any metadata.

Ethical use only: analyze only photos you own or have permission
to analyze. / শুধুমাত্র নিজের বা অনুমতি পাওয়া ছবি বিশ্লেষণ করুন।
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime

import requests

try:
    from PIL import Image
    from PIL.ExifTags import GPSTAGS, IFD, TAGS
except ImportError:  # pragma: no cover
    Image = None

try:
    from rich.console import Console
    from rich.table import Table
except ImportError:  # pragma: no cover
    Console = None

try:
    import pyfiglet
except ImportError:  # pragma: no cover
    pyfiglet = None

VERSION = "4.0.4"
TOOL_NAME = "DARK PHOTO METADATA OSINT"
DEVELOPER = "DRAK HEX"
DEVELOPER_TITLE = "Black Hat Hacker"
ORDERED_BY = "DRAK HEX — teacher of DARK IBRAHIM"
GITHUB = "https://github.com/darkibrahim193-tech/dark-photo-metadata-osint"
WEBSITE = "https://darkibrahim193-tech.github.io/"
TELEGRAM = "https://t.me/Hunter_1B4H14"
DEV_TELEGRAM = "https://t.me/DrakHex"
DEV_FACEBOOK = "https://www.facebook.com/profile.php?id=61594039323174"

SUPPORTED_FORMATS = {".jpg", ".jpeg", ".png", ".webp", ".tiff", ".tif"}
NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"
USER_AGENT = f"DARK-Photo-Metadata-OSINT/{VERSION} (educational OSINT tool)"
GEOCODE_TIMEOUT = 10

CAMERA_MOTIF = r"""
      .--------.
     /  ______  \
    |  |      |  |
    |  | (o)  |  |
    |  |______|  |
     \          /
      '--------'
        PHOTO
"""

console = Console() if Console else None


# ---------------------------------------------------------------- helpers
def out(text="", style=None):
    """Print through rich when available, else plain print."""
    if console:
        console.print(text, style=style)
    else:
        print(text)


def show_banner():
    """pyfiglet slant PHOTO banner + camera motif + credits."""
    if pyfiglet:
        try:
            out(pyfiglet.figlet_format("PHOTO", font="slant"), style="bold cyan")
        except Exception:
            out("PHOTO", style="bold cyan")
    else:
        out("PHOTO", style="bold cyan")
    out(CAMERA_MOTIF, style="cyan")
    out(f"{TOOL_NAME}  v{VERSION}", style="bold white")
    out(f"Developer : {DEVELOPER}", style="bold yellow")
    out(f"Title     : {DEVELOPER_TITLE}", style="yellow")
    out(f"Ordered by {ORDERED_BY}", style="dim")
    out("")


def _to_float(value):
    """Convert an EXIF rational / int / float to float, or None."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def dms_to_decimal(dms, ref):
    """Convert a (degrees, minutes, seconds) DMS tuple to decimal degrees.

    Returns None when the input is unusable. ref "S"/"W" makes it negative.
    """
    if not dms or len(dms) != 3:
        return None
    deg = _to_float(dms[0])
    minutes = _to_float(dms[1])
    seconds = _to_float(dms[2])
    if deg is None or minutes is None or seconds is None:
        return None
    decimal = deg + (minutes / 60.0) + (seconds / 3600.0)
    if ref in ("S", "W"):
        decimal = -decimal
    return round(decimal, 6)


def grade_for(score):
    """0-100 risk score -> grade (higher score = more metadata leaked)."""
    if score >= 90:
        return "F"
    if score >= 75:
        return "E"
    if score >= 60:
        return "D"
    if score >= 40:
        return "C"
    if score >= 20:
        return "B"
    if score >= 10:
        return "A"
    return "A+"


def verdict_for(score):
    if score >= 75:
        return "HIGH RISK — this photo leaks a lot"
    if score >= 40:
        return "AT RISK — this photo leaks personal data"
    if score >= 10:
        return "LOW RISK — a little metadata present"
    return "SAFE — almost no metadata"


# ---------------------------------------------------------------- EXIF
# EXIF tag ids we care about, with a friendly label.
INTERESTING_TAGS = {
    271: "Camera Make",
    272: "Camera Model",
    274: "Orientation",
    305: "Software",
    306: "Date & Time",
    315: "Artist",
    33432: "Copyright",
    33434: "Exposure Time",
    33437: "F-Number",
    34850: "Exposure Program",
    34855: "ISO Speed",
    36864: "Exif Version",
    36867: "Date & Time Original",
    36868: "Date & Time Digitized",
    37377: "Shutter Speed",
    37378: "Aperture",
    37383: "Metering Mode",
    37384: "Light Source",
    37385: "Flash",
    37386: "Focal Length",
    37500: "MakerNote",
    37510: "User Comment",
    37520: "Subsecond Time",
    37521: "Subsecond Time Original",
    37522: "Subsecond Time Digitized",
    40091: "XP Title",
    40092: "XP Comment",
    40093: "XP Author",
    40094: "XP Keywords",
    40095: "XP Subject",
    42016: "Image Unique ID",
    42032: "Camera Owner",
    42033: "Body Serial Number",
    42034: "Lens Serial Number",
    42035: "Lens Make",
    42036: "Lens Model",
}

GPS_LABELS = {
    0: "GPS Version",
    1: "Latitude Ref",
    2: "Latitude",
    3: "Longitude Ref",
    4: "Longitude",
    5: "Altitude Ref",
    6: "Altitude",
    7: "Time Stamp",
    8: "Satellites",
    29: "Date Stamp",
}


def decode_value(value):
    """Make an EXIF value safe to print / put in JSON."""
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8", errors="replace").strip("\x00").strip()
        except Exception:
            return f"<{len(value)} bytes>"
    if isinstance(value, tuple):
        parts = []
        for item in value:
            number = _to_float(item)
            parts.append(str(number if number is not None else item))
        return "(" + ", ".join(parts) + ")"
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    # Pillow rationals (IFDRational) and other numeric-like objects -> float
    number = _to_float(value)
    if number is not None:
        return number
    return str(value)


def extract_metadata(path):
    """Read REAL metadata from a photo file. Returns a dict.

    Raises FileNotFoundError / ValueError / OSError on bad input.
    """
    if Image is None:
        raise RuntimeError("Pillow is not installed. Run: bash install.sh")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"File not found: {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported file type '{ext}'. Supported: "
            + ", ".join(sorted(SUPPORTED_FORMATS))
        )

    result = {
        "file": {
            "path": os.path.abspath(path),
            "name": os.path.basename(path),
            "size_bytes": os.path.getsize(path),
            "format": None,
            "mode": None,
            "width": None,
            "height": None,
        },
        "exif": {},
        "gps": {},
        "latitude": None,
        "longitude": None,
        "altitude": None,
        "has_thumbnail": False,
        "has_makernote": False,
        "xmp_present": False,
        "iptc_present": False,
    }

    with Image.open(path) as img:
        result["file"]["format"] = img.format
        result["file"]["mode"] = img.mode
        result["file"]["width"], result["file"]["height"] = img.size
        # XMP / IPTC only where Pillow exposes them in img.info.
        info = getattr(img, "info", {}) or {}
        result["xmp_present"] = "xmp" in info
        result["iptc_present"] = "iptc" in info
        try:
            exif = img.getexif()
        except Exception:
            exif = None
        if not exif:
            return result
        result["has_thumbnail"] = 513 in exif  # JPEGInterchangeFormat
        result["has_makernote"] = 37500 in exif
        for tag_id, value in exif.items():
            label = TAGS.get(tag_id, f"Tag {tag_id}")
            if tag_id == IFD.GPSInfo:
                continue
            if tag_id in INTERESTING_TAGS or tag_id in (256, 257):
                result["exif"][INTERESTING_TAGS.get(tag_id, label)] = decode_value(value)
            else:
                result["exif"][label] = decode_value(value)
        try:
            gps_ifd = exif.get_ifd(IFD.GPSInfo)
        except Exception:
            gps_ifd = {}
        for tag_id, value in gps_ifd.items():
            label = GPSTAGS.get(tag_id, f"GPS Tag {tag_id}")
            result["gps"][label] = decode_value(value)
        lat = dms_to_decimal(gps_ifd.get(2), gps_ifd.get(1))
        lon = dms_to_decimal(gps_ifd.get(4), gps_ifd.get(3))
        result["latitude"] = lat
        result["longitude"] = lon
        alt = _to_float(gps_ifd.get(6))
        if alt is not None and gps_ifd.get(5) == 1:
            alt = -alt
        result["altitude"] = alt
    return result


# ---------------------------------------------------------------- geocode
def reverse_geocode(latitude, longitude):
    """Place name for coordinates via OpenStreetMap Nominatim.

    Fixed host only. Returns the display name, or None when the
    network / service is unavailable. Never raises for network errors.
    """
    try:
        response = requests.get(
            NOMINATIM_URL,
            params={"lat": latitude, "lon": longitude, "format": "json"},
            headers={"User-Agent": USER_AGENT},
            timeout=GEOCODE_TIMEOUT,
        )
        if response.status_code != 200:
            return None
        data = response.json()
        return data.get("display_name")
    except Exception:
        return None


def maps_link(latitude, longitude):
    return f"https://maps.google.com/?q={latitude},{longitude}"


# ---------------------------------------------------------------- scoring
# Each finding: (key, points, English text, Bengali text)
RISK_RULES = [
    ("gps", 40, "GPS coordinates present — anyone can find where this photo was taken",
     "GPS কোঅর্ডিনেট আছে — যে কেউ জানতে পারবে ছবিটা কোথায় তোলা"),
    ("datetime", 15, "Exact date & time present — reveals when and in what order photos were taken",
     "সঠিক তারিখ ও সময় আছে — কখন ছবি তোলা হয়েছে তা বোঝা যায়"),
    ("device", 10, "Camera make & model present — identifies the exact device",
     "ক্যামেরার মডেল আছে — কোন ডিভাইসে তোলা তা চেনা যায়"),
    ("software", 5, "Editing software recorded — reveals the tools used",
     "এডিটিং সফটওয়্যারের নাম আছে"),
    ("serial", 15, "Device / lens serial number present — a unique device fingerprint",
     "ডিভাইসের সিরিয়াল নম্বর আছে — ডিভাইস চেনার আঙুলের ছাপ"),
    ("makernote", 10, "MakerNote present — may hide extra device data",
     "MakerNote আছে — ভেতরে আরও ডিভাইসের তথ্য থাকতে পারে"),
    ("thumbnail", 10, "Embedded thumbnail present — a small copy of the photo hides inside the file",
     "ভেতরে ছোট থাম্বনেইল ছবি আছে"),
    ("artist", 5, "Artist / author name present — reveals who took the photo",
     "লেখকের নাম আছে — কে ছবি তুলেছে তা বোঝা যায়"),
    ("comment", 5, "User comment / keywords present — may contain private notes",
     "মন্তব্য বা কীওয়ার্ড আছে — ব্যক্তিগত তথ্য থাকতে পারে"),
    ("xmp", 5, "XMP data present — may contain extra history",
     "XMP ডেটা আছে — আরও তথ্য থাকতে পারে"),
]


def analyze(metadata, place_name=None, geocode_available=True):
    """Score the privacy risk of the extracted metadata.

    Returns a dict with score, grade, verdict, findings, place_name.
    """
    exif = metadata.get("exif", {})
    findings = []
    score = 0

    def add(key, condition):
        nonlocal score
        if not condition:
            return
        for rule_key, points, text_en, text_bn in RISK_RULES:
            if rule_key == key:
                score += points
                findings.append({"key": key, "points": points,
                                 "text": text_en, "text_bn": text_bn})
                return

    add("gps", metadata.get("latitude") is not None
        and metadata.get("longitude") is not None)
    add("datetime", bool(exif.get("Date & Time Original") or exif.get("Date & Time")))
    add("device", bool(exif.get("Camera Make") or exif.get("Camera Model")))
    add("software", bool(exif.get("Software")))
    add("serial", bool(exif.get("Body Serial Number")
                       or exif.get("Lens Serial Number")
                       or exif.get("Image Unique ID")))
    add("makernote", metadata.get("has_makernote"))
    add("thumbnail", metadata.get("has_thumbnail"))
    add("artist", bool(exif.get("Artist") or exif.get("Camera Owner")
                       or exif.get("XP Author")))
    add("comment", bool(exif.get("User Comment") or exif.get("XP Comment")
                        or exif.get("XP Keywords")))
    add("xmp", metadata.get("xmp_present"))

    score = min(score, 100)
    return {
        "score": score,
        "grade": grade_for(score),
        "verdict": verdict_for(score),
        "findings": findings,
        "place_name": place_name,
        "geocode_available": geocode_available,
    }


# ---------------------------------------------------------------- reports
def build_report(metadata, analysis):
    """One dict holding everything, for TXT and JSON output."""
    return {
        "tool": TOOL_NAME,
        "version": VERSION,
        "developer": DEVELOPER,
        "developer_title": DEVELOPER_TITLE,
        "file": metadata["file"],
        "exif": metadata["exif"],
        "gps": metadata["gps"],
        "latitude": metadata["latitude"],
        "longitude": metadata["longitude"],
        "altitude": metadata["altitude"],
        "maps_link": maps_link(metadata["latitude"], metadata["longitude"])
        if metadata["latitude"] is not None and metadata["longitude"] is not None
        else None,
        "place_name": analysis.get("place_name"),
        "has_thumbnail": metadata["has_thumbnail"],
        "has_makernote": metadata["has_makernote"],
        "xmp_present": metadata["xmp_present"],
        "iptc_present": metadata["iptc_present"],
        "risk": {
            "score": analysis["score"],
            "grade": analysis["grade"],
            "verdict": analysis["verdict"],
            "findings": analysis["findings"],
        },
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def report_txt(report):
    lines = []
    lines.append(f"{TOOL_NAME} v{report['version']}")
    lines.append(f"Developer : {report['developer']} ({report['developer_title']})")
    lines.append("=" * 60)
    f = report["file"]
    lines.append(f"File       : {f['name']}")
    lines.append(f"Path       : {f['path']}")
    lines.append(f"Size       : {f['size_bytes']} bytes")
    lines.append(f"Format     : {f['format']}  |  Mode: {f['mode']}  |  "
                 f"Size: {f['width']}x{f['height']}")
    lines.append("")
    lines.append("--- EXIF METADATA ---")
    if report["exif"]:
        for key, value in report["exif"].items():
            lines.append(f"{key}: {value}")
    else:
        lines.append("No EXIF metadata found in this photo.")
    lines.append("")
    lines.append("--- LOCATION (GPS) ---")
    if report["latitude"] is not None and report["longitude"] is not None:
        lines.append(f"Latitude   : {report['latitude']}")
        lines.append(f"Longitude  : {report['longitude']}")
        if report["altitude"] is not None:
            lines.append(f"Altitude   : {report['altitude']} m")
        lines.append(f"Google Maps: {report['maps_link']}")
        if report["place_name"]:
            lines.append(f"Place      : {report['place_name']}")
        else:
            lines.append("Place      : (reverse-geocode unavailable — no network)")
    else:
        lines.append("No GPS coordinates in this photo.")
    lines.append("")
    lines.append("--- PRIVACY RISK ---")
    risk = report["risk"]
    lines.append(f"Score      : {risk['score']}/100  Grade {risk['grade']}")
    lines.append(f"Verdict    : {risk['verdict']}")
    if risk["findings"]:
        for item in risk["findings"]:
            lines.append(f"  -{item['points']:>3}  {item['text']}")
    else:
        lines.append("  No privacy findings — this photo is clean.")
    lines.append("")
    lines.append("Ethical use only: analyze only photos you own or have")
    lines.append("permission to analyze.")
    lines.append(f"Generated  : {report['generated_at']}")
    return "\n".join(lines) + "\n"


def report_json(report):
    return json.dumps(report, indent=2, ensure_ascii=False) + "\n"


# ---------------------------------------------------------------- strip
def strip_metadata(in_path, out_path=None):
    """Write a cleaned copy of the photo WITHOUT any metadata.

    Real Pillow re-save: EXIF / XMP / IPTC are dropped. Returns the
    output path. The original file is never modified.
    """
    if Image is None:
        raise RuntimeError("Pillow is not installed. Run: bash install.sh")
    if out_path is None:
        base, ext = os.path.splitext(in_path)
        out_path = f"{base}_clean{ext}"
    with Image.open(in_path) as img:
        # Rebuild the pixels into a brand-new image: the new image has
        # empty info, so no EXIF / XMP / IPTC is carried over.
        clean = Image.frombytes(img.mode, img.size, img.tobytes())
        fmt = img.format or "JPEG"
        save_kwargs = {}
        if fmt == "JPEG":
            save_kwargs["quality"] = 95
        clean.save(out_path, format=fmt, **save_kwargs)
    return out_path


# ---------------------------------------------------------------- display
def display_report(report):
    risk = report["risk"]
    out(f"File    : {report['file']['name']} "
        f"({report['file']['format']}, {report['file']['width']}x{report['file']['height']}, "
        f"{report['file']['size_bytes']} bytes)")
    out("")
    if report["exif"]:
        if console:
            table = Table(title="EXIF Metadata")
            table.add_column("Field", style="cyan")
            table.add_column("Value", style="white")
            for key, value in report["exif"].items():
                table.add_row(str(key), str(value))
            console.print(table)
        else:
            for key, value in report["exif"].items():
                out(f"{key}: {value}")
    else:
        out("No EXIF metadata found in this photo.", style="green")
    out("")
    if report["latitude"] is not None and report["longitude"] is not None:
        out("--- Location (GPS) ---", style="bold red")
        out(f"Latitude   : {report['latitude']}")
        out(f"Longitude  : {report['longitude']}")
        if report["altitude"] is not None:
            out(f"Altitude   : {report['altitude']} m")
        out(f"Google Maps: {report['maps_link']}")
        if report["place_name"]:
            out(f"Place      : {report['place_name']}")
        else:
            out("Place      : (reverse-geocode unavailable — no network)", style="dim")
    else:
        out("No GPS coordinates in this photo.", style="green")
    out("")
    out("--- Privacy Risk ---", style="bold yellow")
    out(f"Score   : {risk['score']}/100   Grade {risk['grade']}", style="bold white")
    out(f"Verdict : {risk['verdict']}", style="bold red" if risk["score"] >= 40 else "green")
    for item in risk["findings"]:
        out(f"  -{item['points']:>3}  {item['text']}")
        out(f"         {item['text_bn']}", style="dim")
    if not risk["findings"]:
        out("  No privacy findings — this photo is clean.", style="green")
    out("")
    out("Ethical use only: analyze only photos you own or have permission to analyze.",
        style="dim")


def analyze_photo(path, do_geocode=True, verbose=True):
    """Full pipeline: extract -> geocode -> analyze -> report dict."""
    metadata = extract_metadata(path)
    place_name = None
    geocode_available = True
    if do_geocode and metadata["latitude"] is not None and metadata["longitude"] is not None:
        place_name = reverse_geocode(metadata["latitude"], metadata["longitude"])
        geocode_available = place_name is not None
    analysis = analyze(metadata, place_name=place_name,
                       geocode_available=geocode_available)
    report = build_report(metadata, analysis)
    if verbose:
        display_report(report)
    return report


# ---------------------------------------------------------------- menu / CLI
def show_help():
    show_banner()
    out("Usage / ব্যবহার:", style="bold white")
    out("  1. Analyze a photo file")
    out("  2. Strip metadata (clean copy without EXIF)")
    out("  3. About this tool")
    out("  4. Exit")
    out("")
    out("CLI examples / কমান্ড লাইন:", style="bold white")
    out("  python3 main.py photo.jpg")
    out("  python3 main.py photo.jpg --json")
    out("  python3 main.py photo.jpg --output report.json")
    out("  python3 main.py photo.jpg --strip")
    out("")


def show_about():
    show_banner()
    out(f"{TOOL_NAME} v{VERSION}")
    out("Reads the real metadata hidden inside a photo — camera,")
    out("GPS location, date & time — and scores the privacy risk.")
    out("")
    out("ছবির ভেতরে লুকানো আসল মেটাডেটা পড়ে — ক্যামেরা, GPS")
    out("লোকেশন, তারিখ ও সময় — আর গোপনীয়তার ঝুঁকির স্কোর দেয়।")
    out("")
    out(f"Developer : {DEVELOPER} ({DEVELOPER_TITLE})")
    out(f"Ordered by {ORDERED_BY}")
    out(f"GitHub    : {GITHUB}")
    out(f"Website   : {WEBSITE}")
    out(f"Telegram  : {TELEGRAM}")
    out("")
    out("Ethical use only: analyze only photos you own or have")
    out("permission to analyze.")
    out("")


def run_menu():
    while True:
        show_help()
        try:
            choice = input("Choose an option (1-4) / পছন্দ করুন: ").strip()
        except (EOFError, KeyboardInterrupt):
            out("\nGoodbye! / বিদায়!")
            return 0
        if choice == "1":
            path = input("Photo file path / ছবির ফাইলের পথ: ").strip().strip('"').strip("'")
            if not path:
                out("No file given.", style="red")
                continue
            try:
                analyze_photo(path)
            except Exception as exc:
                out(f"Error: {exc}", style="red")
        elif choice == "2":
            path = input("Photo file path / ছবির ফাইলের পথ: ").strip().strip('"').strip("'")
            if not path:
                out("No file given.", style="red")
                continue
            try:
                cleaned = strip_metadata(path)
                out(f"Cleaned copy saved (no metadata): {cleaned}", style="green")
                out("পরিষ্কার কপি তৈরি হয়েছে — এতে কোনো মেটাডেটা নেই।", style="green")
            except Exception as exc:
                out(f"Error: {exc}", style="red")
        elif choice == "3":
            show_about()
        elif choice == "4":
            out("Goodbye! / বিদায়!")
            return 0
        else:
            out("Invalid choice. Please choose 1-4.", style="red")
        input("\nPress Enter to continue...")
        out("")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=f"{TOOL_NAME} v{VERSION} — photo metadata OSINT. "
                    "Analyze only photos you own or have permission to analyze.")
    parser.add_argument("file", nargs="?", help="Photo file to analyze")
    parser.add_argument("--file", dest="file_opt", help="Photo file to analyze")
    parser.add_argument("--json", action="store_true", help="Print the report as JSON")
    parser.add_argument("--output", help="Save the report to this file")
    parser.add_argument("--strip", action="store_true",
                        help="Write a cleaned copy without metadata and exit")
    parser.add_argument("--no-geocode", action="store_true",
                        help="Skip reverse-geocoding (fully offline)")
    parser.add_argument("--no-color", action="store_true", help="Disable colors")
    parser.add_argument("--version", action="store_true", help="Show version and exit")
    args = parser.parse_args(argv)

    if args.no_color and console:
        console.no_color = True

    if args.version:
        print(f"{TOOL_NAME} {VERSION}")
        return 0

    path = args.file_opt or args.file
    if not path:
        show_banner()
        return run_menu()

    if args.strip:
        show_banner()
        try:
            cleaned = strip_metadata(path)
        except Exception as exc:
            out(f"Error: {exc}", style="red")
            return 1
        out(f"Cleaned copy saved (no metadata): {cleaned}", style="green")
        out("পরিষ্কার কপি তৈরি হয়েছে — এতে কোনো মেটাডেটা নেই।", style="green")
        return 0

    show_banner()
    try:
        report = analyze_photo(path, do_geocode=not args.no_geocode)
    except Exception as exc:
        out(f"Error: {exc}", style="red")
        return 1

    if args.json:
        text = report_json(report)
    else:
        text = report_txt(report)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(text)
        out(f"Report saved: {args.output}", style="green")
    if args.json:
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
