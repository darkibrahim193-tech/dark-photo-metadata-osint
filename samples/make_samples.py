#!/usr/bin/env python3
"""Generate the two demo sample photos for DARK PHOTO METADATA OSINT.

sample-with-exif.jpg    — realistic EXIF: camera, GPS, date, software
sample-no-exif.jpg      — the same picture with NO metadata at all

Run from the tool folder:  python3 samples/make_samples.py
"""
import os
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))


def make_picture(path):
    img = Image.new("RGB", (640, 480), (20, 40, 80))
    pixels = img.load()
    for y in range(0, 480, 40):
        for x in range(640):
            pixels[x, y] = (232, 163, 61)
    img.save(path, format="JPEG", quality=90)
    return img


def with_exif():
    img = make_picture(os.path.join(HERE, "sample-with-exif.jpg"))
    exif = Image.Exif()
    exif[271] = "Canon"                       # Make
    exif[272] = "Canon EOS 5D Mark IV"        # Model
    exif[305] = "Adobe Lightroom 7.0"         # Software
    exif[306] = "2026:11:15 14:32:10"         # Date & Time
    exif[36867] = "2026:11:15 14:30:00"       # DateTimeOriginal
    exif[34855] = 400                         # ISO
    exif[33434] = 0.004                       # ExposureTime 1/250
    exif[33437] = 2.8                         # F-Number
    exif[37386] = 50.0                        # FocalLength
    exif[42036] = "EF 50mm f/1.8 STM"         # Lens Model
    gps = {
        1: "N", 2: (37.0, 46.0, 30.0),
        3: "E", 4: (122.0, 25.0, 10.0),
        5: 0, 6: 15.0,
        29: "2026:11:15",
    }
    from PIL.ExifTags import IFD
    exif[IFD.GPSInfo] = gps
    img.save(os.path.join(HERE, "sample-with-exif.jpg"), format="JPEG",
             quality=90, exif=exif)


def no_exif():
    make_picture(os.path.join(HERE, "sample-no-exif.jpg"))


if __name__ == "__main__":
    with_exif()
    no_exif()
    print("Samples written to", HERE)
