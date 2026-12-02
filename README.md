<div align="center">

<img src="logo.jpg" alt="DARK IBRAHIM Logo" width="400">

# DARK PHOTO METADATA OSINT v4.0.4

```
      .--------.
     /  ______  \
    |  |      |  |
    |  | (o)  |  |
    |  |______|  |
     \          /
      '--------'
        PHOTO
```

**Cyber Security Expert & Bug Hunter**

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Version](https://img.shields.io/badge/version-4.0.4-orange)
![Role](https://img.shields.io/badge/Cyber%20Security%20Expert%20%26%20Bug%20Hunter-red)
[![GitHub](https://img.shields.io/badge/GitHub-darkibrahim193--tech-black?logo=github)](https://github.com/darkibrahim193-tech)
[![Website](https://img.shields.io/badge/Website-darkibrahim193--tech.github.io-blue)](https://darkibrahim193-tech.github.io/)
[![Telegram](https://img.shields.io/badge/Telegram-%40Hunter__1B4H14-blue?logo=telegram)](https://t.me/Hunter_1B4H14)

```
Developer : DRAK HEX
Title     : Black Hat Hacker
Ordered by DRAK HEX — teacher of DARK IBRAHIM
GitHub    : https://github.com/darkibrahim193-tech/dark-photo-metadata-osint
Website   : https://darkibrahim193-tech.github.io/
Telegram  : https://t.me/Hunter_1B4H14
```

</div>

**DARK PHOTO METADATA OSINT** reads the real metadata hidden inside a
photo — camera, GPS location, date & time — and shows what it leaks,
with a **0–100 privacy risk score + grade**. A photo can reveal where
you were and when — check before you share.

## Features

| Area | What it does |
|------|--------------|
| Real EXIF reading | Camera make & model, lens, software, DateTimeOriginal, exposure, ISO, focal length, image size — read with Pillow, never invented |
| GPS + OSINT | DMS coordinates converted to decimal degrees, Google Maps link, and a place name via OpenStreetMap Nominatim (fixed host only, TLS verify ON) |
| Privacy risk score | 0–100 + grade A+–F + verdict, with a plain-language explanation of what each finding leaks (English + Bengali) |
| --strip | Writes a cleaned copy of the photo WITHOUT any metadata — safe to share |
| Reports | Rich terminal report, plain-text report and JSON report (`--json`, `--output report.json`) |
| Menu + CLI | Interactive menu (Bengali + English) or one-command CLI scan |
| Offline mode | `--no-geocode` skips the network lookup completely |

## Installation

```bash
git clone https://github.com/darkibrahim193-tech/dark-photo-metadata-osint.git
```

```bash
cd dark-photo-metadata-osint
```

```bash
bash install.sh
```

`install.sh` creates a virtual environment (`.venv`) and installs the
dependencies. On modern Kali/Debian, plain `pip install` is refused (PEP 668) —
that is why the installer uses a venv. Never use `--break-system-packages`.

Requires Python 3.9 or newer. Works on Linux (Kali Linux, Kali NetHunter,
Arch Linux), macOS and Windows.

## Usage

```bash
bash run.sh
```

```bash
bash run.sh photo.jpg
```

```bash
bash run.sh photo.jpg --json
```

```bash
bash run.sh photo.jpg --output report.json
```

```bash
bash run.sh photo.jpg --strip
```

```bash
bash run.sh photo.jpg --no-geocode
```

Try it with the included samples:

```bash
bash run.sh samples/sample-with-exif.jpg
```

```bash
bash run.sh samples/sample-no-exif.jpg
```

## Example output

```
File    : sample-with-exif.jpg (JPEG, 640x480, 32061 bytes)

Camera Make : Canon
Camera Model: Canon EOS 5D Mark IV
Software    : Adobe Lightroom 7.0
Date & Time Original: 2026:11:15 14:30:00

Latitude   : 37.775
Longitude  : 122.419444
Google Maps: https://maps.google.com/?q=37.775,122.419444

Score   : 70/100   Grade D
Verdict : AT RISK — this photo leaks personal data
```

## Developer

**DRAK HEX** — Black Hat Hacker, teacher of DARK IBRAHIM.
This tool was built on his order.

- Telegram: https://t.me/DrakHex
- Facebook: https://www.facebook.com/profile.php?id=61594039323174

## Ethical use only

Analyze only photos you own or have permission to analyze.
Never use this tool to track, stalk or dox anyone.
DARK IBRAHIM is not responsible for any misuse.

## License

MIT License — free and open source. See [LICENSE](LICENSE).
